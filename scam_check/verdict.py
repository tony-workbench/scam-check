"""The verdict rule: SCAM, LOOKS REAL or NOT SURE, decided here from facts, never by the model.

Inputs are the facts code checked (facts.gather) and the fields the model copied out of the message
(read.read: who it claims to be, what it asks, what it offers, what problem it says you have, what it is about).

Words used below:
  own link      a link on the claimed brand's real domain (Wikidata list); with no brand claimed, any known
                brand's real domain; or, for a sender not on the list,
                on a domain carrying the sender's name that was registered over a year ago (RDAP)
  shaky link    a link code cannot vouch for: a look-alike, a bare internet address, a domain registered in the
                last three years or not registered at all (RDAP), no RDAP answer, a short link that will not
                unshorten, a link the data hid, or a link the message
                points to that did not come through (removed by the source, or lost when pasted)
  a way in      something the scammer can use: a link that is not an own link, a phone number to call, another
                app, payment, card or personal details, a code, an app to install, or a reply to a problem

Two kinds of evidence make a SCAM:
  code facts    what code checked itself: look-alikes, the brand's real domains, link and sender domains, RDAP age,
                what the user told Agent Memory
  plain asks    asks that are a scam on their face, whoever sends them: send back a code; pay (unless every link
                is the brand's own site), or move to another app, to get money or fix a problem; pay by gift card, crypto or wire; hand over bank or personal
                details for an offer; a stranger promising a sum of money (a salary per day, a prize, profits) and
                asking for something
What the model read about an ordinary-looking message (a bank, a parcel, an account, a job reply) is never enough on
its own: without a code fact or a plain ask, the reason it gives says NOT SURE.

SCAM when any of these holds:
  1. a link or the sender's address is a look-alike of a known brand's real domain (always),
  1b. it claims a known brand and a link names that brand in its address but goes to another site
     ("mujweb.cz/updatecreditcard/signin-eBay"),
  2. it claims a known brand and asks, threatens or offers money, but a shaky link is used instead of the
     brand's domain; or the link is another established site and you are told to log in, pay or give details
     there, or to fix a problem; or it was sent from an address that is not the brand's (a free email address,
     or a domain that is neither the brand's nor a well-known sending service),
  3. it asks you to send back a code,
  4. it offers money (a prize, a job, returns, funds waiting, a rental or a buyer) with a way in,
     unless it is a chat between people who know each other with no link,
  4b. a stranger promises a sum of money out of the blue,
  5. it wants payment by gift card, crypto or wire transfer, and offers money, claims a problem or asks you to pay,
  6. it says you have a problem (account locked, payment failed, parcel held, a fine, a sign-in alert) and gives
     a way in that is not an own link,
  7. a link on a domain registered in the last six months, or on a bare internet address, comes with a risky ask
     (log in, pay, give details, send a code, call, install) or with a problem or a money offer,
  8. it claims a bank or delivery service you told us you do not use, and asks or threatens,
  9. it is about your account, a payment, a parcel or your listing, comes from someone who does not know you,
     and asks you to log in, pay or give details through a shaky link.
Rules 3, 4, 4b, 5, 6 and 9 rest on the model's reading, so each says SCAM only with a shaky link or a plain ask;
otherwise it says NOT SURE.
NOT SURE, never LOOKS REAL, when a link goes to a domain that is not registered, months old or a bare address.
LOOKS REAL when none holds and either nothing risky is asked (a login with no link and no problem is not risky)
and nothing threatened or wanted back for an offer, or every link is an own link, nothing asks you to act
outside those links and no payment by gift card, crypto or wire is asked, or it is a chat between people who know
each other with no link, no problem and nothing that hands over an account. Otherwise NOT SURE.

The model's "people who know each other" is not taken for a message about your listing, a job, an investment
or a prize: those come from strangers.
"""
from __future__ import annotations

from . import brands
from .facts import NEW_DOMAIN_DAYS

