#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
test_dir="$(mktemp -d "${TMPDIR:-/tmp}/smart-wallet-tests.XXXXXXXX")"
trap 'rm -rf -- "$test_dir"' EXIT
export WALLET_DB_PATH="$test_dir/wallet.sqlite3"

(cd "$root/backend" && uv run --locked pytest)
cd "$root/frontend"
npm ci --include=dev
npm run build
if [[ -z "${WALLET_BROWSER_PATH:-}" ]]; then
    ./node_modules/.bin/playwright install chromium
fi
./node_modules/.bin/playwright test
