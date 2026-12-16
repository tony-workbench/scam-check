"""Build data/brands.json: well-known brands that scam messages pretend to be, with their real web domains.

Every domain comes from the brand's "official website" (P856) on Wikidata, read live by this script,
so each one has a source anyone can open: https://www.wikidata.org/wiki/<qid>.
A few brands use more domains than Wikidata lists (for example a bank's online-banking site);
those are in EXTRA below, each with the page that shows it.

    ~/.local/run_ipv4.sh python scripts/build_brands.py          # needs the internet; prints what it found
"""
import json
import os
import sys
import time
from urllib.parse import urlparse

import httpx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from scam_check.links import registrable  # noqa: E402

API = "https://www.wikidata.org/w/api.php"
UA = {"User-Agent": "scam-check-brand-list/1.0 (data build script)"}

# (id, Wikidata item or None to look it up by the longest name, kind, names people see in messages)
BRANDS = [
    # delivery and post
    ("usps", None, "delivery", ["USPS", "US Postal Service", "United States Postal Service"]),
    ("ups", None, "delivery", ["UPS", "United Parcel Service"]),
    ("fedex", None, "delivery", ["FedEx", "Federal Express"]),
    ("dhl", None, "delivery", ["DHL"]),
    ("royalmail", None, "delivery", ["Royal Mail"]),
    ("evri", None, "delivery", ["Evri", "Hermes UK"]),
    ("canadapost", None, "delivery", ["Canada Post", "Postes Canada"]),
    ("auspost", None, "delivery", ["Australia Post", "AusPost"]),
    ("nzpost", None, "delivery", ["NZ Post", "New Zealand Post"]),
    ("anpost", None, "delivery", ["An Post"]),
    ("postnl", None, "delivery", ["PostNL"]),
    ("laposte", None, "delivery", ["La Poste", "Colissimo"]),
    ("deutschepost", None, "delivery", ["Deutsche Post"]),
    ("correos", None, "delivery", ["Correos"]),
    ("ctt", None, "delivery", ["CTT", "CTT Correios"]),
    ("indiapost", None, "delivery", ["India Post"]),
    ("singpost", None, "delivery", ["SingPost", "Singapore Post"]),
    ("japanpost", None, "delivery", ["Japan Post"]),
    ("dpd", None, "delivery", ["DPD"]),
    ("gls", None, "delivery", ["GLS"]),
    ("posteitaliane", None, "delivery", ["Poste Italiane"]),
    ("swisspost", None, "delivery", ["Swiss Post", "Die Post"]),
    # payments and shopping
    ("paypal", None, "bank", ["PayPal"]),
    ("venmo", None, "bank", ["Venmo"]),
    ("cashapp", None, "bank", ["Cash App", "Square Cash"]),
    ("zelle", None, "bank", ["Zelle"]),
    ("amazon", None, "shop", ["Amazon", "Prime"]),
    ("ebay", None, "marketplace", ["eBay"]),
    ("vinted", None, "marketplace", ["Vinted"]),
    ("olx", None, "marketplace", ["OLX"]),
    ("leboncoin", None, "marketplace", ["leboncoin", "Le Bon Coin"]),
    ("craigslist", None, "marketplace", ["Craigslist"]),
    ("etsy", None, "marketplace", ["Etsy"]),
    ("carousell", None, "marketplace", ["Carousell"]),
    ("wallapop", None, "marketplace", ["Wallapop"]),
    ("gumtree", None, "marketplace", ["Gumtree"]),
    ("depop", None, "marketplace", ["Depop"]),
    ("mercari", None, "marketplace", ["Mercari"]),
    ("offerup", None, "marketplace", ["OfferUp"]),
    ("poshmark", None, "marketplace", ["Poshmark"]),
    ("kijiji", None, "marketplace", ["Kijiji"]),
    ("dba", None, "marketplace", ["DBA", "Den Blå Avis"]),
    ("blocket", None, "marketplace", ["Blocket"]),
    ("marktplaats", None, "marketplace", ["Marktplaats"]),
    ("allegro", None, "marketplace", ["Allegro"]),
    ("avito", None, "marketplace", ["Avito"]),
    ("milanuncios", None, "marketplace", ["Milanuncios"]),
    ("subito", None, "marketplace", ["Subito"]),
    ("kleinanzeigen", None, "marketplace", ["Kleinanzeigen", "eBay Kleinanzeigen"]),
    ("airbnb", None, "marketplace", ["Airbnb"]),
    ("bookingcom", None, "marketplace", ["Booking.com"]),
    ("zillow", None, "marketplace", ["Zillow"]),
    ("walmart", None, "shop", ["Walmart"]),
    ("costco", None, "shop", ["Costco"]),
    ("visa", None, "bank", ["Visa"]),
    ("mastercard", None, "bank", ["Mastercard"]),
    ("amex", None, "bank", ["American Express", "Amex"]),
    # banks
    ("chase", None, "bank", ["Chase", "JPMorgan Chase", "J.P. Morgan Chase"]),
    ("wellsfargo", None, "bank", ["Wells Fargo"]),
    ("bankofamerica", None, "bank", ["Bank of America", "BofA"]),
    ("citi", None, "bank", ["Citi", "Citibank", "Citigroup"]),
    ("capitalone", None, "bank", ["Capital One"]),
    ("usbank", None, "bank", ["U.S. Bank", "US Bank"]),
    ("pnc", None, "bank", ["PNC"]),
    ("navyfederal", None, "bank", ["Navy Federal", "Navy Federal Credit Union"]),
    ("td", None, "bank", ["TD", "TD Bank", "Toronto-Dominion"]),
    ("rbc", None, "bank", ["RBC", "Royal Bank of Canada"]),
    ("scotiabank", None, "bank", ["Scotiabank"]),
    ("bmo", None, "bank", ["BMO", "Bank of Montreal"]),
    ("hsbc", None, "bank", ["HSBC"]),
    ("barclays", None, "bank", ["Barclays"]),
    ("lloyds", None, "bank", ["Lloyds", "Lloyds Bank"]),
    ("natwest", None, "bank", ["NatWest"]),
    ("santander", None, "bank", ["Santander", "Banco Santander"]),
    ("halifax", None, "bank", ["Halifax"]),
    ("monzo", None, "bank", ["Monzo"]),
    ("revolut", None, "bank", ["Revolut"]),
    ("commbank", None, "bank", ["CommBank", "Commonwealth Bank"]),
    ("anz", None, "bank", ["ANZ"]),
    ("nab", None, "bank", ["NAB", "National Australia Bank"]),
    ("westpac", None, "bank", ["Westpac"]),
    ("ptsb", None, "bank", ["PTSB", "Permanent TSB"]),
    ("aib", None, "bank", ["AIB", "Allied Irish Banks"]),
    ("bankofireland", None, "bank", ["Bank of Ireland"]),
    ("ing", None, "bank", ["ING"]),
    ("rabobank", None, "bank", ["Rabobank"]),
    ("abnamro", None, "bank", ["ABN AMRO"]),
    ("bnpparibas", None, "bank", ["BNP Paribas"]),
    ("creditagricole", None, "bank", ["Crédit Agricole", "Credit Agricole"]),
    ("societegenerale", None, "bank", ["Société Générale", "Societe Generale"]),
    ("deutschebank", None, "bank", ["Deutsche Bank"]),
    ("bbva", None, "bank", ["BBVA"]),
    ("caixabank", None, "bank", ["CaixaBank"]),
    ("unicredit", None, "bank", ["UniCredit"]),
    ("intesasanpaolo", None, "bank", ["Intesa Sanpaolo"]),
    ("sbi", None, "bank", ["SBI", "State Bank of India"]),
    ("icici", None, "bank", ["ICICI", "ICICI Bank"]),
    ("hdfc", None, "bank", ["HDFC", "HDFC Bank"]),
    ("axisbank", None, "bank", ["Axis Bank"]),
    ("dbs", None, "bank", ["DBS", "DBS Bank"]),
    ("ocbc", None, "bank", ["OCBC"]),
    ("maybank", None, "bank", ["Maybank"]),
    ("bdo", None, "bank", ["BDO", "BDO Unibank"]),
    ("itau", None, "bank", ["Itaú", "Itau"]),
    ("bradesco", None, "bank", ["Bradesco"]),
    ("nubank", None, "bank", ["Nubank"]),
    ("standardbank", None, "bank", ["Standard Bank"]),
    ("fnb", None, "bank", ["FNB", "First National Bank"]),
    ("absa", None, "bank", ["Absa"]),
    # accounts, tech, phone companies
    ("apple", None, "account", ["Apple", "Apple ID", "iCloud", "Apple Pay"]),
    ("microsoft", None, "account", ["Microsoft", "Outlook", "Office 365", "Microsoft 365", "Hotmail"]),
    ("google", None, "account", ["Google", "Gmail"]),
    ("netflix", None, "account", ["Netflix"]),
    ("spotify", None, "account", ["Spotify"]),
    ("disneyplus", None, "account", ["Disney+", "Disney Plus"]),
    ("facebook", None, "account", ["Facebook", "Meta", "Facebook Marketplace"]),
    ("instagram", None, "account", ["Instagram"]),
    ("whatsapp", None, "account", ["WhatsApp"]),
    ("telegram", None, "account", ["Telegram"]),
    ("linkedin", None, "account", ["LinkedIn"]),
    ("tiktok", None, "account", ["TikTok"]),
    ("x", None, "account", ["Twitter", "X"]),
    ("adobe", None, "account", ["Adobe"]),
    ("docusign", None, "account", ["DocuSign"]),
    ("dropbox", None, "account", ["Dropbox"]),
    ("norton", None, "account", ["Norton", "NortonLifeLock"]),
    ("mcafee", None, "account", ["McAfee"]),
    ("geeksquad", None, "account", ["Geek Squad"]),
    ("att", None, "telecom", ["AT&T"]),
    ("verizon", None, "telecom", ["Verizon"]),
    ("tmobile", None, "telecom", ["T-Mobile"]),
    ("vodafone", None, "telecom", ["Vodafone"]),
    ("ee", None, "telecom", ["EE"]),
    ("o2", None, "telecom", ["O2"]),
    ("optus", None, "telecom", ["Optus"]),
    ("telstra", None, "telecom", ["Telstra"]),
    ("orange", None, "telecom", ["Orange"]),
    # government
    ("irs", None, "government", ["IRS", "Internal Revenue Service"]),
    ("hmrc", None, "government", ["HMRC", "HM Revenue and Customs"]),
    ("mygov", None, "government", ["myGov", "MyGov"]),
    ("ezpass", None, "government", ["E-ZPass", "EZPass"]),
    ("dvla", None, "government", ["DVLA"]),
    ("ato", None, "government", ["ATO", "Australian Taxation Office"]),
    ("cra", None, "government", ["CRA", "Canada Revenue Agency"]),
    ("ssa", None, "government", ["Social Security Administration", "SSA"]),
    # crypto and investing
    ("binance", None, "crypto", ["Binance"]),
    ("coinbase", None, "crypto", ["Coinbase"]),
    ("kraken", None, "crypto", ["Kraken"]),
    ("cryptocom", None, "crypto", ["Crypto.com"]),
    ("metamask", None, "crypto", ["MetaMask"]),
    ("trustwallet", None, "crypto", ["Trust Wallet"]),
    ("ledger", None, "crypto", ["Ledger"]),
    ("opensea", None, "crypto", ["OpenSea"]),
    ("luno", None, "crypto", ["Luno"]),
    ("robinhood", None, "crypto", ["Robinhood"]),
    ("blockchaincom", None, "crypto", ["Blockchain.com"]),
]

