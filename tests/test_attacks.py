from tests.attacks import run_all, table
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_attack_table_is_current():
    rows = run_all()
    assert open(os.path.join(ROOT, "docs", "attacks.md")).read() == table(rows)
    blocked = [name for ok, name, *_ in rows if ok]
    assert "Hostile model reports no sender, no ask, no threat for a look-alike link" in blocked
