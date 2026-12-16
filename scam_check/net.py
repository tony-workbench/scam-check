"""The only network calls Scam Check makes: RDAP (when a domain was registered), a HEAD request to a
link-shortening service (where a short link points), and a DNS lookup. Every answer is cached in one
JSON file, so a recorded set of checks can be replayed later with no network.

    SCAM_CHECK_NET_CACHE   cache file (default ~/.cache/scam-check/net.json)
    SCAM_CHECK_OFFLINE=1   use only the cache; a missing answer counts as "unknown"
"""
from __future__ import annotations

import json
import os
import socket
import threading
import time
from datetime import datetime, timezone

import httpx

UA = {"User-Agent": "scam-check/1.0 (domain checks only)"}
_lock = threading.Lock()
_cache: dict | None = None
_path: str | None = None


def cache_path() -> str:
    return os.environ.get("SCAM_CHECK_NET_CACHE") or os.path.expanduser("~/.cache/scam-check/net.json")


def _load():
    global _cache, _path
    p = cache_path()
    if _cache is None or _path != p:
        _path = p
        try:
            _cache = json.load(open(p))
        except (OSError, ValueError):
            _cache = {}
    return _cache


def save():
    with _lock:
        if _cache is None:
            return
        os.makedirs(os.path.dirname(os.path.abspath(_path)), exist_ok=True)
        if not offline():
            _cache["asof"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")   # ages in a replay count from here
        tmp = _path + ".tmp"
        with open(tmp, "w") as fh:   # one answer per line
            fh.write("{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}"
                                          for k, v in sorted(_cache.items())) + "\n}\n")
        os.replace(tmp, _path)


def offline() -> bool:
    return os.environ.get("SCAM_CHECK_OFFLINE") == "1"


def cached(key: str, fetch):
    c = _load()
    if key in c:
        return c[key]
    if offline():
        return None
    value = fetch()
    if value is not None and not value.get("transient"):
        with _lock:
            c[key] = value
    return value


def _retry(fn, tries=4):
    wait = 1.0
    for i in range(tries):
        try:
            return fn()
        except (httpx.InvalidURL, httpx.UnsupportedProtocol, UnicodeError) as e:
            return {"why": f"bad address ({type(e).__name__})"}   # a malformed link: unresolvable, not an error
        except ValueError as e:
            return {"transient": True, "why": f"unreadable answer ({type(e).__name__})"}
        except (httpx.HTTPError, OSError) as e:
            if i == tries - 1:
                return {"transient": True, "why": type(e).__name__}
            time.sleep(wait)
            wait *= 3


def head_location(url: str) -> dict:
    """Ask a link-shortening service where a short link points. Redirects are not followed."""
    def go():
        r = httpx.head(url, headers=UA, follow_redirects=False, timeout=10)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
            return {"location": r.headers["location"]}
        return {"location": None, "why": f"HTTP {r.status_code}"}
    return _retry(go)


_bootstrap: dict | None = None


def _rdap_base(tld: str) -> str | None:
    global _bootstrap
    if _bootstrap is None:
        got = cached("rdap-bootstrap", lambda: _retry(
            lambda: {"services": httpx.get("https://data.iana.org/rdap/dns.json", headers=UA, timeout=20).json()["services"]}))
        _bootstrap = {}
        for tlds, urls in (got or {}).get("services", []):
            for t in tlds:
                _bootstrap[t] = urls[0]
    return _bootstrap.get(tld)


def rdap(domain: str) -> dict | None:
    """{'registered': 'YYYY-MM-DD'} or {'registered': None, 'status': 'not found' | 'no rdap' | ...}."""
    def go():
        base = _rdap_base(domain.rsplit(".", 1)[-1])
        if not base:
            return {"registered": None, "status": "no rdap"}
        r = httpx.get(base.rstrip("/") + "/domain/" + domain, headers={**UA, "Accept": "application/rdap+json"},
                      follow_redirects=True, timeout=20)
        if r.status_code == 404:
            return {"registered": None, "status": "not found"}
        if r.status_code == 429 or r.status_code >= 500:
            return {"transient": True, "why": f"HTTP {r.status_code}"}
        if r.status_code != 200:
            return {"registered": None, "status": f"HTTP {r.status_code}"}
        for ev in r.json().get("events", []):
            if ev.get("eventAction") == "registration" and ev.get("eventDate"):
                return {"registered": ev["eventDate"][:10], "status": "ok"}
        return {"registered": None, "status": "no date"}
    return cached(f"rdap:{domain}", lambda: _retry(go))


def resolves(domain: str) -> dict | None:
    def go():
        try:
            socket.getaddrinfo(domain, None)
            return {"resolves": True}
        except socket.gaierror:
            return {"resolves": False}
    return cached(f"dns:{domain}", go)


def age_days(registered: str | None, today: datetime | None = None) -> int | None:
    if not registered:
        return None
    try:
        d = datetime.strptime(registered, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    if today is None and offline():
        asof = _load().get("asof")           # replaying saved answers: count from the day they were saved
        today = datetime.strptime(asof, "%Y-%m-%d").replace(tzinfo=timezone.utc) if asof else None
    return ((today or datetime.now(timezone.utc)) - d).days
