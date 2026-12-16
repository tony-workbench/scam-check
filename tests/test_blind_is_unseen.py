"""The blind set was written by a separate writer who never saw the prompt or the rules; it must share no message
(nor a copy with only digits or spacing changed) with any set looked at while building."""
import glob
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"\d", "0", t.lower())).strip()


def keys(path):
    return {hashlib.sha1(norm(json.loads(line)["text"]).encode()).hexdigest() for line in open(path) if line.strip()}


def test_blind_shares_nothing_with_dev_or_tuning():
    blind = keys(os.path.join(ROOT, "tests", "blind", "blind_v5.jsonl"))
    seen = set()
    for p in glob.glob(os.path.join(ROOT, "tests", "dev", "*.jsonl")) + glob.glob(os.path.join(ROOT, "tests", "tuning", "*.jsonl")):
        seen |= keys(p)
    assert blind and seen and not blind & seen


def test_blind_kinds_have_at_least_25():
    from collections import Counter
    c = Counter(json.loads(line)["kind"] for line in open(os.path.join(ROOT, "tests", "blind", "blind_v5.jsonl")))
    assert len(c) == 5 and min(c.values()) >= 25


def test_every_message_says_where_it_came_from():
    for p in glob.glob(os.path.join(ROOT, "tests", "*", "*.jsonl")):
        for line in open(p):
            d = json.loads(line)
            assert d["source"] and d["source_ref"] and d["license"], (p, d["id"])
