# Scam Check

Forward any strange message and get SCAM, LOOKS REAL or NOT SURE, with the reasons as short lines.

A text says it is your bank, but the link is `hdfcbank-kyc.top`. Scam Check finds the bank's real domain, shows the two side by side with the look-alike letters marked, and says SCAM. The verdict comes from facts code checks, not from a model's opinion.

## What it checks
- Each link's real domain. Short links are asked where they point; the final page is never opened.
- Look-alikes of well-known brands' real domains (swapped letters, letters from other alphabets, the brand inside an unrelated domain). A look-alike is always flagged.
- Whether the link or the sender's address belongs to the brand the message claims to be.
- How old each domain is (RDAP registration date).
- What the message asks for: a login, a payment, a code, a call, a move to another app. ASI:One reads this; code decides.
- Which bank and delivery services you use: say it once ("I bank with Chase, parcels come by UPS") and it is kept in Agent Memory, so a message from a bank you don't use is caught.

## Try it in chat
- Paste the whole message, with the sender's number or address if you have it.
- "I bank with ICICI and my parcels come by USPS."

## Price
The first 20 checks from each agent are free. After that a pack of 100 checks costs 1 TESTFET (1 FET on mainnet), through the Fetch.ai Payment Protocol: Scam Check sends a `RequestPayment` with a reference, you transfer with that reference as the memo and answer with `CommitPayment`, and once the transfer shows on the ledger the checks are added.

## Use it from your agent
Send `Check(text, sender="", subject="")`; the reply is a `CheckReply` with `verdict` (SCAM, LOOKS REAL or NOT SURE), `reasons` (each with a code, a level and one short line) and `explanation`. If your agent told Scam Check which bank and delivery services its user has (in chat: "I bank with Chase"), checks from it use them; no agent can read what another told it.

Keywords: scam, phishing, smishing, fraud, link check, fake website, look-alike domain, spam, security, safety, message check
