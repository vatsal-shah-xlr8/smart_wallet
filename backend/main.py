import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager, closing, contextmanager, suppress
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import turso_serverless
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

MAX_PAISE = 2**53 - 1
IdempotencyKey = Annotated[
    str | None, Header(min_length=1, max_length=128, pattern=r"^[!-~]+$")
]
AccountName = Annotated[str, Field(pattern=r"^w-[0-9a-f]{8}$")]
AccountRef = UUID | AccountName
DEFAULT_DB = Path(__file__).with_name("wallet.sqlite3")
Connection = sqlite3.Connection | turso_serverless.Connection


class Account(BaseModel):
    id: UUID
    name: str
    balance_paise: int


class Deposit(BaseModel):
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=MAX_PAISE)]


class Transfer(Deposit):
    from_account_id: AccountRef
    to_account_id: AccountRef


class TransferResult(BaseModel):
    from_account: Account
    to_account: Account


class WalletStore:
    def __init__(
        self, path: str | Path, *, url: str | None = None, token: str | None = None
    ) -> None:
        self.path = path
        self.url = url
        self.token = token

    def open(self) -> Connection:
        if self.url:
            return turso_serverless.connect(
                self.url, auth_token=self.token, isolation_level=None
            )
        return sqlite3.connect(self.path, timeout=5, isolation_level=None)

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        try:
            with closing(self.open()) as db:
                yield db
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", 0) or 0
            if (code & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise HTTPException(503, "Wallet database is busy. Try again.") from exc
            raise
        except turso_serverless.OperationalError as exc:
            raise HTTPException(503, "Wallet database unavailable. Try again.") from exc

    @contextmanager
    def write(self) -> Iterator[Connection]:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                # Closing either driver also discards an uncommitted transaction.
                with suppress(sqlite3.Error, turso_serverless.Error):
                    db.rollback()
                raise

    def initialize(self) -> None:
        with self.write() as db:
            db.execute(
                f"""CREATE TABLE IF NOT EXISTS accounts (
                    id TEXT PRIMARY KEY NOT NULL,
                    balance_paise INTEGER NOT NULL
                        CHECK (balance_paise BETWEEN 0 AND {MAX_PAISE})
                ) STRICT"""
            )

            db.execute(
                """CREATE TABLE IF NOT EXISTS idempotency (
                    operation TEXT NOT NULL,
                    key TEXT PRIMARY KEY NOT NULL,
                    request TEXT NOT NULL,
                    response TEXT NOT NULL
                ) STRICT"""
            )

            db.execute(
                """CREATE TABLE IF NOT EXISTS account_names (
                    account_id TEXT PRIMARY KEY NOT NULL,
                    name TEXT UNIQUE NOT NULL
                ) STRICT"""
            )
            unnamed = db.execute(
                """SELECT id FROM accounts
                   WHERE id NOT IN (SELECT account_id FROM account_names)"""
            ).fetchall()
            for (account_id,) in unnamed:
                self.assign_name(db, account_id)

    @staticmethod
    def assign_name(db: Connection, account_id: str) -> str:
        while True:
            name = "w-" + uuid4().hex[:8]
            if db.execute("SELECT 1 FROM account_names WHERE name = ?", (name,)).fetchone():
                continue
            db.execute("INSERT INTO account_names VALUES (?, ?)", (account_id, name))
            return name

    @staticmethod
    def resolve(db: Connection, reference: AccountRef) -> UUID:
        if isinstance(reference, UUID):
            return reference
        row = db.execute(
            "SELECT account_id FROM account_names WHERE name = ?", (reference,)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Account not found")
        return UUID(row[0])

    @staticmethod
    def replay(db: Connection, operation: str, key: str, payload: str) -> dict | None:
        row = db.execute(
            "SELECT operation, request, response FROM idempotency WHERE key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if (row[0], row[1]) != (operation, payload):
            raise HTTPException(409, "Idempotency key already used for a different request")
        result = json.loads(row[2])
        accounts = result.values() if operation == "transfer" else (result,)
        for account in accounts:
            if "name" not in account:
                account["name"] = WalletStore.read(db, UUID(account["id"])).name
        return result

    @staticmethod
    def record(db: Connection, operation: str, key: str, payload: str, result: BaseModel) -> None:
        db.execute(
            "INSERT INTO idempotency VALUES (?, ?, ?, ?)",
            (operation, key, payload, result.model_dump_json()),
        )

    @staticmethod
    def read(db: Connection, account_id: UUID) -> Account:
        row = db.execute(
            """SELECT a.balance_paise, n.name FROM accounts AS a
               JOIN account_names AS n ON n.account_id = a.id WHERE a.id = ?""",
            (str(account_id),),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Account not found")
        return Account(id=account_id, balance_paise=row[0], name=row[1])

    @staticmethod
    def update(db: Connection, account: Account, balance: int) -> Account:
        db.execute(
            "UPDATE accounts SET balance_paise = ? WHERE id = ?",
            (balance, str(account.id)),
        )
        return account.model_copy(update={"balance_paise": balance})

    @classmethod
    def credit(cls, db: Connection, account: Account, amount: int) -> Account:
        balance = account.balance_paise + amount
        if balance > MAX_PAISE:
            raise HTTPException(409, "Balance would exceed the maximum")
        return cls.update(db, account, balance)


def create_app(db_path: str | Path | None = None) -> FastAPI:
    url = os.environ.get("TURSO_DATABASE_URL") if db_path is None else None
    token = os.environ.get("TURSO_AUTH_TOKEN") if db_path is None else None
    store = WalletStore(
        db_path or os.environ.get("WALLET_DB_PATH") or DEFAULT_DB, url=url, token=token
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        hosted_vercel = (
            db_path is None
            and os.environ.get("VERCEL") == "1"
            and os.environ.get("VERCEL_ENV") != "development"
        )
        if bool(url) != bool(token) or (hosted_vercel and not url):
            raise RuntimeError("Set both TURSO_DATABASE_URL and TURSO_AUTH_TOKEN")
        store.initialize()
        yield

    app = FastAPI(title="Smart Wallet API", lifespan=lifespan)

    @app.post("/api/accounts", status_code=201)
    def create_account(idempotency_key: IdempotencyKey = None) -> Account:
        with store.write() as db:
            if idempotency_key is not None:
                replay = store.replay(db, "create", idempotency_key, "")
                if replay is not None:
                    return Account.model_validate(replay)
            account_id = uuid4()
            db.execute("INSERT INTO accounts VALUES (?, 0)", (str(account_id),))
            name = store.assign_name(db, str(account_id))
            account = Account(id=account_id, name=name, balance_paise=0)
            if idempotency_key is not None:
                store.record(db, "create", idempotency_key, "", account)
        return account

    @app.get("/api/accounts/{account_id}")
    def get_balance(account_id: AccountRef) -> Account:
        with store.connect() as db:
            return store.read(db, store.resolve(db, account_id))

    @app.post("/api/accounts/{account_id}/deposits")
    def deposit(
        account_id: AccountRef, request: Deposit, idempotency_key: IdempotencyKey = None
    ) -> Account:
        with store.write() as db:
            account_id = store.resolve(db, account_id)
            payload = f"{account_id}:{request.amount_paise}"
            if idempotency_key is not None:
                replay = store.replay(db, "deposit", idempotency_key, payload)
                if replay is not None:
                    return Account.model_validate(replay)
            account = store.read(db, account_id)
            result = store.credit(db, account, request.amount_paise)
            if idempotency_key is not None:
                store.record(db, "deposit", idempotency_key, payload, result)
            return result

    @app.post("/api/transfers")
    def transfer(request: Transfer, idempotency_key: IdempotencyKey = None) -> TransferResult:
        if request.from_account_id == request.to_account_id:
            raise HTTPException(422, "Source and destination must be different accounts")

        with store.write() as db:
            source_id = store.resolve(db, request.from_account_id)
            destination_id = store.resolve(db, request.to_account_id)
            if source_id == destination_id:
                raise HTTPException(422, "Source and destination must be different accounts")

            payload = request.model_copy(update={
                "from_account_id": source_id, "to_account_id": destination_id
            }).model_dump_json()
            if idempotency_key is not None:
                replay = store.replay(db, "transfer", idempotency_key, payload)
                if replay is not None:
                    return TransferResult.model_validate(replay)
            source = store.read(db, source_id)
            destination = store.read(db, destination_id)
            remaining = source.balance_paise - request.amount_paise
            if remaining < 0:
                raise HTTPException(409, "Insufficient funds")

            source = store.update(db, source, remaining)
            destination = store.credit(db, destination, request.amount_paise)
            result = TransferResult(from_account=source, to_account=destination)
            if idempotency_key is not None:
                store.record(db, "transfer", idempotency_key, payload, result)
            return result

    return app


app = create_app()
