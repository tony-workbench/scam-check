"""Is a domain a look-alike of a well-known brand's real domain?

The brands and their real domains are data (data/brands.json, built from Wikidata by
scripts/build_brands.py, a source for every domain). A domain is a look-alike when it is not one of the
brand's real domains and:
  - it spells the brand with swapped look-alike characters (0 for o, rn for m, Cyrillic а for Latin a, ...),
  - or it is one or two typing edits away from the brand's real name ("paypa1", "binenae"),
  - or it carries the brand's name inside an unrelated domain ("amazon-deliveryhub.com", "natwestauth.xyz",
    "chase.com.secure-login.top").
Domains on the list of the most visited sites (data/popular_domains.txt.gz) are never look-alikes:
they are established sites in their own right ("apply.com" is not Apple).
"""
from __future__ import annotations

import difflib
import gzip
import json
import os
import re
import unicodedata
from functools import lru_cache

from .links import registrable, subdomain, to_unicode

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# characters that look alike, mapped to the plain Latin letter they imitate
CONFUSABLE = {"0": "o", "1": "l", "3": "e", "5": "s", "7": "t", "8": "b", "|": "l", "!": "i",
              "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ԁ": "d",
              "ɡ": "g", "һ": "h", "ӏ": "l", "ո": "n", "ս": "u", "ν": "v", "ο": "o", "α": "a", "ı": "i", "ⅼ": "l"}
PAIRS = [("rn", "m"), ("vv", "w"), ("cl", "d"), ("nn", "m")]


@lru_cache(maxsize=1)
def brands() -> list[dict]:
    return json.load(open(os.path.join(DATA, "brands.json")))


@lru_cache(maxsize=1)
def owner_of() -> dict[str, str]:
    """real domain -> brand id"""
    return {d["domain"]: b["id"] for b in brands() for d in b["domains"]}


@lru_cache(maxsize=1)
def popular() -> frozenset[str]:
    p = os.path.join(DATA, "popular_domains.txt.gz")
    if not os.path.exists(p):
        return frozenset()
    return frozenset(gzip.open(p, "rt").read().split())


def by_id(bid: str) -> dict | None:
    return next((b for b in brands() if b["id"] == bid), None)


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKC", s.lower())
    return "".join(CONFUSABLE.get(c, c) for c in s)


def skeleton(s: str) -> str:
    """What a name looks like to a quick reader: look-alike characters folded, hyphens dropped."""
    s = _fold(s)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    for a, b in PAIRS:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", s)


def distance(a: str, b: str) -> int:
    """Edit distance counting a swap of two neighbouring letters as one edit."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def _label(domain: str) -> str:
    """'amazon.co.uk' -> 'amazon' (the registered name without its public suffix), in Unicode."""
    from .links import _extract
    return to_unicode(_extract(domain).domain)


SIMILAR = [set("aceo"), set("il1"), set("nmr"), set("uvw"), set("bdpq"), set("gq9"), set("sz5")]


def _sub(a: str, b: str) -> float:
    if a == b:
        return 0
    return 0.5 if any(a in g and b in g for g in SIMILAR) else 1


def looks_distance(a: str, b: str) -> float:
    """Edit distance where a swap of neighbours or a change between similar-looking letters costs half."""
    d = [[0.0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + _sub(a[i - 1], b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 0.5)
    return d[-1][-1]


def near(fake: str, name: str) -> bool:
    """Close enough to pass for the name at a glance: same first letter, and few (mostly similar-looking) changes."""
    n = len(name)
    if n < 5 or fake == name or fake[:1] != name[:1] or abs(len(fake) - n) > 2:
        return False
    return looks_distance(fake, name) <= (0.5 if n <= 6 else 1.0 if n <= 9 else 1.5)


@lru_cache(maxsize=1)
def main_domain(bid: str) -> str:
    """The brand's own domain to show a person: the one carrying its name, .com first, shortest (amazon.com)."""
    b = by_id(bid)
    if not b or not b["domains"]:
        return ""
    first, keys = skeleton(b["names"][0]), {skeleton(n) for n in b["names"]}
    return min(b["domains"], key=lambda d: (skeleton(_label(d["domain"])) != first,
                                            skeleton(_label(d["domain"])) not in keys,
                                            not d["domain"].endswith(".com"), len(d["domain"])))["domain"]


