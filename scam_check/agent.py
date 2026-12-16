"""The Fetch.ai agent: people forward a strange message in ASI:One chat; other agents send a typed Check.

    python -m scam_check serve            # Agentverse mailbox
    python -m scam_check serve --local    # local endpoint on SCAM_CHECK_PORT

Needs SCAM_CHECK_SEED and ASI_ONE_API_KEY; AGENT_MEMORY_ADDRESS to remember the user's bank and delivery services.
"""
from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement, ChatMessage, EndSessionContent, TextContent, chat_protocol_spec)
from uagents_core.contrib.protocols.payment import (
    CancelPayment, CommitPayment, CompletePayment, Funds, RejectPayment, RequestPayment, payment_protocol_spec)

from . import links, memory, read
from .billing import Ledger
from .check import CAUTION, check
from .protocol import Check, CheckReply

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "docs", "LISTING.md")


def reply_text(result: dict) -> str:
    """What the person reads: the verdict code decided, the reasons, and the model's short explanation."""
    unsure = result["verdict"] == "NOT SURE"
    lines = [result["verdict"]]
    if unsure:
        lines.append(CAUTION)
    rs = result["reasons"]
    # "can't confirm who sent it" only repeats a more specific reason when there is one
    rs = [r for r in rs if r["code"] != "unsure"] or rs
    lines += [f"- {r['line']}" for r in rs]
    exp = result.get("explanation") or {}
    if exp.get("do") and not unsure:      # for NOT SURE, what to do is the caution above
        lines.append(exp["do"])
    return "\n".join(lines)


def services_text(saved: list[dict]) -> str:
    if not saved:
        return "Tell me like this: \"I bank with Chase and my parcels come by UPS.\""
    said = "; ".join(f"{s['key']}: {(s.get('value') or {}).get('text', '')}" for s in saved)
    return f"Remembered ({said}). Messages claiming other banks or delivery services will be flagged."


def build(local: bool = False, port: int | None = None, seed: str | None = None, ledger: Ledger | None = None) -> Agent:
    seed = seed or os.environ.get("SCAM_CHECK_SEED")
    if not seed:
        raise RuntimeError("Set SCAM_CHECK_SEED (kept in ~/.hermes/.env)")
    port = port or int(os.environ.get("SCAM_CHECK_PORT", "8121"))
    kw = {"endpoint": [f"http://127.0.0.1:{port}/submit"]} if local else {"mailbox": True}
    agent = Agent(name="scam-check", seed=seed, port=port, publish_agent_details=True,
                  readme_path=README if os.path.exists(README) else None, **kw)
    ledger = ledger or Ledger(os.environ.get("SCAM_CHECK_DB", "scam_check.db"))
    agent._billing = ledger

    async def ask_to_pay(ctx, sender):
        ref, funds, what = ledger.offer(sender)
        await ctx.send(sender, RequestPayment(accepted_funds=[Funds(**funds)], recipient=str(agent.wallet.address()),
                                              deadline_seconds=600, reference=ref,
                                              description=f"{what}. Put {ref} in the transfer memo."))

    async def run_check(ctx, user, text, sender=None, subject=None, can_learn=False):
        """`user` is always the signed sender, so an agent reads and changes only what it told us itself."""
        m = await asyncio.to_thread(read.read, text, sender, subject)
        # only a plain chat sentence with no link can change what we remember (a forwarded scam cannot)
        if can_learn and m.get("about_me") and user and not links.find(text):
            return {"about_me": True, "saved": await memory.tell(ctx, user, text)}
        try:
            mine = await memory.services(ctx, user) if user else {}
        except RuntimeError:
            mine = {}   # memory unreachable: check without it rather than fail
        result = await asyncio.to_thread(check, text, sender, subject, mine, m, True)
        return {**result, "memory": mine}

    api = Protocol(name="scam-check", version="1.0.0")

    @api.on_message(Check, replies=CheckReply)
    async def on_check(ctx: Context, sender: str, m: Check):
        if ledger.left(sender) <= 0:
            await ctx.send(sender, CheckReply(ok=False, error="payment_required: free checks used up"))
            await ask_to_pay(ctx, sender)
            return
        try:
            r = await run_check(ctx, sender, m.text, m.sender, m.subject)
            ledger.used(sender)
            reply = CheckReply(ok=True, verdict=r.get("verdict", ""), reasons=r.get("reasons", []),
                               explanation=r.get("explanation", {}), memory=r.get("memory", {}), read=r.get("model", {}))
        except Exception as e:   # never leave a caller waiting, never answer "looks real" on a failure
            ctx.logger.exception("check failed")
            reply = CheckReply(ok=False, error=f"unavailable: {type(e).__name__}")
        await ctx.send(sender, reply)

    agent.include(api, publish_manifest=True)
    chat = Protocol(spec=chat_protocol_spec)

    async def say(ctx, to, text):
        await ctx.send(to, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                       content=[TextContent(text=text), EndSessionContent()]))

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
        text = msg.text().strip()
        if not text:
            return
        if ledger.left(sender) <= 0:
            await say(ctx, sender, "Your free checks are used up. I sent a payment request for the next pack.")
            await ask_to_pay(ctx, sender)
            return
        try:
            r = await run_check(ctx, sender, text, can_learn=True)
            ledger.used(sender, "chat")
            await say(ctx, sender, services_text(r["saved"]) if r.get("about_me") else reply_text(r))
        except Exception as e:
            ctx.logger.exception("chat failed")
            await say(ctx, sender, f"I could not check that just now ({type(e).__name__}). Please try again; "
                                   "until then, treat it as NOT SURE.")

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    agent.include(chat, publish_manifest=True)
    pay = Protocol(spec=payment_protocol_spec, role="seller")

    @pay.on_message(CommitPayment)
    async def on_commit(ctx: Context, sender: str, m: CommitPayment):
        ok, why = await asyncio.to_thread(ledger.accept, sender, m.reference or "", m.transaction_id,
                                          m.funds.dict(), str(agent.wallet.address()))
        ctx.logger.info(f"payment from {sender[:16]}: {why}")
        await ctx.send(sender, CompletePayment(transaction_id=m.transaction_id) if ok else
                       CancelPayment(transaction_id=m.transaction_id, reason=why))

    @pay.on_message(RejectPayment)
    async def on_reject(ctx: Context, sender: str, m: RejectPayment):
        ctx.logger.info(f"payment declined by {sender[:16]}: {m.reason}")

    agent.include(pay, publish_manifest=True)
    return agent
