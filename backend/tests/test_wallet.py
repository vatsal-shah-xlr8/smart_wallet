import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from main import MAX_PAISE, create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "wallet.sqlite3")) as test_client:
        yield test_client


def create_account(client):
    response = client.post("/api/accounts")
    assert response.status_code == 201
    assert response.json()["balance_paise"] == 0
    return response.json()["id"]


def get_balance(client, account_id):
    response = client.get(f"/api/accounts/{account_id}")
    assert response.status_code == 200
    assert response.json()["id"] == account_id
    return response.json()["balance_paise"]


def deposit(client, account_id, amount):
    return client.post(
        f"/api/accounts/{account_id}/deposits", json={"amount_paise": amount}
    )


def transfer(client, source, destination, amount):
    return client.post(
        "/api/transfers",
        json={
            "from_account_id": source,
            "to_account_id": destination,
            "amount_paise": amount,
        },
    )


def test_new_accounts_have_independent_balances(client):
    first, second = create_account(client), create_account(client)
    assert first != second
    response = deposit(client, first, 7)
    assert response.status_code == 200
    assert response.json() == {
        "id": first,
        "name": client.get(f"/api/accounts/{first}").json()["name"],
        "balance_paise": 7,
    }
    assert deposit(client, first, 3).json()["balance_paise"] == 10
    assert get_balance(client, first) == 10
    assert get_balance(client, second) == 0


def test_transfer_moves_entire_balance(client):
    source, destination = create_account(client), create_account(client)
    assert deposit(client, source, 125).status_code == 200
    assert deposit(client, destination, 5).status_code == 200
    response = transfer(client, source, destination, 125)
    assert response.status_code == 200
    assert response.json() == {
        "from_account": client.get(f"/api/accounts/{source}").json(),
        "to_account": client.get(f"/api/accounts/{destination}").json(),
    }
    assert get_balance(client, source) == 0
    assert get_balance(client, destination) == 130


def test_insufficient_funds_leaves_both_balances_unchanged(client):
    source, destination = create_account(client), create_account(client)
    assert deposit(client, source, 10).status_code == 200
    assert deposit(client, destination, 3).status_code == 200
    response = transfer(client, source, destination, 11)
    assert response.status_code == 409
    assert response.json()["detail"] == "Insufficient funds"
    assert get_balance(client, source) == 10
    assert get_balance(client, destination) == 3


def test_unknown_account(client):
    unknown, known = str(uuid4()), create_account(client)
    assert deposit(client, known, 10).status_code == 200
    assert client.get(f"/api/accounts/{unknown}").status_code == 404
    assert deposit(client, unknown, 1).status_code == 404
    assert transfer(client, unknown, known, 1).status_code == 404
    assert transfer(client, known, unknown, 1).status_code == 404
    assert get_balance(client, known) == 10


def test_malformed_ids(client):
    known = create_account(client)
    assert client.get("/api/accounts/invalid").status_code == 422
    assert deposit(client, "invalid", 1).status_code == 422
    assert transfer(client, "invalid", known, 1).status_code == 422
    assert transfer(client, known, "invalid", 1).status_code == 422


def test_self_transfer_is_refused(client):
    account_id = create_account(client)
    assert deposit(client, account_id, 10).status_code == 200
    assert transfer(client, account_id, account_id, 1).status_code == 422
    assert get_balance(client, account_id) == 10


@pytest.mark.parametrize("amount", [None, True, 0, -1, 1.0, 1.5, "1", MAX_PAISE + 1])
def test_invalid_amount_is_refused(client, amount):
    source, destination = create_account(client), create_account(client)
    assert deposit(client, source, 10).status_code == 200
    assert deposit(client, source, amount).status_code == 422
    assert transfer(client, source, destination, amount).status_code == 422
    assert get_balance(client, source) == 10
    assert get_balance(client, destination) == 0


def test_missing_request_fields(client):
    source, destination = create_account(client), create_account(client)
    assert client.post(f"/api/accounts/{source}/deposits", json={}).status_code == 422
    response = client.post(
        "/api/transfers", json={"from_account_id": source, "to_account_id": destination}
    )
    assert response.status_code == 422


def test_overflow_rolls_back_the_debit(client):
    source, destination = create_account(client), create_account(client)
    assert deposit(client, source, 1).status_code == 200
    assert deposit(client, destination, MAX_PAISE).status_code == 200
    assert deposit(client, destination, 1).status_code == 409
    assert transfer(client, source, destination, 1).status_code == 409
    assert get_balance(client, source) == 1
    assert get_balance(client, destination) == MAX_PAISE


