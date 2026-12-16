"""Every published number is recounted from the saved model answers, with no key and no network."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_proof_matches_a_fresh_count(tmp_path):
    fresh = tmp_path / "proof.json"
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_proof.py"), str(fresh)], check=True,
                   capture_output=True)
    assert json.loads(fresh.read_text()) == json.load(open(os.path.join(ROOT, "data", "proof.json")))


def test_blind_set_is_large_enough():
    p = json.load(open(os.path.join(ROOT, "data", "proof.json")))
    assert len(p["blind"]) == 5
    for kind, (right, n) in p["blind"].items():
        assert n >= 25, kind
