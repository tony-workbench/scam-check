"""Which banks and delivery services the user really uses, kept in Agent Memory (the user says it once).

Scam Check sends the user's own words to Agent Memory (Learn); Agent Memory's model proposes the values and
its code saves them. Before a check, Scam Check reads them back (Recall). A message that claims a bank or
delivery service the user does not use is then flagged when it asks or threatens.
"""
from __future__ import annotations

import os
import re

from .protocol import Learn, MemoryReply, Recall

MEMORY = os.environ.get("AGENT_MEMORY_ADDRESS", "")
FIELDS = {"banks": "text", "delivery": "text"}


async def _ask(ctx, msg, request_timeout_s: int = 45):
    reply, status = await ctx.send_and_receive(MEMORY, msg, response_type=MemoryReply, timeout=request_timeout_s)
    if not isinstance(reply, MemoryReply):
        raise RuntimeError(f"Agent Memory did not answer: {status}")
    return reply


async def tell(ctx, user: str, text: str) -> list[dict]:
    """Pass what the user said about their services to Agent Memory. Returns what it saved."""
    r = await _ask(ctx, Learn(user=user, text=text, fields=FIELDS), request_timeout_s=300)   # Agent Memory asks its model
    return (r.data or {}).get("saved", []) if r.ok else []


async def services(ctx, user: str) -> dict:
    """{"banks": [...], "delivery": [...]} as the user said them; empty lists if they never said."""
    if not MEMORY:
        return {}
    r = await _ask(ctx, Recall(user=user, keys=list(FIELDS)))
    out = {k: [] for k in FIELDS}
    for item in (r.data or {}).get("items", []) if r.ok else []:
        text = (item.get("value") or {}).get("text") or ""
        out[item["key"]] += [p.strip() for p in re.split(r",|/|&|\band\b", text) if p.strip()]
    return out
