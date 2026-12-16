"""The recorded real run (data/run.json) must replay: the verdict rule, run again today with no key and no network
on what the model read and what Agent Memory returned in that run, gives the same verdict and reasons."""
import json
import os

from scam_check import facts, verdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = json.load(open(os.path.join(ROOT, "data", "run.json")))


def test_every_check_replays():
    checked = [s for s in RUN["steps"] if s.get("check")]
    assert len(checked) >= 4
    for s in checked:
        c = s["check"]
        services = s.get("memory") or None
        f = facts.gather(s["user_says"], s.get("sender") or "", c["read"], services)
        again = verdict.decide(f, c["read"])
        assert again["verdict"] == c["verdict"], s["id"]
        assert [r["code"] for r in again["reasons"]] == [r["code"] for r in c["reasons"]], s["id"]


def test_the_run_shows_each_verdict_and_memory():
    by = {s["id"]: s for s in RUN["steps"]}
    assert by["fake_link"]["check"]["reasons"][0]["code"] == "lookalike"
    assert any(r["code"] == "not_yours" for r in by["not_yours"]["check"]["reasons"])
    assert by["real"]["check"]["verdict"] == "LOOKS REAL"
    assert by["job"]["check"]["verdict"] == "SCAM"
    assert by["caution"]["check"]["verdict"] == "NOT SURE"


def test_messages_come_from_the_dev_set():
    dev = {json.loads(line)["text"] for line in open(os.path.join(ROOT, "tests", "dev", "dev_v1.jsonl"))}
    for s in RUN["steps"]:
        if s.get("check"):
            assert s["user_says"] in dev
