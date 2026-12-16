"""Paid checks: a few free checks per caller, then packs bought with the Fetch.ai Payment Protocol.

    SCAM_CHECK_FREE (20)   SCAM_CHECK_PACK (100)   SCAM_CHECK_PRICE ("1")
    SCAM_CHECK_PAY_METHOD ("fet_direct")   SCAM_CHECK_NETWORK ("testnet": TESTFET; "mainnet": FET)

A payment counts only after the transaction is found on the Fetch.ai ledger, succeeded, carries the
offer's reference as its memo, and moved at least the price to this agent's wallet.
"""
from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from decimal import Decimal, InvalidOperation

import httpx

AFET = Decimal(10) ** 18
NETWORKS = {
    "testnet": {"currency": "TESTFET", "denom": "atestfet", "ledger": "https://rest-dorado.fetch.ai"},
    "mainnet": {"currency": "FET", "denom": "afet", "ledger": "https://rest-fetchhub.fetch.ai"},
}


def settings():
    return {"free": int(os.environ.get("SCAM_CHECK_FREE", "20")), "pack": int(os.environ.get("SCAM_CHECK_PACK", "100")),
            "price": os.environ.get("SCAM_CHECK_PRICE", "1"), "method": os.environ.get("SCAM_CHECK_PAY_METHOD", "fet_direct"),
            **NETWORKS[os.environ.get("SCAM_CHECK_NETWORK", "testnet")]}


def amount(x):
    try:
        d = Decimal(str(x))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() and d >= 0 else None


class Ledger:
    """Calls used and packs bought, per calling agent, in one SQLite file."""

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        for sql in ("CREATE TABLE IF NOT EXISTS calls (caller TEXT, kind TEXT)",
                    "CREATE TABLE IF NOT EXISTS credits (caller TEXT PRIMARY KEY, calls INTEGER NOT NULL)",
                    "CREATE TABLE IF NOT EXISTS offers (reference TEXT PRIMARY KEY, caller TEXT NOT NULL, used INTEGER DEFAULT 0)",
                    "CREATE TABLE IF NOT EXISTS payments (transaction_id TEXT PRIMARY KEY, caller TEXT, reference TEXT,"
                    " amount TEXT, currency TEXT, calls INTEGER)"):
            self.db.execute(sql)

    def used(self, caller, kind="check"):
        with self.lock:
            self.db.execute("INSERT INTO calls VALUES (?, ?)", (caller, kind))

    def left(self, caller):
        s = settings()
        with self.lock:
            used = self.db.execute("SELECT COUNT(*) FROM calls WHERE caller=?", (caller,)).fetchone()[0]
            bought = self.db.execute("SELECT calls FROM credits WHERE caller=?", (caller,)).fetchone()
        return s["free"] + (bought[0] if bought else 0) - used

    def offer(self, caller):
        s = settings()
        with self.lock:
            row = self.db.execute("SELECT reference FROM offers WHERE caller=? AND used=0", (caller,)).fetchone()
            ref = row[0] if row else uuid.uuid4().hex
            if not row:
                self.db.execute("INSERT INTO offers(reference, caller) VALUES (?,?)", (ref, caller))
        return ref, {"amount": s["price"], "currency": s["currency"], "payment_method": s["method"]}, \
            f"{s['pack']} Scam Check checks"

    def accept(self, caller, reference, transaction_id, funds, recipient, verify=None):
        s = settings()
        verify = verify or ledger_has
        with self.lock:
            row = self.db.execute("SELECT used FROM offers WHERE reference=? AND caller=?", (reference, caller)).fetchone()
        if row is None or row[0]:
            return False, "no open offer with this reference"
        paid, price = amount(funds.get("amount")), amount(s["price"])
        if str(funds.get("currency")) != s["currency"] or paid is None or price is None or paid < price:
            return False, "amount or currency does not match the offer"
        tx = str(transaction_id or "").strip().lower()
        if not tx:
            return False, "no transaction id"
        with self.lock:
            if self.db.execute("SELECT 1 FROM payments WHERE transaction_id=?", (tx,)).fetchone():
                return False, "this transaction was already used"
        if not verify(tx, recipient, price, reference):
            return False, "payment could not be verified"
        with self.lock:   # check and spend in one step, so the same transfer or offer cannot be used twice
            if self.db.execute("SELECT 1 FROM payments WHERE transaction_id=?", (tx,)).fetchone() or \
                    self.db.execute("SELECT used FROM offers WHERE reference=?", (reference,)).fetchone()[0]:
                return False, "this transaction was already used"
            self.db.execute("UPDATE offers SET used=1 WHERE reference=?", (reference,))
            self.db.execute("INSERT INTO payments VALUES (?,?,?,?,?,?)",
                            (tx, caller, reference, str(funds.get("amount")), s["currency"], s["pack"]))
            self.db.execute("INSERT INTO credits(caller, calls) VALUES (?, ?) ON CONFLICT(caller) DO UPDATE SET calls = calls + ?",
                            (caller, s["pack"], s["pack"]))
        return True, f"{s['pack']} checks added"


def ledger_has(transaction_id, recipient, price, reference):
    """True only if the Fetch.ai ledger shows a successful transfer of at least price to recipient for this offer."""
    s = settings()
    try:
        r = httpx.get(f"{s['ledger']}/cosmos/tx/v1beta1/txs/{transaction_id}", timeout=15)
        body = r.json()
    except (httpx.HTTPError, ValueError):
        return False
    tx = body.get("tx_response") or {}
    if r.status_code != 200 or tx.get("code") != 0 or str(tx.get("txhash", "")).lower() != transaction_id:
        return False
    if ((body.get("tx") or {}).get("body") or {}).get("memo") != reference:
        return False
    need = price * AFET
    for ev in tx.get("events", []):
        if ev.get("type") != "transfer":
            continue
        attrs = {a.get("key"): a.get("value") for a in ev.get("attributes", [])}
        got = attrs.get("amount") or ""
        if attrs.get("recipient") == recipient and got.endswith(s["denom"]):
            paid = amount(got[:-len(s["denom"])])
            if paid is not None and paid >= need:
                return True
    return False
