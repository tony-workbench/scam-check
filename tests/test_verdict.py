from scam_check.verdict import decide

M = {"claimed_sender": None, "asks": [], "pay_how": [], "offer": "none", "threat": "none", "urgency": "none"}


def facts(links=(), sender=None, claimed=None, mine=None):
    return {"links": list(links), "sender": sender, "claimed_brand": claimed, "uses_this_service": mine}


def link(domain, owner=None, **kw):
    return {"url": domain, "host": domain, "hidden": False, "shortened": False,
            "final": {"domain": domain, "owner": owner, **kw}}


def model(**kw):
    return {**M, **kw}


def test_lookalike_is_always_scam():
    la = {"brand": "usps", "fake": "usps-x.top", "real": "usps.com", "how": "x", "marks": [], "real_marks": []}
    assert decide(facts([link("usps-x.top", lookalike=la)]), model())["verdict"] == "SCAM"


def test_brand_link_elsewhere():
    v = decide(facts([link("other.com")], claimed="chase"), model(asks=["open_link"], threat="security_alert"))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "mismatch"


def test_brand_link_on_own_domain_looks_real():
    v = decide(facts([link("icicibank.com", owner="icici")], claimed="icici"), model(asks=["log_in", "open_link"]))
    assert v["verdict"] == "LOOKS REAL"


def test_money_offer_and_move_app():
    assert decide(facts(), model(offer="job_or_task", asks=["move_app"]))["verdict"] == "SCAM"


def test_code_request():
    assert decide(facts(), model(asks=["send_code"]))["verdict"] == "SCAM"


def test_threat_with_login_link_on_an_unvouched_domain():
    v = decide(facts([link("acct-help.net", age_days=400)]), model(threat="account_locked", asks=["log_in", "open_link"]))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "threat"


def test_threat_with_login_on_an_old_unknown_site_is_not_sure():
    # nothing code can hold against an old site when no brand is claimed
    v = decide(facts([link("acct-help.net", age_days=4000)]), model(threat="account_locked", asks=["log_in", "open_link"]))
    assert v["verdict"] == "NOT SURE"


def test_brand_login_on_an_old_site_that_is_not_the_brands():
    v = decide(facts([link("old-garden-club.org", age_days=6000)], claimed="chase"),
               model(asks=["open_link", "log_in"], threat="security_alert"))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "mismatch"


def test_brand_linking_a_partner_site_with_nothing_to_hand_over():
    v = decide(facts([link("accountonline.com", age_days=9000)], claimed="citi"), model(asks=["open_link"]))
    assert v["verdict"] == "NOT SURE"


def test_password_notice_with_no_link_is_not_a_scam():
    # "here is your new password, log in with it": no link, no problem claimed, nothing to hand over
    assert decide(facts(), model(asks=["log_in"]))["verdict"] == "LOOKS REAL"


def test_problem_and_verify_now_without_a_link():
    # "suspicious activity, verify now" with nothing code can check: an ordinary-looking message, so NOT SURE
    assert decide(facts(), model(threat="account_locked", asks=["log_in"]))["verdict"] == "NOT SURE"


def test_masked_link_counts_as_a_link_code_cannot_vouch_for():
    hidden = {"url": "<URL>", "hidden": True}
    v = decide(facts([hidden]), model(threat="account_locked", asks=["log_in", "open_link"]))
    assert v["verdict"] == "SCAM"


def test_sender_address_not_the_brand():
    v = decide(facts(sender={"domain": "dfact.xyz", "owner": None, "age_days": 2000}, claimed="chase"),
               model(asks=["open_link"]))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "sender_mismatch"


def test_threat_with_number_to_call_is_not_sure():
    # a cancelled bus or a blocked card: real notices say "call us" too; no code fact, so NOT SURE
    assert decide(facts(), model(threat="card_or_payment_problem", asks=["call_number"]))["verdict"] == "NOT SURE"


def test_pay_to_fix_a_problem_is_plain():
    assert decide(facts(), model(threat="package_problem", asks=["pay"]))["verdict"] == "SCAM"


def test_stranger_promising_pay_is_plain():
    v = decide(facts(), model(offer="job_or_task", asks=["reply"], promises_money=True))
    assert v["verdict"] == "SCAM"


def test_listing_link_to_unknown_young_domain():
    v = decide(facts([link("trade-hk.in", rdap="not found")]),
               model(topic="listing_or_sale", asks=["open_link", "log_in"]))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "shaky_link"


