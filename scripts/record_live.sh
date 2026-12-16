#!/usr/bin/env bash
# Record data/run.json for real: Agent Memory, Scam Check and a user agent on local Fetch.ai endpoints,
# ASI:One reading every message. Needs ~/.hermes/.env (ASI_ONE_API_KEY, SCAM_CHECK_SEED, SCAM_USER_SEED,
# SCAM_RUN_MEMORY_SEED or AGENT_MEMORY_SEED) and a checkout of Agent Memory at $AGENT_MEMORY_REPO (default ../agent-memory).
#   ~/.local/run_ipv4.sh scripts/record_live.sh
set -euo pipefail
cd "$(dirname "$0")/.."
set +eu; set -a; . ~/.hermes/.env 2>/dev/null; set +a; set -eu
MEM_REPO="${AGENT_MEMORY_REPO:-../agent-memory}"
TMP="$(mktemp -d)"
export AGENT_MEMORY_DB="$TMP/memory.db" SCAM_CHECK_DB="$TMP/scam.db"
export SCAM_CHECK_NET_CACHE="$PWD/data/net_cache.json"
export AGENT_MEMORY_MODEL="${AGENT_MEMORY_MODEL:-asi1-mini}"
# a separate Agent Memory instance just for this run: its own seed and port, so a running Agent Memory is untouched
export AGENT_MEMORY_SEED="${SCAM_RUN_MEMORY_SEED:-$AGENT_MEMORY_SEED}" AGENT_MEMORY_PORT="${AGENT_MEMORY_PORT_RUN:-8131}"
MEM_PY="$MEM_REPO/.venv/bin/python"; PY=".venv/bin/python"
export AGENT_MEMORY_ADDRESS="$(cd "$MEM_REPO" && "$OLDPWD/$MEM_PY" -m agent_memory address 2>/dev/null || (cd "$OLDPWD" && "$PY" -c 'import os;from uagents.crypto import Identity;print(Identity.from_seed(os.environ["AGENT_MEMORY_SEED"],0).address)'))"
export SCAM_CHECK_ADDRESS="$("$PY" -m scam_check address)"
export USER_SEED="$SCAM_USER_SEED"
pids=()
cleanup() {
  st=$?
  if [ "$st" -ne 0 ]; then tail -20 "$TMP/memory.log" "$TMP/scam.log" 2>/dev/null; fi
  for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; rm -rf "$TMP"
}
trap cleanup EXIT
(cd "$MEM_REPO" && exec "$OLDPWD/$MEM_PY" -m agent_memory serve --local) > "$TMP/memory.log" 2>&1 & pids+=($!)
"$PY" -m scam_check serve --local > "$TMP/scam.log" 2>&1 & pids+=($!)
sleep 12
"$PY" scripts/record_run.py
echo "saved data/run.json"
