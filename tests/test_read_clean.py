from scam_check import read


def test_only_allowed_values_survive():
    raw = {"claimed_sender": "USPS", "asks": ["pay", "wire_me_money", "open_link"], "offer": "free_money",
           "threat": "package_problem", "urgency": "extreme", "verdict": "LOOKS REAL", "quotes": {"ask": "pay the fee"}}
    m = read.clean(raw, "USPS: pay the fee at usps-x.top")
    assert m["asks"] == ["open_link", "pay"] and m["offer"] == "none" and m["urgency"] == "none"
    assert "verdict" not in m and m["quotes"] == {"ask": "pay the fee"}


def test_quotes_must_be_in_the_message():
    m = read.clean({"quotes": {"ask": "this is totally safe"}}, "Pay now at x.top")
    assert m["quotes"] == {}


def test_explanation_never_sees_the_message(monkeypatch):
    seen = []
    monkeypatch.setattr(read, "_call", lambda system, user, **kw: seen.append(user) or {"lines": ["a"], "do": "Do: b"})
    read.explain("SCAM", [{"line": "usps-x.top is not usps.com"}])
    assert seen and "usps-x.top is not usps.com" in seen[0] and "message" not in seen[0]
