from scam_check import links


def domains(text):
    return [lk["domain"] for lk in links.find(text) if not lk["hidden"]]


def test_finds_links_with_and_without_scheme():
    assert domains("Pay at https://amazon-deliveryhub.com now") == ["amazon-deliveryhub.com"]
    assert domains("Confirm:   vinted-pay.cc/12312") == ["vinted-pay.cc"]
    assert domains("Log in at icicibank.com and enter URN") == ["icicibank.com"]
    assert domains("visit:https://i8.ae/oFnG") == ["i8.ae"]
    assert domains("secure ink http:l/ natwestauth.xyz") == ["natwestauth.xyz"]


def test_registered_part_only():
    assert links.registrable("secure.chase.com.login-verify.top") == "login-verify.top"
    assert links.registrable("tools.usps.com") == "usps.com"
    assert links.registrable("my.service.co.uk") == "service.co.uk"
    assert links.registrable("cancel187737-binance-com.web.app") == "cancel187737-binance-com.web.app"


def test_not_links():
    assert domains("Meet at 5.30 ok? File is report.pdf. Email me at bob@gmail.com") == []


def test_hidden_links_are_counted():
    assert [lk["hidden"] for lk in links.find("Click <URL> now")] == [True]


def test_sender_domain():
    assert links.sender_domain('"eChase Center" <manager@dfact.xyz>') == "dfact.xyz"
    assert links.sender_domain("Netflix") is None


def test_unshorten_asks_only_shorteners(monkeypatch):
    calls = []
    monkeypatch.setattr(links.net, "cached", lambda key, fetch: calls.append(key) or
                        {"location": "https://evil-site.top/pay"})
    r = links.unshorten("https://bit.ly/abc")
    assert r == {"resolved": True, "chain": ["https://evil-site.top/pay"], "host": "evil-site.top",
                 "domain": "evil-site.top"}
    assert calls == ["unshorten:https://bit.ly/abc"]     # evil-site.top itself is never contacted


def test_bare_ip_with_a_path_is_a_link():
    found = links.find("Log in at 192.168.10.7/secure now")
    assert found and found[0]["host"] == "192.168.10.7" and found[0]["path"] == "/secure"


def test_odd_scheme_spelling_is_normalised_for_unshortening():
    assert links.find("see hxxp://bit.ly/abc")[0]["norm"] == "http://bit.ly/abc"
