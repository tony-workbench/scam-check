"""One call: a message in, SCAM / LOOKS REAL / NOT SURE out, with the reasons as data for pictures."""
from __future__ import annotations

from . import facts as factlib
from . import net, read, verdict


# NOT SURE is a warning, not a shrug: what the person is told to do with it
CAUTION = "Don't act on this yet: check with the company yourself, using a number or site you already know."


def check(text: str, sender: str | None = None, subject: str | None = None, services: dict | None = None,
          model: dict | None = None, explain: bool = False) -> dict:
    """`model` lets a caller pass fields read earlier (a recorded run); otherwise the model reads the message now."""
    m = model if model is not None else read.read(text, sender, subject)
    f = factlib.gather(" ".join(x for x in (subject, text) if x), sender, m, services)
    v = verdict.decide(f, m)
    net.save()
    out = {"verdict": v["verdict"], "reasons": v["reasons"], "facts": f, "model": m}
    if explain:
        out["explanation"] = read.explain(v["verdict"], v["reasons"])
    return out