# English Wikipedia article for brands whose longest name is not the article title.
WIKI = {
    "evri": "Evri", "laposte": "La Poste (France)", "ctt": "CTT Correios de Portugal", "dpd": "DPDgroup",
    "gls": "General Logistics Systems", "amazon": "Amazon (company)", "leboncoin": "Leboncoin", "visa": "Visa Inc.",
    "pnc": "PNC Financial Services", "halifax": "Halifax (bank)", "anz": "Australia and New Zealand Banking Group", "ptsb": "Permanent TSB",
    "ocbc": "OCBC Bank", "fnb": "First National Bank (South Africa)", "absa": "Absa Group", "apple": "Apple Inc.",
    "microsoft": "Microsoft", "facebook": "Facebook", "telegram": "Telegram (software)", "adobe": "Adobe Inc.",
    "tmobile": "T-Mobile US", "ee": "EE Limited", "o2": "Virgin Media O2", "orange": "Orange S.A.",
    "kraken": "Kraken (cryptocurrency exchange)", "ledger": "Ledger SAS", "luno": "Luno (company)",
    "robinhood": "Robinhood Markets", "carousell": "Carousell (company)", "wallapop": "Wallapop", "gumtree": "Gumtree",
    "depop": "Depop", "mercari": "Mercari", "offerup": "OfferUp", "poshmark": "Poshmark", "kijiji": "Kijiji",
    "marktplaats": "Marktplaats", 
    "avito": "Avito.ru", "milanuncios": "Milanuncios", 
    "airbnb": "Airbnb", "bookingcom": "Booking.com", "zillow": "Zillow", "citi": "Citigroup", "dvla": "Driver and Vehicle Licensing Agency",
}