ESTABLISHED_DAYS = 3 * 365
RISKY_ASKS = {"log_in", "pay", "card_or_bank_details", "personal_details", "send_code", "install_app", "call_number"}
UNTRACEABLE = {"gift_card", "crypto", "wire_transfer"}
MONEY = {"prize_or_gift", "job_or_task", "investment_or_returns", "money_waiting", "item_or_rental"}
OFF_LINK = {"call_number", "move_app", "send_code", "card_or_bank_details", "personal_details", "install_app", "pay"}
TOUCHY_TOPICS = {"account", "money_or_payment", "parcel", "listing_or_sale"}
OFFER_WORDS = {"prize_or_gift": "a prize", "job_or_task": "a job", "investment_or_returns": "easy profits",
               "money_waiting": "money waiting for you", "item_or_rental": "a deal between strangers"}
THREAT_WORDS = {"account_locked": "your account is locked", "card_or_payment_problem": "your card or payment failed",
                "package_problem": "your parcel is stuck", "fine_debt_or_legal": "you owe a fine",
                "security_alert": "someone used your account"}
TOPIC_WORDS = {"account": "your account", "money_or_payment": "a payment", "parcel": "a parcel",
               "listing_or_sale": "your sale"}
ASK_WORDS = {"log_in": "log in", "pay": "pay", "card_or_bank_details": "give card details",
             "personal_details": "give your details", "send_code": "send a code", "install_app": "install an app",
             "call_number": "call a number", "move_app": "move to another app", "open_link": "open a link",
             "reply": "reply"}


def _name(bid):
    b = brands.by_id(bid)
    return b["names"][0] if b else bid


def shaky(f: dict) -> bool:
    """A domain code cannot vouch for."""
    if f.get("owner") or f.get("popular"):
        return False
    if f.get("lookalike") or f.get("ip"):
        return True
    age = f.get("age_days")
    return age is None or age < ESTABLISHED_DAYS