def _names() -> list[tuple[str, str, str]]:
    """(brand id, a name it goes by, the real domain to show next to a fake) for matching."""
    out = []
    for b in brands():
        main = b["domains"][0]["domain"] if b["domains"] else None
        name_keys = {skeleton(n) for n in b["names"]}
        first = skeleton(b["names"][0])
        doms = sorted(b["domains"], key=lambda d: (skeleton(_label(d["domain"])) != first,
                                                   skeleton(_label(d["domain"])) not in name_keys,
                                                   not d["domain"].endswith(".com"), len(d["domain"])))
        pref = doms[0]["domain"] if doms else main
        seen = set()
        name_sk = [skeleton(n) for n in b["names"]]
        for d in doms:
            lab = skeleton(_label(d["domain"]))
            # a domain's own name counts only when it is the brand's name (cash.app or canada.ca would not)
            if not any(n and (n in lab or (len(n) >= 5 and distance(lab, n) <= 2)) for n in name_sk):
                continue
            if lab and lab not in seen:
                seen.add(lab)
                out.append((b["id"], lab, pref if lab in name_keys else d["domain"]))
        for n in b["names"]:
            k = skeleton(n)
            if k and k not in seen and len(k) >= 4:
                seen.add(k)
                out.append((b["id"], k, pref))
    return out


def check(host: str) -> dict | None:
    """A look-alike finding for this host, or None. Owners' own domains and popular sites are never flagged."""
    d = registrable(host)
    if not d or d in owner_of() or d in popular():
        return None
    label = _label(d)
    lab_sk = skeleton(label)
    sub_sk = skeleton(subdomain(host))
    shown = to_unicode(d)
    best = None
    for bid, name, real in _names():
        n = len(name)
        how = None
        if lab_sk == name and label != name:
            how = "look-alike letters"            # paypa1, аpple (Cyrillic), rnicrosoft
        elif near(lab_sk, name):
            how = "one or two letters changed"    # binenae, bineanc
        elif n >= 4 and name in lab_sk and lab_sk != name:
            how = "brand name inside another domain"   # amazon-deliveryhub, natwestauth
        elif n >= 3 and name in re.split(r"[^a-z0-9]+", _fold(label)) and lab_sk != name:
            how = "brand name inside another domain"   # anz-security, ups-redelivery
        elif n >= 4 and (name in re.split(r"[^a-z0-9]+", _fold(subdomain(host))) or
                         (n >= 5 and name in sub_sk)):
            how = "brand name in front of another domain"   # chase.com.secure-login.top, apple-id.verify.xyz
        elif lab_sk == name and label == name:
            how = "brand name on a different ending"   # paypal.co.xyz style: same name, not the brand's domain
        if how:
            fm, rm = marks(label, _label(real))
            cand = {"brand": bid, "fake": shown, "real": real, "how": how,
                    "marks": fm, "real_marks": rm, "host": to_unicode(host)}
            # prefer the longest brand name matched (more specific)
            if best is None or len(name) > best[0]:
                best = (len(name), cand)
    return best[1] if best else None


def marks(fake_label: str, real_label: str) -> tuple[list[list[int]], list[list[int]]]:
    """Character ranges that differ: in the fake name (extra or changed letters) and in the real name
    (letters the fake left out or changed), to highlight side by side on screen."""
    fake, real = [], []
    sm = difflib.SequenceMatcher(a=fake_label.lower(), b=real_label.lower(), autojunk=False)
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            continue
        if a2 > a1:
            fake.append([a1, a2])
        if b2 > b1:
            real.append([b1, b2])
    return fake, real


def named_in(text: str) -> list[str]:
    """Brands whose name (4+ letters) appears in a piece of a link, such as its path."""
    k = skeleton(text or "")
    return sorted({b["id"] for b in brands() for n in b["names"] if len(skeleton(n)) >= 4 and skeleton(n) in k})


def find_brand(name: str | None) -> str | None:
    """The brand id a claimed sender name refers to, if it is on the list."""
    if not name:
        return None
    k = skeleton(name)
    if not k:
        return None
    for b in brands():
        if b["id"] == k:
            return b["id"]
        for n in b["names"]:
            if skeleton(n) == k:
                return b["id"]
    # "DHL Express Center" -> dhl: a listed name that is a whole word of the claim
    words = re.findall(r"[a-z0-9]+", name.lower())
    for b in brands():
        for n in b["names"]:
            nw = re.findall(r"[a-z0-9]+", n.lower())
            if len("".join(nw)) >= 3 and any(words[i:i + len(nw)] == nw for i in range(len(words))):
                return b["id"]
    # "J.P. Morgan Chase Online" -> chase: a listed name (4+ letters) contained in the claim
    hits = [(len(skeleton(n)), b["id"]) for b in brands() for n in b["names"]
            if len(skeleton(n)) >= 4 and skeleton(n) in k]
    return max(hits)[1] if hits else None