def test_simultaneous_transfers_conserve_money(client):
    source, first, second = [create_account(client) for _ in range(3)]
    assert deposit(client, source, 100).status_code == 200
    start = Barrier(2)

    def send(destination):
        start.wait(timeout=5)
        return transfer(client, source, destination, 75).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(send, [first, second]))

    assert sorted(results) == [200, 409]
    assert get_balance(client, source) == 25
    assert sorted([get_balance(client, first), get_balance(client, second)]) == [0, 75]


def test_balances_survive_restart(tmp_path):
    path = tmp_path / "wallet.sqlite3"
    with TestClient(create_app(path)) as client:
        source, destination = create_account(client), create_account(client)
        assert deposit(client, source, 15).status_code == 200
        assert transfer(client, source, destination, 7).status_code == 200

    with TestClient(create_app(path)) as client:
        assert get_balance(client, source) == 8
        assert get_balance(client, destination) == 7


def test_idempotent_create_replays_original_account(client):
    headers = {"Idempotency-Key": "new-account"}
    first = client.post("/api/accounts", headers=headers)
    assert first.status_code == 201
    account_id = first.json()["id"]
    assert deposit(client, account_id, 10).status_code == 200
    replay = client.post("/api/accounts", headers=headers)
    assert replay.status_code == 201
    assert replay.json() == first.json()
    assert get_balance(client, account_id) == 10


def test_idempotent_deposit_replays_and_rejects_changed_payload(client):
    account_id = create_account(client)
    headers = {"Idempotency-Key": "deposit-1"}
    path = f"/api/accounts/{account_id}/deposits"
    first = client.post(path, json={"amount_paise": 10}, headers=headers)
    assert first.status_code == 200
    assert deposit(client, account_id, 5).status_code == 200
    replay = client.post(path, json={"amount_paise": 10}, headers=headers)
    assert replay.status_code == 200
    assert replay.json() == first.json()
    conflict = client.post(path, json={"amount_paise": 11}, headers=headers)
    assert conflict.status_code == 409
    assert get_balance(client, account_id) == 15


def test_concurrent_idempotent_transfers_are_applied_once(client):
    source, destination = create_account(client), create_account(client)
    assert deposit(client, source, 100).status_code == 200
    start = Barrier(2)
    payload = {"from_account_id": source, "to_account_id": destination, "amount_paise": 25}
    headers = {"Idempotency-Key": "transfer-1"}

    def send():
        start.wait(timeout=5)
        return client.post("/api/transfers", json=payload, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, replay = [future.result() for future in (executor.submit(send), executor.submit(send))]
    assert first.status_code == replay.status_code == 200
    assert first.json() == replay.json()
    conflict = client.post("/api/transfers", json={**payload, "amount_paise": 26}, headers=headers)
    assert conflict.status_code == 409
    assert get_balance(client, source) == 75
    assert get_balance(client, destination) == 25


def test_failed_idempotent_transfer_can_be_retried(client):
    source, destination = create_account(client), create_account(client)
    payload = {"from_account_id": source, "to_account_id": destination, "amount_paise": 25}
    headers = {"Idempotency-Key": "retry-transfer"}
    assert client.post("/api/transfers", json=payload, headers=headers).status_code == 409
    assert deposit(client, source, 25).status_code == 200
    assert client.post("/api/transfers", json=payload, headers=headers).status_code == 200
    assert get_balance(client, destination) == 25


def test_idempotency_survives_restart(tmp_path):
    path = tmp_path / "wallet.sqlite3"
    headers = {"Idempotency-Key": "restart"}
    with TestClient(create_app(path)) as client:
        first = client.post("/api/accounts", headers=headers)
        assert first.status_code == 201
    with TestClient(create_app(path)) as client:
        replay = client.post("/api/accounts", headers=headers)
        assert replay.status_code == 201
        assert replay.json() == first.json()


@pytest.mark.parametrize("key", ["", "with space", "a" * 129])
def test_invalid_idempotency_key(client, key):
    response = client.post("/api/accounts", headers={"Idempotency-Key": key})
    assert response.status_code == 422


def test_idempotency_keys_are_global_across_mutations(client):
    headers = {"Idempotency-Key": "global-key"}
    response = client.post("/api/accounts", headers=headers)
    assert response.status_code == 201
    account_id = response.json()["id"]
    reuse = client.post(
        f"/api/accounts/{account_id}/deposits", json={"amount_paise": 10}, headers=headers
    )
    assert reuse.status_code == 409
    assert get_balance(client, account_id) == 0


def test_turso_transactions_and_replay():
    """Uses a disposable Turso database explicitly configured for integration tests."""
    import os

    url = os.environ.get("WALLET_TEST_TURSO_DATABASE_URL")
    token = os.environ.get("WALLET_TEST_TURSO_AUTH_TOKEN")
    if not url and not token:
        pytest.skip("Dedicated Turso test database not configured")
    assert url and token, "Set both WALLET_TEST_TURSO_DATABASE_URL and WALLET_TEST_TURSO_AUTH_TOKEN"

    with pytest.MonkeyPatch.context() as env:
        env.setenv("TURSO_DATABASE_URL", url)
        env.setenv("TURSO_AUTH_TOKEN", token)
        with TestClient(create_app()) as client:
            source, destination = create_account(client), create_account(client)
            assert deposit(client, source, 10).status_code == 200
            assert deposit(client, destination, MAX_PAISE).status_code == 200
            assert transfer(client, source, destination, 1).status_code == 409
            assert get_balance(client, source) == 10
            destination = create_account(client)
            payload = {"from_account_id": source, "to_account_id": destination, "amount_paise": 10}
            headers = {"Idempotency-Key": str(uuid4())}
            first = client.post("/api/transfers", json=payload, headers=headers)
            assert first.status_code == 200
        with TestClient(create_app()) as client:
            replay = client.post("/api/transfers", json=payload, headers=headers)
            assert replay.status_code == 200
            assert replay.json() == first.json()
            assert get_balance(client, source) == 0
            assert get_balance(client, destination) == 10


@pytest.mark.parametrize("production", [True, False])
def test_incomplete_remote_configuration_fails_closed(monkeypatch, production):
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)
    if production:
        monkeypatch.setenv("VERCEL", "1")
        monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://example.turso.io")
    with pytest.raises(RuntimeError, match="Set both TURSO_DATABASE_URL and TURSO_AUTH_TOKEN"):
        with TestClient(create_app()):
            pytest.fail("Expected startup to fail before using a database")