# Wikidata items chosen by hand where the search finds a different thing with the same name.
PIN = {}

# brands whose article title leads to a different thing; their domains come only from EXTRA
NO_ITEM = {"dba", "subito", "blocket", "allegro", "kleinanzeigen"}

# Domains Wikidata lists for several unrelated banks at once (a whole namespace), not one brand.
SHARED = {"bank.in"}

# Domains a brand really uses that its Wikidata entry does not list, with where that is shown.
EXTRA = {
    "chase": [("jpmorganchase.com", "https://www.jpmorganchase.com/")],
    "amazon": [("amazon.co.uk", "https://www.amazon.co.uk/"), ("amazon.de", "https://www.amazon.de/"),
               ("amazon.in", "https://www.amazon.in/"), ("amazonaws.com", "https://aws.amazon.com/"),
               ("amazon.ca", "https://www.amazon.ca/"), ("amazon.fr", "https://www.amazon.fr/")],
    "apple": [("icloud.com", "https://www.icloud.com/"), ("apple.co", "https://support.apple.com/")],
    "microsoft": [("live.com", "https://outlook.live.com/"), ("office.com", "https://www.office.com/"),
                  ("outlook.com", "https://outlook.live.com/"), ("microsoftonline.com", "https://login.microsoftonline.com/")],
    "google": [("gmail.com", "https://mail.google.com/"), ("youtube.com", "https://www.youtube.com/")],
    "paypal": [("paypal.me", "https://www.paypal.com/paypalme/")],
    "facebook": [("fb.com", "https://www.facebook.com/"), ("meta.com", "https://www.meta.com/")],
    "x": [("twitter.com", "https://twitter.com/")],
    "commbank": [("commbank.com.au", "https://www.commbank.com.au/")],
    "ups": [("ups.com", "https://www.ups.com/")],
    "mygov": [("my.gov.au", "https://my.gov.au/")],
    "citi": [("citi.com", "https://www.citi.com/"), ("citibank.com", "https://online.citi.com/")],
    "sbi": [("onlinesbi.sbi", "https://www.onlinesbi.sbi/"), ("sbi.co.in", "https://sbi.co.in/")],
    "norton": [("norton.com", "https://us.norton.com/")],
    "dvla": [("www.gov.uk", "https://www.gov.uk/government/organisations/driver-and-vehicle-licensing-agency")],
    "ezpass": [("e-zpassny.com", "https://www.e-zpassny.com/")],
    "evri": [("evri.com", "https://www.evri.com/")],
    "dba": [("dba.dk", "https://www.dba.dk/")],
    "subito": [("subito.it", "https://www.subito.it/")],
    "blocket": [("blocket.se", "https://www.blocket.se/")],
    "allegro": [("allegro.pl", "https://allegro.pl/")],
    "kleinanzeigen": [("kleinanzeigen.de", "https://www.kleinanzeigen.de/")],
    "luno": [("luno.com", "https://www.luno.com/")],
    "ledger": [("ledger.com", "https://www.ledger.com/")],
    "anz": [("anz.com", "https://www.anz.com/"), ("anz.com.au", "https://www.anz.com.au/")],
    "dpd": [("dpd.com", "https://www.dpd.com/"), ("dpd.co.uk", "https://www.dpd.co.uk/")],
    "ptsb": [("ptsb.ie", "https://www.ptsb.ie/")],
    "o2": [("o2.co.uk", "https://www.o2.co.uk/")],
    "ee": [("ee.co.uk", "https://ee.co.uk/")],
    "tmobile": [("t-mobile.com", "https://www.t-mobile.com/")],
}


