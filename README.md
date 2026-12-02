# Smart Wallet

A take-home wallet service with four operations: create an account, read its balance, deposit paise, and transfer paise between accounts. The React UI uses the same FastAPI endpoints as any other client.

## Run locally

Install [uv](https://docs.astral.sh/uv/) and Node.js 22.12 or a newer supported LTS release. From the repository root, run:

```sh
./scripts/start.sh
```

The script installs missing project dependencies and starts both services. Press Ctrl+C to stop them.

Open [the wallet UI](http://127.0.0.1:5173) or [the API docs](http://127.0.0.1:8000/docs). Local balances persist in `backend/wallet.sqlite3` across restarts. Set `WALLET_DB_PATH` to use a different SQLite file.

## API

| Method and path | JSON body | Success |
| --- | --- | --- |
| `POST /api/accounts` | Empty | `201` with the new account |
| `GET /api/accounts/{account}` | — | `200` with the account |
| `POST /api/accounts/{account}/deposits` | `{"amount_paise":500}` | `200` with the updated account |
| `POST /api/transfers` | `{"from_account_id":"…","to_account_id":"…","amount_paise":125}` | `200` with `from_account` and `to_account` |

An account has a UUID `id`, a unique short `name` such as `w-9ec5a764`, and an integer `balance_paise`. Read, deposit, and transfer accept either the short name or UUID. The UI displays balances only after a read request. Mutations require a positive integer amount. Balances range from zero to 9,007,199,254,740,991 paise, which JavaScript represents exactly. The API returns `422` for invalid input or a self-transfer, `404` for a missing account, `409` for insufficient funds or balance overflow, and `503` for temporary write contention. Successful transfers update both accounts in one database transaction.

Set an optional `Idempotency-Key` on any POST. Retrying the same request with that key replays the original success response, including its balance snapshot. Reusing the key for different input returns `409`. A refused request leaves the key available.

```sh
BASE=http://127.0.0.1:8000
curl -X POST "$BASE/api/accounts" -H 'Idempotency-Key: create-example-a'
curl -X POST "$BASE/api/accounts" -H 'Idempotency-Key: create-example-b'

# Copy the two returned account names into FROM and TO.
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
./scripts/test.sh
```

The command runs pytest, builds React, and runs the browser test against both services with a temporary SQLite database. It installs Playwright Chromium on the first run. Set `WALLET_BROWSER_PATH` to use an installed Chromium-compatible browser.

See [the delivery checklist](TASKS.md) for verification status.

## Repository map

Start with [the Graphify report](graphify-out/GRAPH_REPORT.md) and refresh it after source changes.

```sh
./scripts/map-repo.sh
uvx --from graphifyy==0.9.124 graphify query "transfer" --seed backend/main.py
```
