"""Find every link in a message and work out the domain it really goes to.

Nothing here opens a link's page. A shortened link (bit.ly and the like) is unshortened by asking
only the shortening service where it points (one HEAD request, redirects not followed), and only
while the next stop is another known shortener. The final site is never contacted.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
from functools import lru_cache
from urllib.parse import urljoin, urlsplit

import tldextract

from . import net

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True)   # the bundled public-suffix list, no download

# a URL with a scheme or www., or a bare host name with a dot and a public suffix ("vinted-pay.cc/12312")
_URL = re.compile(r"(?i)\b((?:https?:/{1,2}|hxxps?://|ftp://|www\.)[^\s<>\"'()\[\]{}|]+)")
_BARE = re.compile(r"(?i)(?<![@\w.-])((?:[a-z0-9¡-￿](?:[a-z0-9¡-￿-]{0,61}[a-z0-9¡-￿])?\.)+"
                   r"[a-z¡-￿]{2,24})(/[^\s<>\"'()\[\]{}|]*)?")
_EMAIL = re.compile(r"(?i)[a-z0-9._%+-]+@((?:[a-z0-9-]+\.)+[a-z]{2,24})")
_BARE_IP = re.compile(r"(?<![\w.:/@-])((?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3})(/[^\s<>\"'()\[\]{}|]*)(?![\w.])")
HIDDEN = re.compile(r"<URL>|\[URL\]|<LINK>")


@lru_cache(maxsize=1)
def shorteners() -> set[str]:
    return {s["domain"] for s in json.load(open(os.path.join(DATA, "shorteners.json")))}


def is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def to_ascii(host: str) -> str:
    host = host.strip().strip(".").lower()
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError:
        return host


def to_unicode(host: str) -> str:
    try:
        return host.encode("ascii").decode("idna")
    except UnicodeError:
        return host


def registrable(host: str) -> str | None:
    """The part of a host name someone registers: 'secure.chase.com.evil.top' -> 'evil.top'."""
    host = to_ascii(host)
    if not host or is_ip(host):
        return host or None
    e = _extract(host)
    if not e.suffix or not e.domain:
        return None
    return f"{e.domain}.{e.suffix}"


def subdomain(host: str) -> str:
    return _extract(to_ascii(host)).subdomain


def find(text: str) -> list[dict]:
    """Every link in the text: {'url', 'host', 'domain', 'hidden'}; 'hidden' marks a link the data masked."""
    found, seen = [], set()
    for m in _URL.finditer(text):
        raw = m.group(1).rstrip(".,;:!?")
        url = re.sub(r"(?i)^hxxp", "http", raw)
        url = re.sub(r"(?i)^(https?|ftp):/{1,2}", lambda g: g.group(1).lower() + "://", url)
        if not url.lower().startswith(("http", "ftp")):
            url = "http://" + url
        parts = urlsplit(url)
        host = (parts.hostname or "").strip(".")       # user:password@ in front of the host is dropped here
        d = registrable(host)
        if d and host not in seen:
            seen.add(host)
            found.append({"url": raw, "norm": url, "host": to_ascii(host), "domain": d, "hidden": False,
                          "path": (parts.username or "") + " " + parts.path})
    taken = " ".join(f["url"] for f in found)
    for m in _BARE.finditer(text):
        host = m.group(1).rstrip(".")
        if host.lower() in taken.lower() or to_ascii(host) in seen:
            continue
        d = registrable(host)
        # a bare word.word counts only when its last part is a real public suffix and it is not a file name
        if not d or re.search(r"(?i)\.(jpe?g|png|gif|pdf|docx?|xlsx?|zip|exe|txt|html?|php)$", host):
            continue
        if "." not in host.strip(".") or host.replace(".", "").isdigit():
            continue
        seen.add(to_ascii(host))
        found.append({"url": m.group(0).rstrip(".,;:!?"), "host": to_ascii(host), "domain": d, "hidden": False})
    for m in _BARE_IP.finditer(text):
        if m.group(1) not in seen and m.group(1) not in taken:
            seen.add(m.group(1))
            found.append({"url": m.group(0), "norm": "http://" + m.group(0), "host": m.group(1), "domain": m.group(1),
                          "hidden": False, "path": m.group(2) or ""})
    for _ in HIDDEN.finditer(text):
        found.append({"url": "<URL>", "host": None, "domain": None, "hidden": True})
    return found


def sender_domain(sender: str | None) -> str | None:
    """The registrable domain of an email sender ('"PayPal" <service@intl.paypal.com>' -> 'paypal.com')."""
    if not sender:
        return None
    m = _EMAIL.search(sender)
    return registrable(m.group(1)) if m else None


def unshorten(url: str, hops: int = 3) -> dict:
    """Where a shortened link points, asking only the shortening services. Never fetches the final page."""
    chain, current = [], url if "://" in url else "http://" + url
    for _ in range(hops):
        host = to_ascii(urlsplit(current).hostname or "")
        if registrable(host) not in shorteners():
            break
        got = net.cached(f"unshorten:{current}", lambda u=current: net.head_location(u))
        if not got or not got.get("location"):
            return {"resolved": False, "chain": chain, "why": (got or {}).get("why", "no answer")}
        nxt = urljoin(current, got["location"])     # "/x" and "//host/x" are relative to the short link
        chain.append(nxt)
        current = nxt
    final = to_ascii(urlsplit(current).hostname or "")
    if registrable(final) in shorteners():
        return {"resolved": False, "chain": chain, "why": "still shortened after 3 hops"}
    return {"resolved": True, "chain": chain, "host": final, "domain": registrable(final)}
