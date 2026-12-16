"""Play one real session over Fetch.ai and save every message to data/run.json.

A user agent (playing Sam in ASI:One) chats with Scam Check: says once which bank and delivery service they use
(Scam Check passes it to Agent Memory), then forwards real messages from tests/dev/dev_v1.jsonl. For each
forwarded message it also sends Scam Check the typed Check, to keep the structured reasons for the page.

    SCAM_CHECK_ADDRESS=$S USER_SEED=$U AGENT_MEMORY_ADDRESS=$M python scripts/record_run.py
"""
import asyncio
import json
from pathlib import Path
import os
import sys
from datetime import datetime, timezone
from uuid import uuid4

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from uagents import Agent, Context, Protocol  # noqa: E402
from uagents_core.contrib.protocols.chat import (  # noqa: E402
    ChatAcknowledgement, ChatMessage, TextContent, chat_protocol_spec)

from scam_check.protocol import Check, CheckReply  # noqa: E402
from scam_check.read import MODEL  # noqa: E402

SCAM, MEMORY = os.environ["SCAM_CHECK_ADDRESS"], os.environ["AGENT_MEMORY_ADDRESS"]
OUT = os.environ.get("RUN_OUT", os.path.join(ROOT, "data", "run.json"))
DEV = {json.loads(line)["id"]: json.loads(line) for line in open(os.path.join(ROOT, "tests", "dev", "dev_v1.jsonl"))}

# (step id, what the user sends: own words, or a dev-set message id to forward as is)
SCRIPT = [
    ("tell", "I bank with ICICI, and my parcels come by USPS."),
    ("real", "dev-071"),
    ("fake_link", "dev-010"),
    ("not_yours", "dev-004"),
    ("job", "dev-016"),
    ("caution", "dev-043"),
]

port = int(os.environ.get("USER_PORT", "8126"))
user = Agent(name="sam", seed=os.environ["USER_SEED"], port=port, endpoint=[f"http://127.0.0.1:{port}/submit"])
inbox: asyncio.Queue = asyncio.Queue()
chat = Protocol(spec=chat_protocol_spec)


@chat.on_message(ChatMessage)
async def got(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
    await inbox.put((sender, msg.text()))


@chat.on_message(ChatAcknowledgement)
async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


user.include(chat)


@user.on_event("startup")
async def play(ctx: Context):
    await asyncio.sleep(3)
    run = {"model": MODEL, "user": "Sam", "agents": {SCAM: "Scam Check", MEMORY: "Agent Memory"}, "steps": []}
    for sid, what in SCRIPT:
        item = DEV.get(what)
        text = item["text"] if item else what
        ctx._session = uuid4()   # a new chat for each message, as in ASI:One
        await ctx.send(SCAM, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                         content=[TextContent(text=text)]))
        while True:
            sender, reply = await asyncio.wait_for(inbox.get(), timeout=900)
            if sender == SCAM:
                break
        step = {"id": sid, "user_says": text, "reply": reply}
        if item:
            step["source"] = {k: item[k] for k in ("id", "kind", "source", "source_ref", "license")}
            res, status = await ctx.send_and_receive(SCAM, Check(text=text),
                                                     response_type=CheckReply, timeout=900)
            if not isinstance(res, CheckReply):
                raise RuntimeError(f"no typed reply: {status}")
            step["check"] = {"verdict": res.verdict, "reasons": res.reasons, "explanation": res.explanation,
                             "read": res.read}
            step["memory"] = res.memory   # what Scam Check read from Agent Memory before deciding
        run["steps"].append(step)
        ctx.logger.info(f"{sid}: {reply}")
    await asyncio.to_thread(Path(OUT).write_text, json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")
    ctx.logger.info(f"saved {OUT}")
    os._exit(0)


if __name__ == "__main__":
    user.run()
