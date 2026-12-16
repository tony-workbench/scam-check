"""Score a set of real messages: the model reads each one (answers saved, so a rerun only reads what is
missing), code checks every link (answers saved in data/net_cache.json), the rule decides.

    ~/.local/run_ipv4.sh python scripts/eval_set.py tests/dev/dev_v1.jsonl data/eval/dev_v1.json
    SCAM_CHECK_OFFLINE=1 python scripts/eval_set.py ... --no-model   # rescore from saved answers only
A scam kind counts as right only when the verdict is SCAM; a real message only when it is LOOKS REAL.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SCAM_CHECK_NET_CACHE", os.path.join(ROOT, "data", "net_cache.json"))

from scam_check import net, read  # noqa: E402
from scam_check.check import check  # noqa: E402

KINDS = ["bank_delivery", "job", "rental_marketplace", "account_locked", "crypto_investment", "real"]


def expected(kind):
    return "LOOKS REAL" if kind == "real" else "SCAM"


def detokenize(text):
    """The Enron-Spam 'preprocessed' corpus put spaces around punctuation, so 'http://pep.enron.com' reads
    'http : / / pep . enron . com'. Put links and addresses back together; nothing else is changed."""
    def join(m):
        return re.sub(r" ([.:/@\-]) ?| ([.:/@\-])", lambda g: g.group(1) or g.group(2), m.group(0)).replace(" ", "")
    text = re.sub(r"(?i)https? : / / [\w-]+(?: [.] [\w-]+)+(?: / [\w.-]+(?: [.] [\w-]+)*)*", join, text)
    text = re.sub(r"(?i)\bwww [.] [\w-]+(?: [.] [\w-]+)+", join, text)
    return re.sub(r"(?i)\b[\w.-]+ @ [\w-]+(?: [.] [\w-]+)+", join, text)


def save(saved, out):
    """{"model": ..., "answers": {id: answer}} with one answer per line."""
    rows = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(saved["answers"].items()))
    with open(out, "w") as fh:
        fh.write(f'{{"model": {json.dumps(saved["model"])}, "answers": {{\n{rows}\n}}}}\n')


def load(path):
    items = [json.loads(line) for line in open(path) if line.strip()]
    for it in items:
        if (it.get("source") or "").lower().startswith("enron"):
            it["text"] = detokenize(it["text"])
    return items


def score(items, answers):
    per = defaultdict(Counter)
    rows = []
    for it in items:
        a = answers.get(it["id"])
        if a is None:
            continue
        r = check(it["text"], it.get("sender"), it.get("subject"), model=a)
        ok = r["verdict"] == expected(it["kind"])
        per[it["kind"]]["n"] += 1
        per[it["kind"]]["right"] += ok
        per[it["kind"]][r["verdict"]] += 1
        rows.append({"id": it["id"], "kind": it["kind"], "verdict": r["verdict"], "ok": ok,
                     "reasons": [x["code"] for x in r["reasons"]]})
    return per, rows


def main():
    src, out = sys.argv[1], sys.argv[2]
    items = load(src)
    saved = json.load(open(out)) if os.path.exists(out) else {"model": read.MODEL, "answers": {}}
    answers = saved["answers"]
    if "--no-model" not in sys.argv:
        todo = [it for it in items if it["id"] not in answers]

        def go(it):
            try:
                return it["id"], read.read(it["text"], it.get("sender"), it.get("subject"))
            except read.ModelError as e:
                print("model failed", it["id"], e)
                return it["id"], None
        with ThreadPoolExecutor(int(os.environ.get("EVAL_THREADS", "2"))) as pool:
            for i, (iid, a) in enumerate(pool.map(go, todo)):
                if a is not None:
                    answers[iid] = a
                if i % 10 == 9:   # save as we go, so a stop resumes from here
                    save(saved, out)
        save(saved, out)
    per, rows = score(items, answers)
    net.save()
    for k in KINDS:
        c = per.get(k)
        if c:
            print(f"{k:20} {c['right']}/{c['n']}  SCAM {c['SCAM']}  NOT SURE {c['NOT SURE']}  LOOKS REAL {c['LOOKS REAL']}")
    if "-v" in sys.argv:
        for r in rows:
            if not r["ok"]:
                print("  miss", r["id"], r["kind"], r["verdict"], r["reasons"])


if __name__ == "__main__":
    main()