def decide(facts: dict, model: dict) -> dict:
    asks = set(model.get("asks") or [])
    offer = model.get("offer", "none")
    threat = model.get("threat", "none")
    pay_how = set(model.get("pay_how") or [])
    # a first message about your listing, a job, an investment or a prize is from a stranger, however chatty it sounds
    personal = bool(model.get("personal_chat")) and model.get("topic") not in {"listing_or_sale", "job", "investment",
                                                                                  "prize"}
    claimed = facts.get("claimed_brand")
    claimed_name = brands.skeleton(model.get("claimed_sender") or "")
    reasons: list[dict] = []

    def add(code, line, level="scam", pic=None, **data):
        reasons.append({"code": code, "level": level, "line": line, "pic": pic or code, **data})

    visible = [lk for lk in facts["links"] if not lk["hidden"]]
    finals = [lk["final"] for lk in visible if lk.get("final")]
    unresolved = [lk for lk in visible if lk.get("shortened") and not lk.get("final")]
    hidden = [lk for lk in facts["links"] if lk["hidden"]]
    # the message says "open the link" but no link came through (the source removed it): a link code cannot vouch for
    missing = "open_link" in asks and not visible and not hidden
    has_link = bool(visible or hidden or missing)
    sender = facts.get("sender")

    def own(f):
        if claimed is not None:
            return f.get("owner") == claimed
        if f.get("owner"):
            return True           # no brand claimed, and the link is on a known brand's real site
        label = brands.skeleton(f["domain"].split(".")[0])
        return len(claimed_name) >= 4 and claimed_name in label and \
            (f.get("popular") or (f.get("age_days") or 0) >= 365)

    all_links_own = bool(visible) and not hidden and not unresolved and all(own(f) for f in finals)
    shaky_links = [f for f in finals if not own(f) and shaky(f)]
    any_shaky = bool(shaky_links or unresolved or hidden or missing)
    if "log_in" in asks and not has_link and threat == "none" and offer not in MONEY:
        asks.discard("log_in")          # "here is your password, log in" with no link and no problem gives no way in
    way_in = (has_link and not all_links_own) or bool(asks & OFF_LINK) or ("log_in" in asks and not has_link) or \
        ("reply" in asks and (threat != "none" or offer in MONEY))

    # 1. look-alike of a known brand: always a scam
    for f in finals + ([sender] if sender else []):
        if f.get("lookalike"):
            la = f["lookalike"]
            add("lookalike", f"{la['fake']} is not {la['real']}", pic="lookalike", **la)
            break

    # 1b. a link that names the claimed brand in its address, on a site that is not the brand's
    if claimed and not reasons:
        for f in finals:
            if claimed in (f.get("named") or []) and f.get("owner") != claimed:
                real = brands.main_domain(claimed)
                add("disguised", f"The link names {_name(claimed)} but goes to {f['domain']}", pic="lookalike",
                    brand=claimed, link=f["domain"], real=real)
                break

    # 2. claims a known brand, but uses a shaky link or address instead of the brand's domain
    acts = bool(asks - {"reply"}) or threat != "none" or offer in MONEY
    if claimed and acts and not reasons:
        other = [f for f in finals if not own(f) and f.get("owner") != "whatsapp"]
        real = brands.main_domain(claimed)
        if any(shaky(f) for f in other):
            f = next(f for f in other if shaky(f))
            add("mismatch", f"Says {_name(claimed)}, link goes to {f['domain']}", pic="mismatch",
                brand=claimed, link=f["domain"], real=real)
        elif sender and not own(sender) and not (sender.get("popular") and not sender.get("freemail")):
            add("sender_mismatch", f"Says {_name(claimed)}, sent from {sender['domain']}", pic="mismatch",
                brand=claimed, link=sender["domain"], freemail=sender.get("freemail", False))
        elif other:
            # an established site that is not the brand's: a mismatch when it is where you are told to log in, pay or
            # hand over details, or to fix a problem; otherwise brands do link to partner sites, so NOT SURE
            hands_over = threat != "none" or bool(asks & {"log_in", "pay", "card_or_bank_details", "personal_details"})
            add("mismatch" if hands_over else "other_site", f"Says {_name(claimed)}, link goes to {other[0]['domain']}"
                if hands_over else f"Link goes to {other[0]['domain']}, not {real}",
                level="scam" if hands_over else "warn", pic="mismatch", brand=claimed, link=other[0]["domain"], real=real)

    # Two kinds of evidence. A plain ask is a scam on its face, whoever sends it: send back a code, pay to get money
    # or to fix a problem, pay by gift card, crypto or wire, move to another app for an offer or a problem, hand over
    # bank or personal details for an offer, or a stranger promising a sum of money (a salary per day, a prize, profits)
    # and asking for something.
    # Anything that reads like ordinary service mail (a bank, a parcel, an account, a job reply) is called SCAM only
    # when code also found a fact: a link it cannot vouch for (unknown, young, unregistered, a bare address, a short
    # link that will not unshorten, one the data masked, or one the message points to that did not come through).
    # Without either, the same reason says NOT SURE.
    doubt = bool(shaky_links or unresolved or hidden or missing)
    # paying through the brand's own site is not a plain ask: a real bill says "payment failed, pay at chase.com"
    only_own = bool(finals) and all(own(f) for f in finals) and not (hidden or unresolved)
    plain = "send_code" in asks or bool(pay_how & UNTRACEABLE) or \
        ((("pay" in asks and not only_own) or "move_app" in asks) and (offer in MONEY or threat != "none")) or \
        (offer in MONEY and bool(asks & {"card_or_bank_details", "personal_details"})) or \
        (offer in {"prize_or_gift", "job_or_task", "investment_or_returns"} and bool(model.get("promises_money"))
         and not personal and bool(asks))
    model_level = "scam" if doubt or plain else "warn"

    # 3. asks you to send back a code
    if "send_code" in asks:
        add("code", "Asks you to send a code", pic="code")

    # 4. money offered, with a way in
    if offer in MONEY and way_in and not (personal and not has_link and "move_app" not in asks):
        how = sorted(asks & {"move_app", "pay", "open_link", "reply", "log_in", "personal_details", "call_number"})
        add("bait", f"Offers {OFFER_WORDS[offer]}, asks you to {ASK_WORDS[how[0]] if how else 'act'}",
            level=model_level, pic=offer, offer=offer)

    # 4b. an unasked-for promise of a sum of money (a salary per day, a prize, profits) from someone code cannot verify
    if offer in {"prize_or_gift", "job_or_task", "investment_or_returns"} and model.get("promises_money") \
            and not personal and not all_links_own and not any(r["code"] == "bait" for r in reasons):
        add("bait", f"Promises {OFFER_WORDS[offer]} out of the blue", level=model_level, pic=offer, offer=offer)

    # 5. untraceable payment
    if pay_how & UNTRACEABLE and (offer in MONEY or threat != "none" or "pay" in asks):
        add("untraceable", f"Wants payment by {sorted(pay_how & UNTRACEABLE)[0].replace('_', ' ')}", pic="pay")

    # 6. a problem to fix, with a way in that is not the brand's own site
    acting = asks & (RISKY_ASKS | {"open_link"})
    if threat != "none" and acting and way_in:
        add("threat", f"Says {THREAT_WORDS[threat]}, asks you to {ASK_WORDS[sorted(acting)[0]]}",
            level=model_level, pic=threat, threat=threat)

    # 7. a login or payment through a brand-new domain or a bare address
    new = [f for f in finals if not f.get("owner") and (f.get("ip") or
                                                        (f.get("age_days") is not None and f["age_days"] < NEW_DOMAIN_DAYS))]
    if new and (asks & RISKY_ASKS or (asks & {"open_link"} and (threat != "none" or offer in MONEY))):
        n = new[0]
        add("new_domain", f"{n['domain']} is a bare internet address" if n.get("ip") else
            f"{n['domain']} was registered {n['age_days']} days ago", pic="new_domain",
            domain=n["domain"], age_days=n.get("age_days"))

    # 8. a bank or delivery service you told us you do not use
    if facts.get("uses_this_service") is False and (asks or threat != "none"):
        add("not_yours", f"You don't use {_name(claimed)}", pic="not_yours", brand=claimed)

    # 9. about your account, money, parcel or sale, from a stranger, through a shaky link
    topic = model.get("topic")
    if topic in TOUCHY_TOPICS and not personal and "open_link" in asks and doubt and asks & RISKY_ASKS \
            and not any(r["level"] == "scam" for r in reasons):
        where = shaky_links[0]["domain"] if shaky_links else "an address it hides"
        add("shaky_link", f"A link about {TOPIC_WORDS[topic]} goes to {where}", pic="mismatch",
            link=shaky_links[0]["domain"] if shaky_links else None)

    # 7b. a link to a domain that is not registered, months old or a bare address never "asks for nothing risky"
    raw = [f for f in finals if not own(f) and not f.get("popular") and (f.get("rdap") == "not found" or f in new)]
    if raw and not any(r["level"] == "scam" for r in reasons):
        r0 = raw[0]
        add("unregistered" if r0.get("rdap") == "not found" else "new_domain",
            f"{r0['domain']} is not a registered domain" if r0.get("rdap") == "not found" else
            f"{r0['domain']} is a bare internet address" if r0.get("ip") else
            f"{r0['domain']} was registered {r0['age_days']} days ago", level="warn", pic="new_domain",
            domain=r0["domain"], age_days=r0.get("age_days"))

    if any(r["level"] == "scam" for r in reasons):
        verdict = "SCAM"
    else:
        # nothing risky asked, no problem claimed, and no offer that wants something back
        quiet = not (asks & RISKY_ASKS) and threat == "none" and "move_app" not in asks and \
            not (offer in MONEY and asks - {"reply"})
        # friends settling up in a chat, with no link and nothing that hands over an account
        friends = personal and not has_link and threat == "none" and \
            not asks & {"send_code", "card_or_bank_details", "move_app", "install_app", "log_in"}
        if unresolved and not all_links_own:
            verdict = "NOT SURE"
            add("short_link", "A short link hides where it goes", level="warn", pic="unsure")
        elif all_links_own and not pay_how & UNTRACEABLE and not asks & OFF_LINK:
            verdict = "LOOKS REAL"
            who = _name(claimed) if claimed else model.get("claimed_sender") or "the sender"
            add("own_domain", f"Every link is {who}'s real site", level="ok", pic="own_domain")
        elif (quiet or friends) and not any(r["level"] == "warn" for r in reasons):
            verdict = "LOOKS REAL"
            add("nothing_asked", "Asks for nothing risky", level="ok", pic="nothing_asked")
        else:
            verdict = "NOT SURE"
            what = sorted(asks & RISKY_ASKS) or sorted(asks)
            add("unsure", f"Asks you to {ASK_WORDS[what[0]] if what else 'act'}; can't confirm who sent it",
                level="warn", pic="unsure")
    return {"verdict": verdict, "reasons": reasons}