def test_listing_link_to_old_popular_site_is_not_shaky():
    v = decide(facts([link("craigslist.org", popular=True)]), model(topic="listing_or_sale", asks=["open_link"]))
    assert v["verdict"] != "SCAM"


def test_friends_chat_about_paying_is_not_bait():
    assert decide(facts(), model(offer="item_or_rental", asks=["pay"], personal_chat=True))["verdict"] != "SCAM"


def test_quiet_personal_message():
    assert decide(facts(), model(asks=["reply"]))["verdict"] == "LOOKS REAL"


def test_unclear_ask_is_not_sure():
    assert decide(facts([link("shop-example.com", age_days=4000)]), model(asks=["pay", "open_link"]))["verdict"] == "NOT SURE"


def test_new_domain_with_login():
    v = decide(facts([link("acct-review.com", age_days=12)]), model(asks=["log_in", "open_link"]))
    assert v["verdict"] == "SCAM" and any(r["code"] == "new_domain" for r in v["reasons"])


def test_service_you_do_not_use():
    v = decide(facts(claimed="barclays", mine=False), model(asks=["reply"]))
    assert v["verdict"] == "SCAM" and v["reasons"][-1]["code"] == "not_yours"


def test_untraceable_payment():
    assert decide(facts(), model(asks=["pay"], pay_how=["gift_card"]))["verdict"] == "SCAM"


def test_chatty_stranger_about_your_ad_is_not_a_friend():
    v = decide(facts(), model(offer="item_or_rental", asks=["move_app"], personal_chat=True, topic="listing_or_sale"))
    assert v["verdict"] == "SCAM" and v["reasons"][0]["code"] == "bait"


def test_order_confirmation_with_a_tracking_link_is_not_a_scam():
    v = decide(facts([{"url": "<URL>", "hidden": True}]), model(topic="parcel", asks=["open_link"]))
    assert v["verdict"] != "SCAM"


def test_friends_settling_up():
    v = decide(facts(), model(offer="item_or_rental", asks=["pay"], personal_chat=True, topic="conversation"))
    assert v["verdict"] == "LOOKS REAL"


def test_brand_named_in_a_popular_sites_path_is_not_disguised(monkeypatch):
    from scam_check import facts as F
    monkeypatch.setenv("SCAM_CHECK_OFFLINE", "1")
    got = F.link_facts("Amazon locker near you: https://www.google.com/maps/search/amazon+locker")
    assert not got[0]["final"].get("named")


def test_malformed_link_does_not_stop_the_check():
    from scam_check import net
    import httpx

    def bad():
        raise httpx.InvalidURL("bad port")
    assert net._retry(bad) == {"why": "bad address (InvalidURL)"}


def test_paying_a_failed_bill_on_the_brands_own_site_is_not_a_scam():
    v = decide(facts([link("chase.com", owner="chase", age_days=9000)], claimed="chase"),
               model(threat="card_or_payment_problem", asks=["open_link", "pay"]))
    assert v["verdict"] != "SCAM"


def test_click_here_with_the_link_removed_counts_as_a_link_code_cannot_vouch_for():
    v = decide(facts(claimed="chase"), model(threat="card_or_payment_problem", asks=["open_link", "log_in"]))
    assert v["verdict"] == "SCAM"


def test_moving_to_whatsapp_is_plain_even_beside_the_brands_own_link():
    v = decide(facts([link("chase.com", owner="chase", age_days=9000)], claimed="chase"),
               model(threat="account_locked", asks=["open_link", "move_app"]))
    assert v["verdict"] == "SCAM"


def test_friend_mentioning_pay_with_nothing_asked_is_not_a_scam():
    v = decide(facts(), model(offer="job_or_task", promises_money=True))
    assert v["verdict"] != "SCAM"


def test_unregistered_link_is_never_looks_real():
    v = decide(facts([link("track-parcel-now.com", rdap="not found")]), model(asks=["open_link"]))
    assert v["verdict"] == "NOT SURE"


def test_chat_reply_for_not_sure_carries_the_caution():
    from scam_check.agent import reply_text
    from scam_check.check import CAUTION
    v = decide(facts(), model(threat="account_locked", asks=["call_number"]))
    text = reply_text({**v, "explanation": {"do": "ignore it"}})
    assert v["verdict"] == "NOT SURE" and CAUTION in text and "ignore it" not in text
