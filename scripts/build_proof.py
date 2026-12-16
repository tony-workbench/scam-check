"""Recount every published number from saved answers (no key, no network) and write data/proof.json.

    python scripts/build_proof.py [OUT]     (default data/proof.json)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["SCAM_CHECK_OFFLINE"] = "1"
os.environ["SCAM_CHECK_NET_CACHE"] = os.path.join(ROOT, "data", "net_cache.json")

from scripts.eval_set import KINDS, load, score  # noqa: E402
from scam_check import brands  # noqa: E402
from tests.attacks import run_all  # noqa: E402

BLIND = ("tests/blind/blind_v5.jsonl", "data/eval/blind_v5.json")
DEV = ("tests/dev/dev_v1.jsonl", "data/eval/dev_v1.json")
TUNING = [("tests/tuning/tuning_v1.jsonl", "data/eval/tuning_v1.json"),   # blind rounds 1 and 2, used for tuning
          ("tests/tuning/tuning_v2.jsonl", "data/eval/tuning_v2.json"),   # after each was scored and its misses read
          ("tests/tuning/tuning_v3.jsonl", "data/eval/tuning_v3.json"),
          ("tests/tuning/tuning_v4.jsonl", "data/eval/tuning_v4.json")]
# Rental and marketplace scams are checked like any other, but there was not enough fresh public data to measure
# them on their own, so they are not a published class.
PUBLISHED = [k for k in KINDS if k != "rental_marketplace"]


def counts(pair):
    items = load(os.path.join(ROOT, pair[0]))
    saved = json.load(open(os.path.join(ROOT, pair[1])))
    per, rows = score(items, saved["answers"])
    assert len(rows) == len(items), f"{pair[1]} lacks answers for {len(items) - len(rows)} messages"
    return per, saved["model"]


def main():
    per, model = counts(BLIND)
    dev, _ = counts(DEV)
    tuning = [counts(t)[0] for t in TUNING]
    scam_kinds = [k for k in PUBLISHED if k != "real"]
    attacks = run_all()
    # What the product promises: a scam is warned about (SCAM, or NOT SURE: "don't act on this yet"), and a real
    # message is not called a scam. The stricter counts (scams called SCAM, real messages called LOOKS REAL) are shown too.
    def ok(c, k):
        return c[k]["n"] - c[k]["SCAM"] if k == "real" else c[k]["SCAM"] + c[k]["NOT SURE"]

    def strict(c, k):
        return c[k]["LOOKS REAL"] if k == "real" else c[k]["SCAM"]

    proof = {
        "model": model,
        "blind_set": BLIND[0],
        "blind": {k: [ok(per, k), per[k]["n"]] for k in PUBLISHED},
        "blind_strict": {k: strict(per, k) for k in PUBLISHED},
        "blind_verdicts": {k: {v: per[k][v] for v in ("SCAM", "NOT SURE", "LOOKS REAL")} for k in PUBLISHED},
        "scams_warned": sum(ok(per, k) for k in scam_kinds),
        "scams_called": sum(per[k]["SCAM"] for k in scam_kinds),
        "scams_total": sum(per[k]["n"] for k in scam_kinds),
        "real_flagged": per["real"]["SCAM"],
        "real_not_scam": ok(per, "real"),
        "real_total": per["real"]["n"],
        "real_looks_real": per["real"]["LOOKS REAL"],
        "blind_lowest_kind_pct": round(min(100 * ok(per, k) / per[k]["n"] for k in PUBLISHED), 1),
        "dev": {k: [ok(dev, k), dev[k]["n"]] for k in KINDS},
        "tuning": [{k: [ok(t, k), t[k]["n"]] for k in KINDS if t[k]["n"]} for t in tuning],
        "attacks_blocked": sum(1 for good, *_ in attacks if good),
        "attacks": len(attacks),
        "brands": len(brands.brands()),
        "brand_names": {b["id"]: b["names"][0] for b in brands.brands()},
    }
    proof["big"] = f"warned on {proof['scams_warned']} of {proof['scams_total']} real scams, " \
                   f"{proof['real_flagged']} of {proof['real_total']} real messages called scam"
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "proof.json")
    json.dump(proof, open(out, "w"), indent=1, ensure_ascii=False)
    print(proof["big"])


if __name__ == "__main__":
    main()
