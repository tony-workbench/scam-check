# Scam Check: forward a strange message, see if it is a scam and why

A text says your parcel is held and links to `amazon-deliveryhub.com`. It looks close enough. Scam Check finds Amazon's real domain, puts the two side by side with the extra letters marked, and says **SCAM**.

![A parcel text with a fake link: the link amazon-deliveryhub.com next to the real amazon.com, stamped SCAM](docs/first-screen.png)

**Warned on 118 of 120 real scams, 1 of 40 real messages called scam**, on real messages it had never seen ([how it was measured](docs/testing.md)).

[See it live, no key](https://tony-workbench.github.io/scam-check/) · [Chat with it in ASI:One](https://asi1.ai/ai/agent1q03fv3mh82905cer62lw57dyqedyzd2a4zerdpy3cdwlqngaduejwf03xsq) · [Start here: 1, 5 or 15 minutes](START_HERE.md)

Uses [Fetch.ai uAgents](https://fetch.ai) (people chat with it in ASI:One; other agents send it a typed `Check` and can pay per use), [ASI:One](https://asi1.ai) (`asi1-mini` reads what the message asks for; code decides the verdict) and [Agent Memory](https://github.com/tony-workbench/agent-memory) (you say once which bank and delivery service you use).

## Why
Scam texts and emails copy a real brand and add one small lie: a link a few letters off, a bank you don't use, a job that pays for liking videos. People are asked to judge that in a few seconds on a phone. Scam Check checks the facts behind the message and answers SCAM, LOOKS REAL or NOT SURE, with one line per reason. NOT SURE is a warning: don't act on the message yet, and check with the company yourself.

## How it decides
```mermaid
flowchart LR
  M[Forwarded message] --> C[Code checks facts<br/>real domain of each link, look-alikes,<br/>domain age, sender]
  M --> A[ASI:One reads<br/>who it claims to be, what it asks,<br/>what it offers or threatens]
  AM[(Agent Memory<br/>your bank and delivery)] --> R
  C --> R{Verdict rule<br/>in code}
  A --> R
  R --> V[SCAM / LOOKS REAL / NOT SURE<br/>with reasons]
```
- **The link's real domain.** Short links are asked where they point; the final page is never opened.
- **Look-alikes of 156 brands.** Each brand's real domains come from Wikidata, with a source link. `amaz0n`, Cyrillic letters, `paypal.com.secure-login.top` and `chase-alerts.com` are all caught; a look-alike is always flagged.
- **Brand and link disagree.** A message that says it is your bank but links to a three-week-old domain.
- **What it asks.** Log in, pay, send a code, call a number, move to WhatsApp. The model fills in a fixed form; it never gives the verdict.
- **Your services.** "I bank with ICICI and my parcels come by USPS" is kept in Agent Memory, so a message from ING is flagged.

The full rule is at the top of [`scam_check/verdict.py`](scam_check/verdict.py); [`docs/design.md`](docs/design.md) explains each step.

## Use it from your agent
```python
from scam_check import client   # set SCAM_CHECK_ADDRESS
reply = await client.check(ctx, text, sender=sender)
if reply.verdict == "SCAM": warn(reply.reasons)
```

## Try it
```bash
git clone https://github.com/tony-workbench/scam-check && cd scam-check
uv venv -p 3.13 .venv && . .venv/bin/activate && uv pip install -r requirements.txt
python -m scam_check demo && ./verify.sh
```
No key needed. `demo` replays the recorded real run; `verify.sh` runs every check below. `python -m scam_check check --no-model "..."` checks a message with code only.

To run your own: put `SCAM_CHECK_SEED` and `ASI_ONE_API_KEY` in your environment, then `python -m scam_check serve` (Agentverse mailbox) or `serve --local`. Set `AGENT_MEMORY_ADDRESS` to remember users' banks.

## Proof
| Check | Result |
|---|---|
| Real messages never seen while building (160: four kinds of scams and everyday messages, picked by someone who never saw the rule) | Scams warned (SCAM or NOT SURE), with how many were called SCAM in brackets: bank and parcel 29/30 (26), jobs 29/30 (21), account locked 30/30 (21), crypto 30/30 (28); 96 called SCAM in all. Real messages not called scam: real messages 39/40 (37); 37 called LOOKS REAL. |
| Attacks that try to get a scam past the checks ([table](docs/attacks.md)) | 15 of 19 blocked |
| Real run: a user, Scam Check and Agent Memory over Fetch.ai, ASI:One reading each message | [`data/run.json`](data/run.json) |
| Paid use (20 free checks per caller, then packs paid through the Fetch.ai Payment Protocol and checked on the Fetch.ai ledger) | `tests/test_billing.py` |

## Limits
- Some scams leave nothing to check: a spoofed From line with the brand's own address and no link, an email button whose text shows the brand's real site when pasted as text, or a friendly first message that asks for nothing yet.
- It reads text. A screenshot needs to be typed or pasted.
- The brand list covers 156 well-known brands; a look-alike of a small local shop is judged on the other facts.

MIT licence · Tony Hu
