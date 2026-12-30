#!/usr/bin/env python3
"""Build /states pages and the probate calculator from verified research JSON."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "states"
RESEARCH_DIRS = [Path("/tmp/research"), ROOT / "research"]
MANUAL = ROOT / "data" / "manual.json"
REFRESH = ROOT / "data" / "refresh-2026-11.json"

ORDER = [
    ("Alabama", "alabama"), ("Alaska", "alaska"), ("Arizona", "arizona"),
    ("Arkansas", "arkansas"), ("California", "california"), ("Colorado", "colorado"),
    ("Connecticut", "connecticut"), ("Delaware", "delaware"),
    ("District of Columbia", "district-of-columbia"), ("Florida", "florida"),
    ("Georgia", "georgia"), ("Hawaii", "hawaii"), ("Idaho", "idaho"),
    ("Illinois", "illinois"), ("Indiana", "indiana"), ("Iowa", "iowa"),
    ("Kansas", "kansas"), ("Kentucky", "kentucky"), ("Louisiana", "louisiana"),
    ("Maine", "maine"), ("Maryland", "maryland"), ("Massachusetts", "massachusetts"),
    ("Michigan", "michigan"), ("Minnesota", "minnesota"), ("Mississippi", "mississippi"),
    ("Missouri", "missouri"), ("Montana", "montana"), ("Nebraska", "nebraska"),
    ("Nevada", "nevada"), ("New Hampshire", "new-hampshire"), ("New Jersey", "new-jersey"),
    ("New Mexico", "new-mexico"), ("New York", "new-york"),
    ("North Carolina", "north-carolina"), ("North Dakota", "north-dakota"),
    ("Ohio", "ohio"), ("Oklahoma", "oklahoma"), ("Oregon", "oregon"),
    ("Pennsylvania", "pennsylvania"), ("Rhode Island", "rhode-island"),
    ("South Carolina", "south-carolina"), ("South Dakota", "south-dakota"),
    ("Tennessee", "tennessee"), ("Texas", "texas"), ("Utah", "utah"),
    ("Vermont", "vermont"), ("Virginia", "virginia"), ("Washington", "washington"),
    ("West Virginia", "west-virginia"), ("Wisconsin", "wisconsin"), ("Wyoming", "wyoming"),
]

BRAND = '<a class="brand" href="/" aria-label="TaxFreeTrusts home"><svg viewBox="0 0 32 32" aria-hidden="true" focusable="false"><circle cx="16" cy="16" r="14.6" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="16" cy="16" r="11.9" fill="none" stroke="currentColor" stroke-width=".7" stroke-dasharray="1.2 1.1"/><path fill="currentColor" d="M9.2 8.6h13.6v2.6h-4.1a3.9 3.9 0 0 1-.5 6.2l1.3 7.2h-7l1.3-7.2a3.9 3.9 0 0 1-.5-6.2H9.2z"/></svg><span>TaxFreeTrusts</span></a>'

FOOT_ART = '<div class="foot-art" aria-hidden="true"></div>'

CLARITY = '<script type="text/javascript">(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})(window, document, "clarity", "script", "z2r4gsv3qe");</script>'

UPDATED = "2026-10-14"
UPDATED_LABEL = "October 14, 2026"
def byline_html(updated=None, label=None):
    updated = updated or UPDATED
    label = label or UPDATED_LABEL
    return (
        '<p class="byline">By <a href="/about">TaxFreeTrusts</a></p>\n'
        f'<p class="dateline"><time datetime="{updated}">Last updated {label}</time></p>'
    )


BYLINE = byline_html()
AUTHOR_BIO = (
    '<div class="author-bio"><p class="k">TaxFreeTrusts</p>'
    '<p><a href="/about">TaxFreeTrusts</a> writes the guides on this site and drafts the will and living trust packets at the prices posted on the page. '
    'Dollar figures in the guides are copied from the statute, IRS page, or court site linked beside them.</p></div>'
)

DROP_SENTENCE = re.compile(
    r"integer used|smallEstateLimit|opened page|pages opened|page that was opened|"
    r"page extract|was not displayed|was not copied|pages that were opened|"
    r"on the code site on",
    re.I,
)

WORDS = {
    "two and one-half": 2.5, "two and a half": 2.5, "one-half of 1": 0.5,
    "one-half of one": 0.5, "ten": 10, "nine": 9, "eight": 8, "seven": 7,
    "six": 6, "five": 5, "four": 4, "three": 3, "two": 2, "one": 1,
}


def clean(text):
    if not text:
        return ""
    text = (text.replace("\u2014", ", ").replace("\u2013", "-")
            .replace("\u00a7", "section ").replace("\u2019", "'")
            .replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
            .replace("\u00a0", " ").replace("\u00bd", " 1/2"))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", " ", text).strip()
    if re.search(r"\bhonest\b", text, re.I) or re.search(r"\bJeff\b", text) or re.search(r"Hanok", text):
        raise SystemExit("banned word in copy")
    if "\u2014" in text or "\u2013" in text:
        raise SystemExit("dash left in copy")
    return text


def public_prose(text):
    text = clean(text)
    if not text:
        return ""
    parts = re.split(r"(?<=[.])\s+", text)
    kept = [p for p in parts if p and not DROP_SENTENCE.search(p)]
    return " ".join(kept).strip()


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def money(n):
    return f"${n:,.0f}" if float(n).is_integer() else f"${n:,.2f}"


def above_rate(note):
    if not note:
        return None
    if re.search(r"reasonable amount to be determined by the court", note, re.I) and not re.search(r"\d", note[:40]):
        # still look for a percent that applies above the last bracket
        pass
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)", note, re.I)
    if m:
        return float(m.group(1)) / 100.0
    for phrase, num in WORDS.items():
        if re.search(phrase + r"\s*(?:percent|per cent)", note, re.I):
            return num / 100.0
    return None


def fee_role(fees):
    t = (fees or "").lower()
    if re.search(r"no percentage|does not set a percent|no percent of", t):
        return "Reasonable compensation"
    if "not in excess" in t or "may not exceed" in t or "shall not exceed" in t or "not to exceed" in t:
        return "Statutory maximum"
    if "minimum compensation" in t or "sets minimum" in t:
        return "Statutory minimum"
    if "presumed" in t and "reasonable" in t:
        return "Presumed reasonable"
    if "percent" in t or "%" in t:
        return "Statutory commission"
    return "Reasonable compensation"


def tax_card(row):
    kind = row.get("taxKind")
    raw = row.get("taxDetail") or ""
    detail = raw.lower()
    if not raw.strip():
        return None
    # A second tax was not on the page we used. Do not print a short label for it.
    if "separate official page on an estate tax" in detail:
        return None
    if "no longer has an estate tax or inheritance tax" in detail and "still subject" in detail:
        return None
    if (
        "no longer has an estate tax" in detail
        or "no state estate transfer tax is due" in detail
        or "not currently imposed or collected" in detail
        or "there is no longer an estate tax" in detail
        or ("pick-up tax" in detail and "no longer" in detail)
    ):
        return "No current estate tax"
    # Illinois mentions the federal credit and also has its own exclusion.
    own_exclusion = "imposes an estate tax" in detail and "exclusion" in detail
    pickup = (
        "equal to the maximum allowable federal credit" in detail
        or "maximum federal estate tax credit" in detail
    )
    if pickup and not own_exclusion:
        return "Tied to a federal credit"
    if kind == "none" or "no estate tax" in detail or ("does not have an inheritance tax" in detail and "no estate" in detail):
        if kind == "inheritance":
            return "Inheritance tax"
        if "eliminated" in detail or "repeal" in detail or "no longer" in detail or "not required" in detail or kind == "none":
            return "No current estate tax"
    if kind == "both":
        return "Estate and inheritance tax"
    if kind == "inheritance":
        return "Inheritance tax"
    if kind == "estate":
        return "Estate tax"
    return None


def community_card(row):
    if not row.get("communityDetail"):
        return None
    d = row.get("communityDetail").lower()
    c = row.get("community")
    if "marital property" in d:
        return "Marital property"
    if c == "community":
        return "Community property"
    if c == "opt-in" and "may hold" in d:
        return "May be held as community property"
    if c == "opt-in":
        return "Opt-in community property"
    if c == "common-law":
        return "Separate property"
    return "Spouses' property"


def formulas_for(row):
    out = []
    ff = row.get("feeFormula")
    if ff and ff.get("brackets"):
        note = clean(ff.get("aboveNote") or "")
        out.append({
            "label": fee_role(row.get("fees")),
            "base": clean(ff.get("base") or "the value described in the statute"),
            "kind": "marginal",
            "brackets": ff["brackets"],
            "aboveRate": above_rate(note),
            "aboveNote": note,
        })
    if row.get("slug") == "florida":
        out.append({
            "label": "Attorney fee presumed reasonable. Not a mandatory fee.",
            "base": "the compensable value of the estate, the inventory value of the probate estate assets and the income earned during administration",
            "kind": "fl-atty",
            "brackets": [],
            "aboveRate": None,
            "aboveNote": "Section 733.6171 says there is not a mandatory statutory attorney fee. The schedule is what the statute calls presumed reasonable for ordinary services.",
        })
    return out


def load_rows():
    by = {}
    for folder in RESEARCH_DIRS:
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.json")):
            if path.name == "manual.json":
                continue
            data = json.loads(path.read_text())
            if isinstance(data, dict):
                data = [data]
            for row in data:
                by[row["slug"]] = row
    if MANUAL.exists():
        for row in json.loads(MANUAL.read_text()):
            by[row["slug"]] = row
    if REFRESH.exists():
        for row in json.loads(REFRESH.read_text()):
            by[row["slug"]] = row
    return by


def sources_of(row):
    seen = set()
    items = []
    for key in ("processSource", "feesSource", "smallEstateSource", "taxSource", "communitySource", "trustSource"):
        src = row.get(key) or {}
        url = src.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        items.append({"title": clean(src.get("title") or url), "url": url})
    for src in row.get("extraSources") or []:
        url = src.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        items.append({"title": clean(src.get("title") or url), "url": url})
    if row.get("slug") == "california":
        extra = [
            ("California Courts, adjusted small-estate amounts", "https://selfhelp.courts.ca.gov/probate/simple-transfer"),
            ("Judicial Council, Probate Code section 890 adjusted amounts", "https://courts.ca.gov/system/files/file/probate-code-890-adjusted-amounts.pdf"),
        ]
        for title, url in extra:
            if url not in seen:
                items.append({"title": title, "url": url})
                seen.add(url)
    if row.get("slug") == "florida":
        for title, url in (
            ("2026 Florida Statutes section 735.201", "https://www.flsenate.gov/Laws/Statutes/2026/735.201"),
            ("2026 Florida Statutes section 733.6171", "https://www.flsenate.gov/Laws/Statutes/2026/733.6171"),
        ):
            if url not in seen:
                items.append({"title": title, "url": url})
                seen.add(url)
    if row.get("slug") == "washington":
        url = "https://dor.wa.gov/taxes-rates/other-taxes/estate-tax-tables"
        if url not in seen:
            items.append({"title": "Washington Department of Revenue, estate tax tables", "url": url})
    return items


def gaps_for(row):
    gaps = []
    if not public_prose(row.get("process")):
        gaps.append("probate process")
    if not public_prose(row.get("fees")):
        gaps.append("statutory or typical fees")
    if not public_prose(row.get("smallEstate")) and row.get("smallEstateLimit") is None:
        gaps.append("small-estate affidavit limit")
    if not public_prose(row.get("taxDetail")):
        gaps.append("estate or inheritance tax")
    if not public_prose(row.get("communityDetail")):
        gaps.append("community property status")
    detail = (row.get("taxDetail") or "") + " " + (row.get("smallEstate") or "")
    if re.search(
        r"does not mention an inheritance tax|inheritance tax not|"
        r"whether an inheritance tax exists|does not say there is no inheritance tax",
        detail,
        re.I,
    ):
        if "inheritance tax" not in " ".join(gaps):
            gaps.append("inheritance tax, not stated on the estate-tax page")
    if re.search(r"separate official page on an estate tax", row.get("taxDetail") or "", re.I):
        gaps.append("estate tax, not on the inheritance-tax page")
    return gaps


def sentences(text):
    return [p for p in re.split(r"(?<=[.])\s+", text.strip()) if p]


def split_answer(text):
    parts = sentences(text)
    if not parts:
        return ""
    if len(parts) <= 2:
        return f'<p class="answer">{esc(" ".join(parts))}</p>'
    n = 1 if len(parts[0]) >= 220 else 2
    answer = " ".join(parts[:n])
    detail = " ".join(parts[n:])
    html = f'<p class="answer">{esc(answer)}</p>'
    if detail:
        html += f"\n<p>{esc(detail)}</p>"
    return html


def section(title, text, source, lead=""):
    prose = public_prose(text)
    if not prose:
        return ""
    if lead:
        body = f'<p class="answer">{esc(lead)}</p>\n<p>{esc(prose)}</p>'
    else:
        body = split_answer(prose)
    src = ""
    if source and source.get("url"):
        src = f'<p class="sources">Source: <a href="{esc(source["url"])}">{esc(clean(source.get("title") or "Statute or court page"))}</a></p>'
    return f"<h2>{esc(title)}</h2>\n{body}\n{src}\n"


def place(name):
    if name == "District of Columbia":
        return "the District of Columbia"
    return name


def sentence_place(name):
    text = place(name)
    return text[:1].upper() + text[1:]


def court_phrase(court):
    court = clean(court)
    if court[:1].islower():
        court = court[:1].upper() + court[1:]
    if court.lower().startswith(("the ", "a ", "an ")):
        return court
    return "the " + court


def tax_lead(name, card):
    mapping = {
        "No current estate tax": f"{sentence_place(name)} has no current estate tax on the page linked below.",
        "Estate tax": f"{sentence_place(name)} levies an estate tax.",
        "Inheritance tax": f"{sentence_place(name)} levies an inheritance tax.",
        "Estate and inheritance tax": f"{sentence_place(name)} levies an estate tax and an inheritance tax.",
        "Tied to a federal credit": f"{sentence_place(name)}'s estate tax on the page linked below is tied to a federal credit.",
    }
    return mapping.get(card, f"The tax result for {place(name)} on this page is {card}.")


def spouse_lead(name, card):
    mapping = {
        "Community property": f"Spouses in {place(name)} hold community property.",
        "Separate property": f"Spouses in {place(name)} hold separate property.",
        "Marital property": f"Spouses in {place(name)} hold marital property.",
        "May be held as community property": f"Spouses in {place(name)} may hold property as community property.",
        "Opt-in community property": f"Spouses in {place(name)} may opt into community property.",
    }
    return mapping.get(card, f"Spouses in {place(name)}: {card}.")


def fee_lead(name, fees):
    where = place(name)
    role = fee_role(fees)
    if role == "Reasonable compensation":
        return f"In {where}, probate compensation is reasonable compensation under the statute linked below."
    if role == "Presumed reasonable":
        return f"In {where}, the statute states a fee it calls presumed reasonable."
    article = "an" if role[:1].lower() in "aeiou" else "a"
    return f"In {where}, probate compensation is {article} {role[0].lower() + role[1:]}."


def section_leads(row):
    name = row["name"]
    leads = {}
    if row.get("courtName") and public_prose(row.get("process")):
        leads["The probate path"] = clean(row["processLead"]) if row.get("processLead") else f"In {place(name)}, the estate is opened in {court_phrase(row['courtName'])}."
    if public_prose(row.get("fees")):
        leads["Fees"] = clean(row["feeLead"]) if row.get("feeLead") else fee_lead(name, row.get("fees") or "")
    if public_prose(row.get("smallEstate")):
        limit = row.get("smallEstateLimit")
        if isinstance(limit, (int, float)):
            leads["Small estate"] = f"{sentence_place(name)}'s small-estate figure on this page is {money(limit)} when the statute's conditions are met."
        else:
            leads["Small estate"] = f"{sentence_place(name)} has a small-estate procedure. The statute states who can use it."
    if public_prose(row.get("taxDetail")) and (row.get("taxCard") or tax_card(row)):
        leads["Estate or inheritance tax"] = clean(row["taxLead"]) if row.get("taxLead") else tax_lead(name, row.get("taxCard") or tax_card(row))
    if public_prose(row.get("communityDetail")) and community_card(row):
        leads["Property of spouses"] = spouse_lead(name, community_card(row))
    return leads


def fact_cards(row):
    cards = []
    if row.get("courtName"):
        court = clean(row["courtName"])
        if court[:1].islower():
            court = court[:1].upper() + court[1:]
        cards.append(("Court", court, "Where the estate is opened."))
    limit = row.get("smallEstateLimit")
    if isinstance(limit, (int, float)):
        cards.append(("Small-estate figure", money(limit), "Only if the statute's conditions are met. Read the section below."))
    tc = row.get("taxCard") or tax_card(row)
    if tc:
        cards.append(("Tax", tc, "See the tax section for the exemption or the repeal."))
    cc = community_card(row)
    if cc:
        cards.append(("Spouses", cc, "See the property section for the statute's words."))
    if not cards:
        return ""
    bits = []
    for k, strong, rest in cards:
        bits.append(f'<div class="fact"><span class="k">{esc(k)}</span><strong>{esc(strong)}</strong><p>{esc(rest)}</p></div>')
    return '<div class="fact-grid">' + "".join(bits) + "</div>"


def faqs(row):
    name = row["name"]
    items = []
    for item in row.get("queryFaqs") or []:
        items.append((clean(item["q"]), public_prose(item["a"])))
    items.append((
        f"Does a living trust avoid probate in {name}?",
        "A revocable living trust holds the assets you title in the trustee's name. The successor trustee handles those assets. Property still titled in your own name can be a probate matter. A pour-over will can send leftover assets into the trust, and those leftover assets may still pass through probate first."
    ))
    if public_prose(row.get("smallEstate")):
        items.append((f"What is the small-estate procedure in {name}?", public_prose(row["smallEstate"])))
    if public_prose(row.get("fees")):
        items.append((f"How are probate fees set in {name}?", public_prose(row["fees"])))
    if public_prose(row.get("taxDetail")):
        items.append((f"Does {name} tax an estate or an inheritance?", public_prose(row["taxDetail"])))
    if public_prose(row.get("communityDetail")):
        items.append((f"How does {name} treat property of spouses?", public_prose(row["communityDetail"])))
    return items


def json_ld(row, url):
    name = row["name"]
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://taxfreetrusts.com/"},
            {"@type": "ListItem", "position": 2, "name": "States", "item": "https://taxfreetrusts.com/states/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": url},
        ],
    }
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faqs(row)
        ],
    }
    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": clean(row.get("headline") or f"Living trust vs probate in {name}"),
        "datePublished": "2026-10-13",
        "dateModified": row.get("dateModified") or UPDATED,
        "author": {"@type": "Organization", "name": "TaxFreeTrusts", "url": "https://taxfreetrusts.com/about"},
        "publisher": {
            "@type": "Organization",
            "name": "TaxFreeTrusts",
            "url": "https://taxfreetrusts.com/",
            "logo": {"@type": "ImageObject", "url": "https://taxfreetrusts.com/icon-512.png"},
        },
        "mainEntityOfPage": url,
    }
    blob = json.dumps([crumbs, faq, article], ensure_ascii=True).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{blob}</script>'


def chrome(current_learn=False):
    learn = ' aria-current="page"' if current_learn else ""
    nav = f'''<header class="site-head"><div class="wrap">{BRAND}
<nav class="nav-desk" aria-label="Main"><a href="/pricing">Plans and prices</a><a href="/learn-living-trust"{learn}>Learn</a><a href="/about">About</a><a href="/support">Support</a><a class="btn btn-ink btn-small" href="/start">Start the planner</a></nav>
<details class="nav-mob"><summary>Menu</summary><nav aria-label="Main, mobile"><ul><li><a href="/pricing">Plans and prices</a></li><li><a href="/learn-living-trust"{learn}>Learn</a></li><li><a href="/about">About</a></li><li><a href="/support">Support</a></li><li><a href="/start">Start the planner</a></li></ul></nav></details>
</div></header>'''
    foot = f'''<footer class="site-foot">{FOOT_ART}<div class="wrap"><div class="foot-grid">
<div>{BRAND}<p style="margin-top:14px;max-width:24em">A draft desk for wills and living trusts. Five questions, posted prices, a packet you print, sign and fund.</p></div>
<div><h2>Packets</h2><ul><li><a href="/pricing">Plans and prices</a></li><li><a href="/start">Start the planner</a></li></ul></div>
<div><h2>Learn</h2><ul><li><a href="/learn-living-trust">Living trusts</a></li><li><a href="/learn-fund">Funding a trust</a></li><li><a href="/learn-taxes">Trusts and taxes</a></li><li><a href="/states/">Probate by state</a></li></ul></div>
<div><h2>The desk</h2><ul><li><a href="/about">About</a></li><li><a href="/support">Support</a></li><li><!--email_off--><a href="mailto:plan@taxfreetrusts.com">plan@taxfreetrusts.com</a><!--/email_off--></li><li><a href="/privacy">Privacy</a></li><li><a href="/terms">Terms</a></li></ul></div>
</div><div class="foot-line"><span>Education and document drafts. Not legal or tax advice.</span><span>&copy; 2026 TaxFreeTrusts.com</span></div></div></footer>'''
    return nav, foot


def head(title, desc, url, ld=""):
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#080b14">
<link rel="canonical" href="{esc(url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="https://taxfreetrusts.com/icon-512.png">
<meta property="og:image:alt" content="TaxFreeTrusts seal">
<meta property="og:site_name" content="TaxFreeTrusts">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="https://taxfreetrusts.com/icon-512.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/favicon-32x32.png" type="image/png" sizes="32x32">
<link rel="icon" href="/favicon-16x16.png" type="image/png" sizes="16x16">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="stylesheet" href="/fonts.css">
<link rel="stylesheet" href="/site.css">
{ld}
{CLARITY}
</head>'''


def related_html(row):
    links = row.get("related") or []
    if not links:
        return ""
    items = "".join(
        f'<li><a href="{esc(item["href"])}">{esc(clean(item["text"]))}</a></li>'
        for item in links
    )
    return (
        "<h2>Related guides</h2>\n"
        '<p class="answer">These guides on this site cover the same questions.</p>\n'
        f"<ul>{items}</ul>\n"
    )


def page_for(row):
    name = row["name"]
    slug = row["slug"]
    url = f"https://taxfreetrusts.com/states/{slug}"
    desc = row.get("seoDescription") or f"Living trust or probate in {name}: the court path, fees, small-estate rule, tax, and spouses' property, each point linked to a statute or a court site."
    if not row.get("seoDescription") and len(desc) > 160:
        desc = f"Living trust or probate in {name}, with the statute or court page linked for each point."
    title = row.get("seoTitle") or f"Living trust vs probate in {name} | TaxFreeTrusts"
    title = clean(title)
    desc = clean(desc)
    ld = json_ld(row, url)
    nav, foot = chrome()
    gaps = gaps_for(row)
    faq_html = "".join(
        f"<details><summary>{esc(q)}</summary><div class=\"ans\"><p>{esc(a)}</p></div></details>"
        for q, a in faqs(row)
    )
    src_html = "".join(f'<li><a href="{esc(s["url"])}">{esc(s["title"])}</a></li>' for s in sources_of(row))
    forms = formulas_for(row)
    base_hint = forms[0]["base"] if forms else "a figure you want to compare with the small-estate amount on this page"
    calc = f'''<form class="calc" data-state="{esc(slug)}" action="#calc-{esc(slug)}">
<p class="eyebrow">Calculator</p>
<h2 id="calc-{esc(slug)}">Probate cost</h2>
<p class="answer">The result is the statutory schedule on this page applied to the amount you enter.</p>
<div class="field"><label for="estate-{esc(slug)}">Amount to test</label>
<span class="hint" style="display:block;font-weight:400;color:var(--muted);font-size:14.5px;margin:0 0 8px">{esc(base_hint)}</span>
<input id="estate-{esc(slug)}" name="estate" inputmode="decimal" autocomplete="off"></div>
<button class="btn btn-ink" type="submit">Calculate</button>
<div class="calc-out" role="status" aria-live="polite"></div>
</form>'''
    leads = section_leads(row)
    trust_copy = public_prose(row.get("trustCopy") or "A revocable living trust holds assets you title in the trustee's name. You can serve as trustee while you are able. At death, the successor trustee handles those assets. Property you leave in your own name can still go through the probate court. A pour-over will sends leftover assets into the trust, and those leftover assets may pass through probate first.")
    trust_src = row.get("trustSource") or {}
    trust_src_html = ""
    if trust_src.get("url"):
        trust_src_html = f'\n<p class="sources">Source: <a href="{esc(trust_src["url"])}">{esc(clean(trust_src.get("title") or "Statute or court page"))}</a></p>'
    trust_heading = clean(row.get("trustHeading") or "Living trust or probate")
    lede = clean(row.get("lede") or f"A funded revocable living trust lets the successor trustee handle assets titled to the trustee. Property left in your own name can still be a probate matter in {place(name)}.")
    dated = byline_html(row.get("dateModified"), row.get("dateLabel"))
    h1 = clean(row.get("h1") or name)
    body = f'''{head(title, desc, url, ld)}
<body>
<a class="skip" href="#main">Skip to content</a>
{nav}
<main id="main">
<section class="page-head has-seal"><div class="wrap">
<p class="crumb"><a href="/">Home</a> / <a href="/states/">States</a> / {esc(name)}</p>
{dated}
<p class="eyebrow">Living trust or probate</p>
<h1>{esc(h1)}</h1>
<p class="lede">{esc(lede)}</p>
</div></section>
<div class="wrap article-grid"><article class="prose">
{fact_cards(row)}
<h2>{esc(trust_heading)}</h2>
{split_answer(trust_copy)}
{trust_src_html}
{section("The probate path", row.get("process"), row.get("processSource"), leads.get("The probate path", ""))}
{section("Fees", row.get("fees"), row.get("feesSource"), leads.get("Fees", ""))}
{calc}
{section("Small estate", row.get("smallEstate"), row.get("smallEstateSource"), leads.get("Small estate", ""))}
{section("Estate or inheritance tax", row.get("taxDetail"), row.get("taxSource"), leads.get("Estate or inheritance tax", ""))}
{section("Property of spouses", row.get("communityDetail"), row.get("communitySource"), leads.get("Property of spouses", ""))}
<h2>Questions</h2>
<p class="answer">The answers use the same statute and court pages as the sections above.</p>
<div class="faq">{faq_html}</div>
{related_html(row)}
<h2>Sources</h2>
<p class="answer">These are the statute and court pages used above.</p>
<ul class="sources">{src_html}</ul>
{AUTHOR_BIO}
</article>
<aside><div class="aside-card">
<p class="eyebrow">Planner</p>
<h2>Start with {esc(name)} filled in</h2>
<p class="muted">Five questions. The state field opens on {esc(name)}.</p>
<a class="btn btn-ink btn-block" href="/start?state={esc(slug)}">Start the planner</a>
<p style="margin:14px 0 0"><a href="/pricing">Living trust packet, $349</a></p>
<p style="margin:14px 0 0"><a href="/states/">All states</a></p>
</div></aside>
</div>
</main>
{foot}
<script src="/payments.js"></script>
<script src="/probate-calc.js"></script>
<script src="/motion.js"></script>
</body>
</html>
'''
    return body, forms, gaps


def hub(rows):
    url = "https://taxfreetrusts.com/states/"
    desc = "Probate and living trusts in all 50 states and the District of Columbia, with statute and court sources."
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://taxfreetrusts.com/"},
            {"@type": "ListItem", "position": 2, "name": "States", "item": url},
        ],
    }
    faq_pairs = [
        ("What is on each state page?", "Each page states the probate path, fees, the small-estate procedure, estate or inheritance tax, and how spouses hold property, with the statute or court page linked."),
        ("How does the probate cost calculator get its number?", "The calculator multiplies a statutory schedule printed on that state's page. When the statute sets no percentage, the calculator returns no dollar fee."),
    ]
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faq_pairs
        ],
    }
    page = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "Probate by state",
        "url": url,
        "dateModified": UPDATED,
        "author": {"@type": "Organization", "name": "TaxFreeTrusts", "url": "https://taxfreetrusts.com/about"},
        "publisher": {
            "@type": "Organization",
            "name": "TaxFreeTrusts",
            "url": "https://taxfreetrusts.com/",
            "logo": {"@type": "ImageObject", "url": "https://taxfreetrusts.com/icon-512.png"},
        },
    }
    ld = json.dumps([crumbs, faq, page], ensure_ascii=True).replace("<", "\\u003c")
    nav, foot = chrome()
    links = []
    for name, slug in ORDER:
        row = rows[slug]
        bits = []
        if isinstance(row.get("smallEstateLimit"), (int, float)):
            bits.append(money(row["smallEstateLimit"]))
        card = tax_card(row)
        if card:
            bits.append(card)
        small = f'<small>{esc(" · ".join(bits))}</small>' if bits else ""
        links.append(f'<li><a href="/states/{slug}">{esc(name)}{small}</a></li>')
    options = "".join(f'<option value="{slug}">{esc(name)}</option>' for name, slug in ORDER)
    faq_html = "".join(f"<details><summary>{esc(q)}</summary><div class=\"ans\"><p>{esc(a)}</p></div></details>" for q, a in faq_pairs)
    return f'''{head("Probate by state | TaxFreeTrusts", desc, url, f'<script type="application/ld+json">{ld}</script>')}
<body>
<a class="skip" href="#main">Skip to content</a>
{nav}
<main id="main">
<section class="page-head has-seal"><div class="wrap">
<p class="crumb"><a href="/">Home</a> / States</p>
{BYLINE}
<p class="eyebrow">Living trust or probate</p>
<h1>Probate by state</h1>
<p class="lede">A funded revocable living trust lets the successor trustee handle assets titled to the trustee. Open a state for the court, the fee rule, the small-estate figure, tax, and how spouses hold property.</p>
</div></section>
<div class="wrap" style="padding-top:clamp(36px,5vw,64px);padding-bottom:clamp(64px,8vw,100px)">
<form class="calc" data-state="alabama" action="#calc-hub">
<p class="eyebrow">Calculator</p>
<h2 id="calc-hub">Probate cost</h2>
<p class="answer">The result is that state's statutory schedule applied to the amount you enter.</p>
<div class="field"><label for="calc-state">State</label>
<select id="calc-state" name="state">{options}</select></div>
<div class="field"><label for="estate-hub">Amount to test</label>
<input id="estate-hub" name="estate" inputmode="decimal" autocomplete="off"></div>
<button class="btn btn-ink" type="submit">Calculate</button>
<div class="calc-out" role="status" aria-live="polite"></div>
<p style="margin:14px 0 0"><a id="calc-link" href="/states/alabama">Open the Alabama page</a></p>
</form>
<h2>The states</h2>
<p class="answer">Fifty states and the District of Columbia. Each link opens that state's guide.</p>
<ul class="state-dir">{''.join(links)}</ul>
<h2>Questions</h2>
<p class="answer">The answers below use the same statute and court pages as the state guides.</p>
<div class="faq">{faq_html}</div>
{AUTHOR_BIO}
</div>
</main>
{foot}
<script src="/payments.js"></script>
<script src="/probate-calc.js"></script>
<script src="/motion.js"></script>
</body>
</html>
'''


CALC_JS = r'''
(function () {
  function money(n) {
    return n.toLocaleString("en-US", {style: "currency", currency: "USD"});
  }
  function marginal(value, brackets, aboveRate) {
    var fee = 0, prev = 0, i, cap, slice;
    for (i = 0; i < brackets.length; i++) {
      cap = brackets[i].upTo;
      slice = Math.min(value, cap) - prev;
      if (slice > 0) fee += slice * brackets[i].rate;
      prev = cap;
      if (value <= cap) return {fee: fee, partial: false};
    }
    if (value > prev) {
      if (aboveRate == null) return {fee: fee, partial: true, prev: prev};
      fee += (value - prev) * aboveRate;
    }
    return {fee: fee, partial: false};
  }
  function flAttorney(v) {
    var fee = v <= 40000 ? 1500 : v <= 70000 ? 2250 : 3000;
    if (v <= 100000) return {fee: fee, partial: false};
    var steps = [[1000000, 0.03], [3000000, 0.025], [5000000, 0.02], [10000000, 0.015]];
    var prev = 100000, i, cap, slice;
    fee = 3000;
    for (i = 0; i < steps.length; i++) {
      cap = steps[i][0];
      slice = Math.min(v, cap) - prev;
      if (slice > 0) fee += slice * steps[i][1];
      prev = cap;
      if (v <= cap) return {fee: fee, partial: false};
    }
    fee += (v - prev) * 0.01;
    return {fee: fee, partial: false};
  }
  function runFormula(value, f) {
    if (f.kind === "fl-atty") return flAttorney(value);
    return marginal(value, f.brackets || [], f.aboveRate);
  }
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function skeletonHtml() {
    return "<div class=\"calc-skel\" aria-hidden=\"true\"><i class=\"k\"></i><i class=\"n\"></i><i class=\"w\"></i><i class=\"m\"></i><i class=\"w\"></i></div>";
  }
  function paint(out, html, first) {
    out.classList.remove("is-revealing");
    if (!first || reduce) {
      out.innerHTML = html;
      return;
    }
    out.innerHTML = "<div class=\"calc-result\">" + html + "</div>" + skeletonHtml();
    out.classList.add("is-revealing");
    window.setTimeout(function () {
      out.classList.remove("is-revealing");
      var skel = out.querySelector(".calc-skel");
      if (skel) skel.remove();
    }, 220);
  }
  function render(form, slug, value) {
    var data = (window.PROBATE_CALC || {})[slug] || {};
    var out = form.querySelector(".calc-out");
    var lines = [];
    if (!(value >= 0)) {
      paint(out, "<p>Enter a dollar amount of zero or more, then choose Calculate.</p>", false);
      return;
    }
    (data.formulas || []).forEach(function (f) {
      var result = runFormula(value, f);
      var text = "<p><span class=\"k\" style=\"font:500 12px/1.2 var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)\">" + f.label + "</span><strong>" + money(result.fee) + "</strong></p>";
      text += "<p>" + f.base + ".</p>";
      if (result.partial) text += "<p>Above " + money(result.prev) + ", the statute does not set a percentage. That part is not in this figure.</p>";
      if (f.aboveNote) text += "<p>" + f.aboveNote + "</p>";
      lines.push(text);
    });
    if (!data.formulas || !data.formulas.length) {
      lines.push("<p><strong>No percentage to multiply.</strong></p><p>The sources on this page do not give a single statutory percentage of one estate value.</p>");
    }
    if (typeof data.limit === "number") {
      var side = value <= data.limit ? "at or under" : "over";
      lines.push("<p>That amount is " + side + " the " + money(data.limit) + " figure on this page. The statute still has conditions. The number alone does not decide the procedure.</p>");
    }
    var first = form.getAttribute("data-revealed") !== "1";
    paint(out, lines.join(""), first);
    form.setAttribute("data-revealed", "1");
  }
  document.querySelectorAll("form.calc").forEach(function (form) {
    var select = form.querySelector("select");
    var out = form.querySelector(".calc-out");
    if (out && !out.textContent.trim()) {
      out.innerHTML = "<p>Enter an amount, then choose Calculate.</p>";
    }
    function slug() {
      return select ? select.value : form.getAttribute("data-state");
    }
    function go(event) {
      if (event) event.preventDefault();
      var input = form.querySelector("input");
      var raw = (input.value || "").replace(/[^0-9.]/g, "");
      render(form, slug(), raw === "" ? NaN : Number(raw));
      var link = document.getElementById("calc-link");
      if (link && select) {
        var label = select.options[select.selectedIndex].text;
        link.href = "/states/" + select.value;
        link.textContent = "Open the " + label + " page";
      }
    }
    form.addEventListener("submit", go);
    if (select) select.addEventListener("change", function (event) {
      var input = form.querySelector("input");
      var raw = (input.value || "").replace(/[^0-9.]/g, "");
      if (raw === "" && form.getAttribute("data-revealed") !== "1") {
        var link = document.getElementById("calc-link");
        if (link) {
          var label = select.options[select.selectedIndex].text;
          link.href = "/states/" + select.value;
          link.textContent = "Open the " + label + " page";
        }
        return;
      }
      go(event);
    });
  });
})();
'''


def sitemap(urls, lastmod=None):
    from datetime import date
    lastmod = lastmod or date.today().isoformat()
    core = [
        "https://taxfreetrusts.com/",
        "https://taxfreetrusts.com/pricing",
        "https://taxfreetrusts.com/start",
        "https://taxfreetrusts.com/learn-living-trust",
        "https://taxfreetrusts.com/learn-fund",
        "https://taxfreetrusts.com/learn-taxes",
        "https://taxfreetrusts.com/best-trusts-for-families",
        "https://taxfreetrusts.com/will-or-living-trust",
        "https://taxfreetrusts.com/about",
        "https://taxfreetrusts.com/support",
        "https://taxfreetrusts.com/privacy",
        "https://taxfreetrusts.com/terms",
        "https://taxfreetrusts.com/states/",
    ]
    locs = core + urls
    skipped = ("llms.txt", "api/trusts.json", ".html")
    locs = [u for u in locs if not any(part in u for part in skipped)]
    body = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{lastmod}</lastmod></url>" for u in locs
    )
    text = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "\n</urlset>\n"
    if "llms.txt" in text or "trusts.json" in text or ".html" in text:
        raise SystemExit("sitemap still has a redirecting or excluded URL")
    (ROOT / "sitemap.xml").write_text(text)


def patch_sitemap(urls_dates):
    path = ROOT / "sitemap.xml"
    text = path.read_text()
    for url, lastmod in urls_dates.items():
        pattern = rf"(<loc>{re.escape(url)}</loc><lastmod>)[^<]+(</lastmod>)"
        text, n = re.subn(pattern, rf"\g<1>{lastmod}\g<2>", text, count=1)
        if n != 1:
            raise SystemExit("sitemap loc missing: " + url)
    path.write_text(text)


def main():
    only = None
    args = sys.argv[1:]
    if args and args[0] == "--only":
        if len(args) < 2:
            raise SystemExit("usage: build_states.py --only slug,slug")
        only = [part.strip() for part in args[1].split(",") if part.strip()]
    rows = load_rows()
    if only:
        OUT.mkdir(exist_ok=True)
        dates = {}
        for slug in only:
            name = next((n for n, s in ORDER if s == slug), None)
            if not name or slug not in rows:
                raise SystemExit("missing " + slug)
            row = rows[slug]
            row["name"] = name
            row["slug"] = slug
            html_text, _forms, _gaps = page_for(row)
            if "\u2014" in html_text or "\u2013" in html_text:
                raise SystemExit("dash in " + slug)
            if re.search(r"\bhonest\b", html_text, re.I) or "Jeff" in html_text or "Hanok" in html_text:
                raise SystemExit("banned word in " + slug)
            (OUT / f"{slug}.html").write_text(html_text)
            modified = row.get("dateModified") or UPDATED
            dates[f"https://taxfreetrusts.com/states/{slug}"] = modified
            print("wrote", slug)
        patch_sitemap(dates)
        print("refreshed", ", ".join(only))
        return
    missing = [slug for _, slug in ORDER if slug not in rows]
    if missing:
        raise SystemExit("missing states: " + ", ".join(missing))
    OUT.mkdir(exist_ok=True)
    calc = {}
    gap_report = {}
    state_urls = []
    for name, slug in ORDER:
        row = rows[slug]
        row["name"] = name
        row["slug"] = slug
        html_text, forms, gaps = page_for(row)
        if "\u2014" in html_text or "\u2013" in html_text:
            raise SystemExit("dash in " + slug)
        if re.search(r"\bhonest\b", html_text, re.I) or "Jeff" in html_text or "Hanok" in html_text:
            raise SystemExit("banned word in " + slug)
        (OUT / f"{slug}.html").write_text(html_text)
        calc[slug] = {
            "name": name,
            "limit": row.get("smallEstateLimit") if isinstance(row.get("smallEstateLimit"), (int, float)) else None,
            "formulas": forms,
        }
        if gaps:
            gap_report[name] = gaps
        state_urls.append(f"https://taxfreetrusts.com/states/{slug}")
    hub_html = hub(rows)
    (OUT / "index.html").write_text(hub_html)
    js = "window.PROBATE_CALC = " + json.dumps(calc, ensure_ascii=True) + ";\n" + CALC_JS
    (ROOT / "probate-calc.js").write_text(js)
    sitemap(state_urls)
    (ROOT / "data" / "gaps.json").write_text(json.dumps(gap_report, indent=2) + "\n")
    print(f"pages {len(ORDER)} gaps {len(gap_report)}")
    for name, gaps in gap_report.items():
        print(f"  {name}: {', '.join(gaps)}")


if __name__ == "__main__":
    main()
