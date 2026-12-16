"""Facts code checks itself about a message: every link's real domain, look-alikes of known brands,
sender against links, domain age (RDAP), and what the user told us about the services they use."""
from __future__ import annotations

import json
import os
from functools import lru_cache

from . import brands, links, net

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
NEW_DOMAIN_DAYS = 180   # registered less than about six months ago


@lru_cache(maxsize=1)
def freemail() -> set[str]:
    return {d["domain"] for d in json.load(open(os.path.join(DATA, "freemail.json")))}


def domain_facts(domain: str, host: str | None = None, lookup: bool = True) -> dict:
    owner = brands.owner_of().get(domain)
    f = {"domain": domain, "owner": owner, "popular": domain in brands.popular(),
         "lookalike": None if owner else brands.check(host or domain), "ip": links.is_ip(domain)}
    if owner or f["popular"] or f["ip"] or not lookup:
        return f
    r = net.rdap(domain) or {}
    f["registered"] = r.get("registered")
    f["rdap"] = r.get("status") or ("unknown" if not r else "ok")
    f["age_days"] = net.age_days(r.get("registered"))
    if f["rdap"] in ("not found",):
        f["resolves"] = (net.resolves(domain) or {}).get("resolves")
    return f


MAX_LOOKUPS = 10   # every link is compared with the brand list; only the first ten are looked up on the network


def link_facts(text: str) -> list[dict]:
    out = []
    for n, lk in enumerate(links.find(text)):
        lookup = n < MAX_LOOKUPS
        if lk["hidden"]:
            out.append({"url": "<URL>", "hidden": True})
            continue
        item = {"url": lk["url"], "host": lk["host"], "hidden": False, "shortened": lk["domain"] in links.shorteners()}
        target_host, target = lk["host"], lk["domain"]
        if item["shortened"] and lookup:
            u = links.unshorten(lk.get("norm") or lk["url"])
            item["unshortened"] = u
            if u.get("resolved"):
                target_host, target = u["host"], u["domain"]
            else:
                target_host = target = None
        elif item["shortened"]:
            target_host = target = None
        if target:
            item["final"] = domain_facts(target, target_host, lookup)
            if target == lk["domain"] and not item["final"].get("popular"):
                # brands named in the address after the host ("/signin.ebay.com/...") on a site that is not theirs
                owner = item["final"].get("owner")
                item["final"]["named"] = [b for b in brands.named_in(lk.get("path", "")) if b != owner]
        out.append(item)
    return out


def sender_facts(sender: str | None) -> dict | None:
    d = links.sender_domain(sender)
    if not d:
        return None
    f = domain_facts(d)
    f["freemail"] = d in freemail()
    return f


def gather(text: str, sender: str | None, model: dict, services: dict | None = None) -> dict:
    """All facts for the verdict. `model` is what read.read() returned; `services` what the user told
    Agent Memory ({"banks": [...], "delivery": [...]}, brand names as they said them)."""
    lf = link_facts(text)
    sf = sender_facts(sender)
    claimed = brands.find_brand(model.get("claimed_sender"))
    if not claimed and sender:   # the display name of an email sender also claims a brand ("eChase Center")
        claimed = brands.find_brand(sender.split("<")[0])
    b = brands.by_id(claimed) if claimed else None
    mine = None
    if services and b and b["kind"] in ("bank", "delivery"):
        told = services.get("banks" if b["kind"] == "bank" else "delivery") or []
        ids = {brands.find_brand(t) for t in told}
        if told:
            mine = claimed in ids
    return {"links": lf, "sender": sf, "claimed_brand": claimed,
            "claimed_kind": b["kind"] if b else None, "uses_this_service": mine}
