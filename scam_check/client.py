"""Check messages with Scam Check from your own agent (needs uagents and scam_check/protocol.py, or `pip install -r requirements.txt` in a clone).

    from scam_check.client import check
    reply = await check(ctx, "USPS: your parcel is held, pay $1.99 at usps-redeliver.top")
    reply.verdict, [r["line"] for r in reply.reasons]
"""
import os

from uagents import Context

from scam_check.protocol import Check, CheckReply   # or paste the two models

SCAM_CHECK = os.environ.get("SCAM_CHECK_ADDRESS", "")


async def check(ctx: Context, text: str, sender: str | None = None, subject: str | None = None,
                request_timeout_s: int | None = None, **legacy: int) -> CheckReply:
    """Set the uAgents message timeout in seconds. Older callers may use timeout=."""
    if "timeout" in legacy:
        if request_timeout_s is not None:
            raise TypeError("Specify only one of request_timeout_s and timeout")
        request_timeout_s = legacy.pop("timeout")
    if legacy:
        raise TypeError(f"Unexpected keyword argument: {next(iter(legacy))!r}")
    if request_timeout_s is None:
        request_timeout_s = 120
    reply, status = await ctx.send_and_receive(SCAM_CHECK, Check(text=text, sender=sender, subject=subject),
                                               response_type=CheckReply, timeout=request_timeout_s)
    if not isinstance(reply, CheckReply):
        raise RuntimeError(f"Scam Check did not answer: {status}")   # never treat silence as "looks real"
    return reply
