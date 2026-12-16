"""Typed messages other agents send to Scam Check, and the messages Scam Check sends to Agent Memory."""
from typing import Optional

from uagents import Model


class Check(Model):
    """Check one message someone received. Scam Check uses the bank and delivery services the signed sender told it."""
    text: str
    sender: Optional[str] = None      # an email From line or an SMS sender, if known
    subject: Optional[str] = None


class CheckReply(Model):
    ok: bool
    verdict: str = ""                 # "SCAM", "LOOKS REAL" or "NOT SURE"
    reasons: list[dict] = []          # code, level, line, and the data behind each reason
    explanation: dict = {}            # {"lines": [...], "do": "..."} written by the model from the reasons
    memory: dict = {}                 # the bank and delivery services the sender told Scam Check (Agent Memory)
    read: dict = {}                   # what the model copied out of the message (claimed sender, asks, ...)
    error: Optional[str] = None


# Agent Memory's messages (https://github.com/tony-workbench/agent-memory, agent_memory/protocol.py)
class Learn(Model):
    """One user message; ASI:One proposes candidates, code decides what is saved."""
    user: str
    text: str
    fields: dict[str, str]          # allowed fields: name -> "money", "text" or "sensitive" (always asks for a yes)
    task_id: Optional[str] = None


class Recall(Model):
    user: str
    keys: list[str]
    subject: str = "self"
    task_id: Optional[str] = None


class MemoryReply(Model):
    ok: bool
    kind: str
    data: dict = {}
    error: Optional[str] = None