def test_vercel_development_can_use_local_sqlite(monkeypatch, tmp_path):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "development")
    monkeypatch.setenv("WALLET_DB_PATH", str(tmp_path / "wallet.sqlite3"))
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)

    with TestClient(create_app()) as client:
        account = create_account(client)
        assert get_balance(client, account) == 0


def test_short_names_work_for_all_operations(client):
    first, second = [client.post("/api/accounts").json() for _ in range(2)]
    assert first["name"] != second["name"]
    assert len(first["name"]) == 10
    assert deposit(client, first["name"], 10).status_code == 200
    response = transfer(client, first["name"], second["name"], 4)
    assert response.status_code == 200
    assert client.get(f"/api/accounts/{second['name']}").json() == {
        **second, "balance_paise": 4,
    }
    assert transfer(client, first["id"], first["name"], 1).status_code == 422


def test_idempotency_accepts_name_and_uuid_for_same_account(client):
    account = client.post("/api/accounts").json()
    headers = {"Idempotency-Key": "alternate-reference"}
    for reference in (account["name"], account["id"]):
        response = client.post(
            f"/api/accounts/{reference}/deposits", headers=headers, json={"amount_paise": 5}
        )
        assert response.status_code == 200
        assert response.json()["balance_paise"] == 5


def test_existing_database_and_replay_receive_stable_name(tmp_path):
    path = tmp_path / "old.sqlite3"
    account_id = str(uuid4())
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, balance_paise INTEGER)")
        db.execute("INSERT INTO accounts VALUES (?, 8)", (account_id,))
        db.execute(
            """CREATE TABLE idempotency
               (operation TEXT, key TEXT PRIMARY KEY, request TEXT, response TEXT)"""
        )
        db.execute(
            "INSERT INTO idempotency VALUES ('create', 'old-key', '', ?)",
            (json.dumps({"id": account_id, "balance_paise": 0}),),
        )
    with TestClient(create_app(path)) as client:
        account = client.get(f"/api/accounts/{account_id}").json()
        assert account["balance_paise"] == 8
        replay = client.post("/api/accounts", headers={"Idempotency-Key": "old-key"})
        assert replay.json() == {**account, "balance_paise": 0}
    with TestClient(create_app(path)) as client:
        assert client.get(f"/api/accounts/{account['name']}").json() == account