def chunks(xs, n=40):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def get(params):
    for wait in (2, 6, 18, 54):
        try:
            r = httpx.get(params.pop("_url", API), params={**params, "format": "json"}, headers=UA, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(wait)
    raise RuntimeError("Wikimedia did not answer")


def items_for_titles(titles):
    """English Wikipedia article title -> Wikidata item, 40 titles per request, following redirects."""
    out = {}
    for part in chunks(titles):
        j = get({"_url": "https://en.wikipedia.org/w/api.php", "action": "query", "prop": "pageprops",
                 "ppprop": "wikibase_item", "redirects": 1, "titles": "|".join(part)})
        q = j.get("query", {})
        back = {t: t for t in part}
        for n in q.get("normalized", []):
            back[n["to"]] = back.get(n["from"], n["from"])
        for rd in q.get("redirects", []):
            back[rd["to"]] = back.get(rd["from"], rd["from"])
        for page in q.get("pages", {}).values():
            item = page.get("pageprops", {}).get("wikibase_item")
            if item:
                out[back.get(page["title"], page["title"])] = item
    return out


def sites_for_items(qids):
    out = {}
    for part in chunks(qids):
        j = get({"action": "wbgetentities", "ids": "|".join(part), "props": "claims|labels|descriptions",
                 "languages": "en"})
        for qid, e in j.get("entities", {}).items():
            sites = [c["mainsnak"]["datavalue"]["value"] for c in e.get("claims", {}).get("P856", [])
                     if c["mainsnak"].get("datavalue")]
            out[qid] = (sites, e.get("labels", {}).get("en", {}).get("value", ""),
                        e.get("descriptions", {}).get("en", {}).get("value", ""))
    return out


def main():
    title = {bid: WIKI.get(bid, max(names, key=len)) for bid, _, _, names in BRANDS}
    found = items_for_titles(sorted(set(title.values())))
    qids = {bid: qid or PIN.get(bid) or found.get(title[bid]) for bid, qid, _, _ in BRANDS}
    info = sites_for_items(sorted({q for q in qids.values() if q}))
    out = []
    for bid, _, kind, names in BRANDS:
        qid = qids[bid] if bid not in NO_ITEM else None
        if not qid and bid not in EXTRA:
            print(f"   !! no Wikidata item for {bid} (title {title[bid]!r})")
            continue
        sites, label, desc = info[qid] if qid else ([], names[0], "")
        domains = {}
        for s in sites:
            host = urlparse(s if "//" in s else "http://" + s).hostname or ""
            d = registrable(host)
            if d and d not in SHARED:
                domains.setdefault(d, f"https://www.wikidata.org/wiki/{qid}")
        for d, src in EXTRA.get(bid, []):
            domains.setdefault(d, src)
        print(f"{bid:16} {qid or "-":11} {label[:30]:30} {sorted(domains)}  ({desc[:50]})")
        if not domains:
            print(f"   !! no domain for {bid}")
        out.append({"id": bid, "kind": kind, "names": names, "wikidata": qid, "label": label,
                    "domains": [{"domain": d, "source": s} for d, s in sorted(domains.items())]})
    path = os.path.join(ROOT, "data", "brands.json")
    with open(path, "w") as fh:   # one brand per line
        fh.write("[\n" + ",\n".join(json.dumps(b, ensure_ascii=False) for b in out) + "\n]\n")
    print(f"{len(out)} brands -> {path}")


if __name__ == "__main__":
    main()
