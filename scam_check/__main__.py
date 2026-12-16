"""python -m scam_check check "message" | demo | attack | serve [--local] | address"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(prog="scam_check")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check one message (needs ASI_ONE_API_KEY)")
    c.add_argument("text")
    c.add_argument("--sender")
    c.add_argument("--no-model", action="store_true", help="skip the model: only the facts code checks count")
    s = sub.add_parser("serve", help="run the Fetch.ai agent")
    s.add_argument("--local", action="store_true", help="local endpoint instead of the Agentverse mailbox")
    sub.add_parser("address", help="print the agent address for SCAM_CHECK_SEED")
    d = sub.add_parser("demo", help="replay the recorded real run, no key needed")
    d.add_argument("--run", default=os.path.join(ROOT, "data", "run.json"))
    sub.add_parser("attack", help="try to get a scam past the checks")
    a = ap.parse_args()
    if a.cmd == "check":
        from .agent import reply_text
        from .check import check
        if a.no_model:
            from .read import clean
            print(reply_text(check(a.text, a.sender, model=clean({}, a.text))))
        else:
            print(reply_text(check(a.text, a.sender, explain=True)))
    elif a.cmd == "serve":
        from .agent import build
        build(local=a.local).run()
    elif a.cmd == "address":
        from uagents.crypto import Identity
        print(Identity.from_seed(os.environ["SCAM_CHECK_SEED"], 0).address)
    elif a.cmd == "demo":
        from .demo import show
        show(json.load(open(a.run)))
    elif a.cmd == "attack":
        sys.path.insert(0, ROOT)
        from tests.attacks import run_all
        rows = run_all(verbose=True)
        sys.exit(0 if rows else 1)


if __name__ == "__main__":
    main()
