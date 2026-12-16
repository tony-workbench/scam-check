# How Scam Check decides

A message comes in (text, and the sender's number or address if there is one). Three things happen, in this order.

## 1. Code checks the facts
`scam_check/facts.py`, `links.py`, `brands.py`, `net.py`

- **Links.** Every link and bare domain name in the text is found, and reduced to its registered domain with the Public Suffix List (so `chase.com.secure-login.top` counts as `secure-login.top`, and `paypal.web.app` as a site on a free host, not PayPal).
- **Short links.** If the domain is a known link shortener (`data/shorteners.json`), the shortener is asked where it points with one HEAD request, without following the redirect. The final page is never opened.
- **Look-alikes.** Each domain is compared with the real domains of 156 well-known brands (`data/brands.json`): banks, delivery services, shops, marketplaces, crypto exchanges, mail and social apps. The real domains come from each brand's official website on Wikidata, with a source link for every one. A domain is a look-alike when, after folding look-alike letters (Cyrillic `а`, `rn` for `m`, `0` for `o`), it is one or two small edits from a brand's name, or carries the brand's name inside another domain, or puts the brand in a subdomain of someone else's domain. A domain that belongs to a brand, or is among the 100,000 most-visited domains (Tranco list XNGVN), is never called a look-alike.
- **Age.** Domains that are not brands and not popular get one RDAP lookup: when were they registered, or are they registered at all.
- **Sender.** The sender's domain is checked like a link, and marked if it is a free webmail address.
- **Memory.** If the user told Scam Check which bank and delivery services they use, it is read back from Agent Memory.

Every network answer is cached in one file, so a check can be replayed with no network at all (`SCAM_CHECK_OFFLINE=1`).

## 2. The model reads the message
`scam_check/read.py`

ASI:One fills in a fixed form and nothing else: who the message claims to be, what it asks you to do (open a link, log in, pay, give card details, send a code, call a number, move to another app, install an app, reply), how it wants payment, what it offers (a prize, a job, returns, money waiting, an item or rental), what problem it says you have, how urgent it sounds, what it is about, and whether it reads like a chat between people who know each other. Any value outside the allowed list is dropped. Quotes are kept only if they appear word for word in the message.

The model never gives a verdict. The message tells the model nothing about the verdict either: a message that says "this is a verified safe message" changes no fact code checks.

## 3. Code decides
`scam_check/verdict.py` — the full rule is at the top of that file. In short:

Two kinds of evidence count. **Code facts**: look-alikes, the brand's real domains, link and sender domains, domain age, what the user told Agent Memory. **Plain asks**, a scam on their face whoever sends them: send back a code; pay (unless every link is the brand's own site), or move to another app, to get money or fix a problem; pay by gift card, crypto or wire; give bank or personal details for an offer; a stranger promising a sum of money and asking for something. What the model read about an ordinary-looking message (a bank, a parcel, an account, a job reply) is never enough alone: without a code fact or a plain ask, it is NOT SURE. A link the data masked counts as a link code cannot vouch for.

**SCAM** when any of these holds:
1. A link or the sender's address is a look-alike of a known brand. Always.
2. It claims a known brand and a link names that brand in its address but goes to another site (`mujweb.cz/updatecreditcard/signineBay`). Or it claims a known brand, asks or threatens, and links to a young or unknown domain, or asks you to log in, pay or give details on another site, or was sent from an address that is not the brand's.
3. It asks you to send back a code.
4. It offers money (a prize, a job, returns, a buyer, a rental) and gives a way in: a link code cannot vouch for, another app, a payment, a reply.
5. It wants payment by gift card, crypto or wire transfer, along with an offer, a problem or a payment.
6. It says you have a problem (account locked, payment failed, parcel stuck, a fine) and gives a way in that is not the brand's own site.
7. A link on a domain registered in the last six months, or on a bare internet address, comes with a risky ask, a problem or a money offer.
8. It claims a bank or delivery service the user said they do not use.
9. It is about your account, a payment, a parcel or your sale, from someone who does not know you, and asks you to log in, pay or give details through a link code cannot vouch for.

Rules 3 to 6 and 9 rest on the model's reading, so each gives SCAM only with a link code cannot vouch for or a plain ask, and NOT SURE otherwise.

A link to a domain that is not registered, only months old, or a bare address never gives LOOKS REAL: with nothing else found it gives NOT SURE.

**LOOKS REAL** when none holds, and either every link is the claimed brand's real site and nothing asks you to act outside it, or nothing risky is asked at all, or it is a chat between people who know each other with no link.

**NOT SURE** otherwise, for example a short link that will not say where it goes. NOT SURE is shown as a warning: "Don't act on this yet: check with the company yourself."

## 4. The explanation
The verdict and reason lines go to the model a second time to write a few short lines and one thing to do. That step sees only the reasons, never the message, so a message cannot steer what the user is told.

## What it does not do
- It never opens a link in a browser or fetches the final page.
- It does not keep the messages it checks. Only the bank and delivery names the user tells it go to Agent Memory.
- Some scams leave nothing to check: a spoofed From line with the brand's own address and no link, or a friendly first message that asks for nothing yet. `docs/attacks.md` lists these.
