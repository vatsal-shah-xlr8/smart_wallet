#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for tool in uv node npm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Missing prerequisite: %s. See README.md for setup.\n' "$tool" >&2
        exit 1
    fi
done

printf 'Checking backend dependencies…\n'
cd "$root/backend"
uv sync --locked
python="$(uv run --no-sync python -c 'import sys; print(sys.executable)')"

printf 'Checking frontend dependencies…\n'
cd "$root/frontend"
dependency_stamp=node_modules/.wallet-dependencies
dependency_state="$(cksum package.json package-lock.json)"
if [[ ! -f "$dependency_stamp" ]] ||
    [[ "$(cat "$dependency_stamp")" != "$dependency_state" ]] ||
    ! npm ls --all --include=dev >/dev/null 2>&1; then
    npm ci --include=dev
    printf '%s\n' "$dependency_state" > "$dependency_stamp"
fi

backend_pid=
frontend_pid=
cleanup() {
    local pid
    for pid in "$frontend_pid" "$backend_pid"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    wait 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

(
    cd "$root/backend"
    set -- "$python" -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
    if [[ -f "$root/.env" ]]; then
        exec uv run --no-sync --env-file "$root/.env" -- "$@"
    fi
    exec "$@"
) &
backend_pid=$!
node ./node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort &
frontend_pid=$!

printf 'Wallet UI: http://127.0.0.1:5173\nAPI docs:  http://127.0.0.1:8000/docs\nPress Ctrl+C to stop both services.\n'

while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do
    sleep 1
done

printf 'A wallet service stopped. Check its output above.\n' >&2
exit 1
