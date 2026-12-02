#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
export GRAPHIFY_VIZ_NODE_LIMIT=0
exec uvx --from graphifyy==0.9.124 graphify update .
