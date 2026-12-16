#!/usr/bin/env bash
# One command checks what a reader can check without a key:
# the tests, the recorded real run, the attack table, every published number, and no keys in the repo.
#   ./verify.sh     (after the install step in README.md)
set -uo pipefail
cd "$(dirname "$0")"
# the project's own venv when there is one (README: python3.13 -m venv .venv), else python3
if [ -z "${PYTHON:-}" ] && [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY="${PYTHON:-python3}"; fi
export SCAM_CHECK_OFFLINE=1
passed=0; failed=0
check() {
  local what="$1"; shift
  if out="$("$@" 2>&1)"; then echo "ok    $what"; passed=$((passed + 1))
  else echo "FAIL  $what"; echo "$out" | tail -15 | sed 's/^/      /'; failed=$((failed + 1)); fi
}

check "tests: links, look-alikes, verdict rule, attacks, recorded run, blind set unseen" "$PY" -m pytest -q
check "replay of the recorded real run" bash -c "'$PY' -m scam_check demo | grep -q 'SCAM'"
check "attack table matches docs/attacks.md" "$PY" - <<'PYEOF'
import re, subprocess, sys
out = subprocess.run([sys.executable, "-m", "scam_check", "attack"], check=True, capture_output=True, text=True).stdout
doc = open("docs/attacks.md").read()
rows = [l for l in out.splitlines() if l.startswith(("blocked", "NOT blocked"))]
assert rows
for line in rows:
    m = re.match(r"(NOT blocked|blocked)\s+(.+?)  \((.*)\)$", line)
    assert m, line
    row = f"| {m[2]} | {'blocked' if m[1] == 'blocked' else '**not blocked**'} | {m[3]} |"
    assert row in doc, f"docs/attacks.md lacks: {row}"
PYEOF
check "published numbers match a fresh count from the saved answers" "$PY" - <<'PYEOF'
import json, os, subprocess, sys, tempfile
before = json.load(open("data/proof.json"))
fresh = os.path.join(tempfile.mkdtemp(), "proof.json")
subprocess.run([sys.executable, "scripts/build_proof.py", fresh], check=True, capture_output=True)
assert json.load(open(fresh)) == before, "data/proof.json is out of date: run scripts/build_proof.py"
readme, testing = open("README.md").read(), open("docs/testing.md").read()
label = {"bank_delivery": "bank and parcel", "job": "jobs",
         "account_locked": "account locked", "crypto_investment": "crypto", "real": "real messages"}
blind_n = sum(n for _, n in before["blind"].values())
want = [f"Warned on {before['scams_warned']} of {before['scams_total']} real scams",
        f"{before['real_flagged']} of {before['real_total']} real messages called scam",
        f"{before['scams_called']} called SCAM", f"{before['real_looks_real']} called LOOKS REAL",
        f"{before['attacks_blocked']} of {before['attacks']} blocked", f"{before['brands']} brands",
        f"Real messages never seen while building ({blind_n}:", "20 free checks"]
want += [f"{label[k]} {r}/{n} ({before['blind_strict'][k]})" for k, (r, n) in before["blind"].items()]
for text in want:
    assert text in readme, f"README does not show: {text}"
b = before["blind"]
st = before["blind_strict"]
row = (f"| 5 (published) | {blind_n} messages, `blind_v5` | "
       + " | ".join(f"{r}/{n} ({st[k]})" for k, (r, n) in b.items() if k != "real")
       + f" | {b['real'][0]}/{b['real'][1]} ({st['real']}) |")
assert row in testing, f"docs/testing.md lacks: {row}"
assert f"`data/brands.json` has {before['brands']} brands" in testing
PYEOF
check "live page uses the same run and numbers" bash -c "cmp -s data/run.json web/data/run.json && cmp -s data/proof.json web/data/proof.json"
# a key or seed written as a value; dataset messages (tests/*/*.jsonl) carry long tracking ids, so only key-shaped text counts there
check "no keys or seeds in the repo" bash -c "! git grep --untracked -nIE '(sk[-_][A-Za-z0-9]{20,}|(SEED|KEY|KEY_B64|TOKEN)=[A-Za-z0-9+/_-]{8,})' -- . ':!verify.sh' && ! git grep --untracked -nIE '[0-9a-f]{64}' -- . ':!verify.sh' ':!tests/*/*.jsonl' ':!data/eval/*'"
check "no file over 1500 lines, repo under 20 MB" bash -c "! git ls-files --cached --others --exclude-standard | grep -vE '\\.(jpg|png|gz)$' | xargs wc -l 2>/dev/null | grep -v ' total$' | awk '\$1 > 1500 {print; bad=1} END {exit !bad}' && [ \$(git ls-files --cached --others --exclude-standard | xargs du -ck 2>/dev/null | tail -1 | cut -f1) -lt 20480 ]"

echo
if [ "$failed" -eq 0 ]; then echo "ALL CHECKS PASSED ($passed)"; else echo "$failed FAILED, $passed passed"; exit 1; fi
