import pytest

from scam_check import brands


@pytest.mark.parametrize("host,brand", [
    ("amazon-deliveryhub.com", "amazon"), ("natwestauth.xyz", "natwest"), ("card-nab.com", "nab"),
    ("vinted-pay.cc", "vinted"), ("binenae.com", "binance"), ("paypa1.com", "paypal"), ("wellsfarg0.com", "wellsfargo"),
    ("xn--pple-43d.com", "apple"), ("rnicrosoft.com", "microsoft"), ("usps-redeliver.top", "usps"),
    ("secure.chase.com.login-verify.top", "chase"), ("cancel187737-binance-com.web.app", "binance"),
    ("anz-security.com", "anz"), ("netfiix.com", "netflix"),
])
def test_lookalikes(host, brand):
    assert brands.check(host)["brand"] == brand


@pytest.mark.parametrize("host", ["usps.com", "tools.usps.com", "icicibank.com", "amazon.co.uk", "apply.com",
                                  "finance.com", "groups.google.com", "homedepot.com", "boingboing.net", "halusyof.com"])
def test_not_lookalikes(host):
    assert brands.check(host) is None


def test_marks_show_what_differs():
    r = brands.check("paypa1.com")
    assert r["real"] == "paypal.com" and r["marks"] == [[5, 6]]


def test_every_domain_has_a_source():
    for b in brands.brands():
        assert b["domains"], b["id"]
        for d in b["domains"]:
            assert d["source"].startswith("https://"), (b["id"], d)


def test_claimed_names():
    assert brands.find_brand("J.P Mogan Chase") == "chase"
    assert brands.find_brand("U S P S") == "usps"
    assert brands.find_brand("a recruiter") is None


def test_shown_real_domain_is_the_main_one():
    from scam_check.brands import main_domain
    assert main_domain("amazon") == "amazon.com"
