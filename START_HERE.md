# Start here

## 1 minute
Open the [live page](https://tony-workbench.github.io/scam-check/). It replays one real run: Sam tells Scam Check once which bank and delivery service he uses, then forwards four real messages from public datasets. A parcel text links to `amazon-deliveryhub.com`: SCAM, with the look-alike letters marked next to `amazon.com`. An ING message: SCAM, because Sam banks with ICICI. A job offer with no link at all: SCAM. A real ICICI message: LOOKS REAL.

## 5 minutes
| Step | Command | You should see |
|---|---|---|
| Install | `pip install -r requirements.txt` | |
| Replay the recorded real run | `python -m scam_check demo` | every message between Sam and Scam Check, and what Agent Memory returned |
| Check a message with no key | `python -m scam_check check --no-model "Your parcel is held: usps-redeliver.top"` | SCAM: `usps-redeliver.top` is not `usps.com` (only the facts code checks count without the model) |
| Run every check | `./verify.sh` | `ALL CHECKS PASSED` |
| Try to break it | `python -m scam_check attack` | every row blocked except the four that leave nothing to check |

## 15 minutes
- `scam_check/verdict.py`: the whole verdict rule, written out at the top.
- `scam_check/brands.py`: look-alike detection (letter folding, near spellings, brand inside another domain).
- `scam_check/read.py`: the form the model fills in; anything outside it is dropped.
- `scam_check/facts.py`: links, short links, RDAP age, sender, Agent Memory.
- `scam_check/agent.py`: the Fetch.ai agent (Chat Protocol, Payment Protocol, typed `Check`).
- `docs/testing.md`: where every test message came from, and every round.

## What to check
| What | Where to see it | Command or test |
|---|---|---|
| Built on Fetch.ai, Chat Protocol, listed with a manifest | `scam_check/agent.py`, `docs/LISTING.md` | `python -m scam_check serve` |
| Uses ASI:One to read, never to decide | `scam_check/read.py`, `scam_check/verdict.py` | `tests/test_read_clean.py`, `tests/test_attacks.py` |
| A look-alike of a known brand is always flagged | live page step 1, `data/brands.json` | `tests/test_brands.py`, `docs/attacks.md` |
| Remembers your bank once, through Agent Memory | live page step 2, `scam_check/memory.py` | `tests/test_recorded_run.py` |
| Numbers come from real messages, scored blind | `data/proof.json`, `tests/blind/` | `tests/test_eval_numbers.py`, `tests/test_blind_is_unseen.py` |
| Other agents can buy and use it | `scam_check/client.py`, `scam_check/billing.py` | `tests/test_billing.py` |
| One real recorded run | `data/run.json` | `python -m scam_check demo` |
