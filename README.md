# Smart Wallet

A take-home wallet service with four operations: create an account, read its balance, deposit paise, and transfer paise between accounts. The React UI uses the same FastAPI endpoints as any other client.

## Run locally

Install [uv](https://docs.astral.sh/uv/) and Node.js 22.12 or later. From the repository root, run these commands in separate terminals:

```sh
cd backend
uv sync
uv run uvicorn main:app --reload
```

```sh
cd frontend
npm ci
npm run dev
```

Open [the wallet UI](http://127.0.0.1:5173) or [the API docs](http://127.0.0.1:8000/docs). Local balances persist in `backend/wallet.sqlite3` across restarts. Set `WALLET_DB_PATH` to use a different SQLite file.

## API

| Method and path | JSON body | Success |
| --- | --- | --- |
| `POST /api/accounts` | Empty | `201` with the new account |
| `GET /api/accounts/{id}` | — | `200` with the account |
| `POST /api/accounts/{id}/deposits` | `{"amount_paise":500}` | `200` with the updated account |
| `POST /api/transfers` | `{"from_account_id":"…","to_account_id":"…","amount_paise":125}` | `200` with `from_account` and `to_account` |

An account has a UUID `id` and an integer `balance_paise`. Mutations require a positive integer amount. Balances range from zero to 9,007,199,254,740,991 paise, which JavaScript represents exactly. The API returns `422` for invalid input or a self-transfer, `404` for a missing account, `409` for insufficient funds or balance overflow, and `503` for temporary write contention. Successful transfers update both accounts in one database transaction.

Set an optional `Idempotency-Key` on any POST. Retrying the same request with that key replays the original success response, including its balance snapshot. Reusing the key for different input returns `409`. A refused request leaves the key available.

```sh
BASE=http://127.0.0.1:8000
curl -X POST "$BASE/api/accounts" -H 'Idempotency-Key: create-example-a'
curl -X POST "$BASE/api/accounts" -H 'Idempotency-Key: create-example-b'

# Copy the two returned UUIDs into FROM and TO.
curl -X POST "$BASE/api/accounts/$FROM/deposits" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: deposit-example' \
  -d '{"amount_paise":500}'
curl -X POST "$BASE/api/transfers" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: transfer-example' \
  -d "{\"from_account_id\":\"$FROM\",\"to_account_id\":\"$TO\",\"amount_paise\":125}"
curl "$BASE/api/accounts/$TO"
```

## Verify

```sh
cd backend
uv run pytest
```

```sh
cd frontend
npm ci
npm run build
```

See [the delivery checklist](TASKS.md) for verification status.

## Deploy the demo

Use synthetic balances on the public demo. The API is open to anyone with access to its URL.

1. Create a Turso database using the Turso engine for the demo and a separate database for integration tests. Use a database-scoped token for each. Export `WALLET_TEST_TURSO_DATABASE_URL` and `WALLET_TEST_TURSO_AUTH_TOKEN` from a secure source, then run `uv run pytest -q -k turso_transactions_and_replay` from `backend` against the dedicated test database.
2. Import the repository into Vercel as a FastAPI project with root directory `backend`. Set `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` in the backend project’s server-side environment. Set the production branch to `master` and deploy.
3. Import the repository again as a Vite project with root directory `frontend`. Set the production branch to `master` and set `WALLET_API_ORIGIN` to the backend deployment’s HTTPS origin. Deploy and open the frontend URL.
4. Create two disposable demo accounts and verify a deposit, a valid transfer, a refused transfer, and a balance read through the frontend URL.

See [Vercel’s FastAPI guide](https://vercel.com/docs/frameworks/backend/fastapi), [Vercel’s Vite guide](https://vercel.com/docs/frameworks/frontend/vite), and [Turso’s Python guide](https://docs.turso.tech/sdk/python/quickstart).

## Repository map

Start with [the Graphify report](graphify-out/GRAPH_REPORT.md) and refresh it after source changes.

```sh
./scripts/map-repo.sh
uvx --from graphifyy==0.9.124 graphify query "transfer" --seed backend/main.py
```
