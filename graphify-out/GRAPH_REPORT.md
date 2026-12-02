# Graph Report - smart_wallet  (2026-12-02)

## Corpus Check
- 11 files · ~3,434 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 2 file(s) not represented in the graph (top: (none) 1, .lock 1)

## Summary
- 118 nodes · 219 edges · 14 communities (8 shown, 6 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 6 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `c7d6a014`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- create_account
- main.py
- package.json
- main.jsx
- WalletStore
- Smart Wallet
- vercel.ts
- map-repo.sh
- smart-wallet-api
- deposit
- test_concurrent_idempotent_transfers_are_applied_once
- test_turso_transactions_and_replay
- test_incomplete_remote_configuration_fails_closed

## God Nodes (most connected - your core abstractions)
1. `create_account()` - 16 edges
2. `get_balance()` - 16 edges
3. `deposit()` - 16 edges
4. `create_app()` - 15 edges
5. `WalletStore` - 12 edges
6. `transfer()` - 11 edges
7. `test_turso_transactions_and_replay()` - 9 edges
8. `App()` - 8 edges
9. `test_balances_survive_restart()` - 7 edges
10. `Account` - 6 edges

## Surprising Connections (you probably didn't know these)
- `client()` --calls--> `create_app()`  [EXTRACTED]
  backend/tests/test_wallet.py → backend/main.py
- `test_balances_survive_restart()` --calls--> `create_app()`  [EXTRACTED]
  backend/tests/test_wallet.py → backend/main.py
- `test_idempotency_survives_restart()` --calls--> `create_app()`  [EXTRACTED]
  backend/tests/test_wallet.py → backend/main.py
- `test_incomplete_remote_configuration_fails_closed()` --calls--> `create_app()`  [EXTRACTED]
  backend/tests/test_wallet.py → backend/main.py
- `test_turso_transactions_and_replay()` --calls--> `create_app()`  [EXTRACTED]
  backend/tests/test_wallet.py → backend/main.py

## Import Cycles
- None detected.

## Communities (14 total, 6 thin omitted)

### Community 0 - "create_account"
Cohesion: 0.33
Nodes (9): create_account(), test_failed_idempotent_transfer_can_be_retried(), test_insufficient_funds_leaves_both_balances_unchanged(), test_invalid_amount_is_refused(), test_malformed_ids(), test_missing_request_fields(), test_self_transfer_is_refused(), test_unknown_account() (+1 more)

### Community 1 - "main.py"
Cohesion: 0.10
Nodes (7): create_app(), create_account(), transfer(), Deposit, Transfer, TransferResult, test_idempotency_survives_restart()

### Community 2 - "package.json"
Cohesion: 0.14
Nodes (15): dependencies, react@^19.2.0, react-dom@^19.2.0, devDependencies, vite@^7.3.0, name, private, scripts (+7 more)

### Community 3 - "main.jsx"
Cohesion: 0.22
Nodes (11): AccountField(), accountId(), accountPath(), AmountField(), amountPaise(), ApiError, App(), formatPaise (+3 more)

### Community 5 - "Smart Wallet"
Cohesion: 0.22
Nodes (7): API, Deploy the demo, Repository map, Run locally, Smart Wallet, Verify, Delivery checklist

### Community 9 - "deposit"
Cohesion: 0.39
Nodes (8): deposit(), get_balance(), test_idempotency_keys_are_global_across_mutations(), test_idempotent_create_replays_original_account(), test_idempotent_deposit_replays_and_rejects_changed_payload(), test_new_accounts_have_independent_balances(), test_overflow_rolls_back_the_debit(), test_transfer_moves_entire_balance()

### Community 11 - "test_concurrent_idempotent_transfers_are_applied_once"
Cohesion: 0.50
Nodes (3): test_concurrent_idempotent_transfers_are_applied_once(), test_simultaneous_transfers_conserve_money(), send()

### Community 12 - "test_turso_transactions_and_replay"
Cohesion: 0.40
Nodes (3): client(), test_balances_survive_restart(), test_turso_transactions_and_replay()

## Knowledge Gaps
- **2 isolated node(s):** `smart-wallet-api`, `GRAPHIFY_VIZ_NODE_LIMIT`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 39 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **6 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `main.py` to `test_wallet.py`, `test_incomplete_remote_configuration_fails_closed`, `WalletStore`, `test_turso_transactions_and_replay`?**
  _High betweenness centrality (0.103) - this node is a cross-community bridge._
- **What connects `smart-wallet-api`, `GRAPHIFY_VIZ_NODE_LIMIT` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `main.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09881422924901186 - nodes in this community are weakly interconnected._
- **Why does `WalletStore` connect `WalletStore` to `main.py`?**
  _High betweenness centrality (0.077) - this node is a cross-community bridge._
- **Should `package.json` be split into smaller, more focused modules?**
  _Cohesion score 0.13970588235294118 - nodes in this community are weakly interconnected._
- **Why does `react` connect `package.json` to `main.jsx`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._