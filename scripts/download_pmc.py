"""Download open-access articles from PubMed Central via NCBI E-utilities.

How it works:
  1. `esearch` finds PMC article IDs for each search term (open-access filter on).
  2. `efetch` downloads each article's full text as JATS XML.
  3. We read the license from the XML itself and keep only articles we may reuse
     (CC0, CC BY, CC BY-NC) that include a full-text body.
  4. Each kept article is saved to data/raw/pmc/PMC<id>.xml and recorded in data/sources.csv.

Re-running is safe: articles already on disk are not downloaded again.

Usage:
  python -m scripts.download_pmc --limit 5     # quick test run
  python -m scripts.download_pmc               # full download

NCBI allows 3 requests/second without an API key (10 with one). Set NCBI_API_KEY in .env
to go faster; it is optional.
"""

from __future__ import annotations

import argparse
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from rag.config import PROJECT_ROOT, load_config
from scripts.manifest import upsert_rows
from scripts.net import PoliteSession

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

# PubMed query syntax: [tiab] = word must appear in the title or abstract, [ti] = title only,
# [mh] = MeSH subject heading. Requiring the topic in the title/abstract keeps out articles
# that only mention addiction in passing (e.g. general PTSD therapy studies).
OUD = (
    '("opioid use disorder"[tiab] OR "opioid dependence"[tiab]'
    ' OR "opioid-related disorders"[mh])'
)
SUD = (
    '("substance use disorder"[tiab] OR "substance use disorders"[tiab]'
    ' OR "addiction treatment"[tiab] OR "substance-related disorders"[mh])'
)
SEARCH_TERMS = {
    "moud_retention": (
        f"{OUD} AND (buprenorphine[tiab] OR methadone[tiab] OR naltrexone[tiab])"
        " AND (retention[tiab] OR discontinuation[tiab] OR dropout[tiab])"
    ),
    "moud_outcomes": (
        f'{OUD} AND ("medications for opioid use disorder"[tiab] OR MOUD[tiab]'
        ' OR "opioid agonist treatment"[tiab])'
        " AND (outcome[tiab] OR outcomes[tiab] OR mortality[tiab])"
    ),
    "sud_completion": (
        f'{SUD} AND ("treatment completion"[tiab] OR "completed treatment"[tiab]'
        ' OR "treatment dropout"[tiab])'
    ),
    "sud_retention": (
        f'{SUD} AND ("treatment retention"[tiab] OR "retention in treatment"[tiab])'
        " AND (outpatient[tiab] OR residential[tiab] OR inpatient[tiab])"
    ),
    "teds": '("Treatment Episode Data Set"[tiab] OR TEDS-D[tiab] OR TEDS-A[tiab])',
    "stimulant_cm": (
        '"contingency management"[ti] AND (stimulant[tiab] OR methamphetamine[tiab]'
        ' OR cocaine[tiab] OR "substance use"[tiab])'
    ),
    "aud_treatment": (
        '"alcohol use disorder"[tiab]'
        " AND (treatment[ti] OR pharmacotherapy[ti] OR naltrexone[ti] OR acamprosate[ti])"
        " AND (outcomes[tiab] OR retention[tiab])"
        # leave out lab/genetics studies of treatment response
        " NOT (genetic[ti] OR variants[ti] OR polymorphism[ti] OR polymorphisms[ti]"
        " OR biomarker[ti] OR omics[ti] OR plasma[ti] OR mechanisms[ti])"
    ),
}
DEFAULT_PER_TERM = 15  # 7 terms x 15 = up to ~105 articles

# License families we accept. NoDerivatives (ND) and ShareAlike (SA) licenses are skipped.
ALLOWED_LICENSES = {"CC0", "CC-PDM", "CC-BY", "CC-BY-NC"}
MIN_BODY_CHARS = 3000  # skip articles where PMC only provides an abstract
# JATS article types we keep. Excludes conference abstracts ("abstract"), editorials,
# letters, corrections, and case reports.
ALLOWED_ARTICLE_TYPES = {
    "research-article", "review-article", "systematic-review", "brief-report",
    "rapid-communication", "report",
}

XLINK = "{http://www.w3.org/1999/xlink}"
ALI = "{http://www.niso.org/schemas/ali/1.0/}"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# ---------- Parsing (pure functions, tested without the network) ----------


def license_from_url(url: str) -> str | None:
    """Turn a Creative Commons URL into an SPDX-style ID, e.g. 'CC-BY-NC-4.0'.

    Returns None if the URL isn't a Creative Commons license.
    """
    match = re.search(
        r"creativecommons\.org/(licenses|publicdomain)/([a-z-]+)(?:/(\d\.\d))?", url.lower()
    )
    if not match:
        return None
    kind, name, version = match.groups()
    if kind == "publicdomain":
        return "CC0-1.0" if name == "zero" else "CC-PDM-1.0"
    return f"CC-{name.upper()}" + (f"-{version}" if version else "")


def is_allowed_license(license_id: str | None) -> bool:
    """True if the license family (version stripped) is one we accept."""
    if not license_id:
        return False
    family = re.sub(r"-\d\.\d$", "", license_id)
    return family in ALLOWED_LICENSES


def extract_license(article: ET.Element) -> str | None:
    """Find the article's Creative Commons license in its <permissions> block."""
    for lic in article.iter("license"):
        candidates = [lic.get(f"{XLINK}href", "")]
        candidates += [ref.text or "" for ref in lic.iter(f"{ALI}license_ref")]
        candidates.append("".join(lic.itertext()))  # URL sometimes only appears in the text
        for text in candidates:
            license_id = license_from_url(text)
            if license_id:
                return license_id
    return None


def extract_date(article: ET.Element) -> str:
    """Return the earliest-listed publication date as YYYY-MM-DD (or YYYY-MM / YYYY)."""
    for pub_date in article.iter("pub-date"):
        year = pub_date.findtext("year")
        if not year:
            continue
        parts = [year.strip()]
        month = (pub_date.findtext("month") or "").strip()
        if month in MONTHS:
            month = str(MONTHS.index(month) + 1)
        if month.isdigit():
            parts.append(f"{int(month):02d}")
            day = (pub_date.findtext("day") or "").strip()
            if day.isdigit():
                parts.append(f"{int(day):02d}")
        return "-".join(parts)
    return "unknown"


def parse_article(article: ET.Element) -> dict[str, str | int | None]:
    """Pull out the fields we need from one <article> element."""
    pmcid = ""
    for article_id in article.iter("article-id"):
        if article_id.get("pub-id-type") == "pmcid":
            pmcid = (article_id.text or "").strip()
            break
    if pmcid and not pmcid.startswith("PMC"):
        pmcid = f"PMC{pmcid}"

    title_el = article.find("front/article-meta/title-group/article-title")
    title = " ".join("".join(title_el.itertext()).split()) if title_el is not None else ""

    body = article.find("body")
    body_chars = len("".join(body.itertext())) if body is not None else 0

    return {
        "pmcid": pmcid,
        "article_type": article.get("article-type", ""),
        "title": title,
        "date": extract_date(article),
        "license": extract_license(article),
        "body_chars": body_chars,
    }


def is_usable(info: dict) -> bool:
    """True if it's a real article, we can legally reuse it, and it has full text."""
    return (
        info["article_type"] in ALLOWED_ARTICLE_TYPES
        and is_allowed_license(info["license"])
        and info["body_chars"] >= MIN_BODY_CHARS
    )


def manifest_row(info: dict, local_path: Path) -> dict[str, str]:
    pmcid = info["pmcid"]
    return {
        "doc_id": f"pmc_{pmcid}",
        "title": info["title"] or pmcid,
        "url": f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/",
        "source": "PubMed Central",
        "date": info["date"],
        "license": info["license"],
        "local_path": local_path.relative_to(PROJECT_ROOT).as_posix(),
    }


# ---------- Network calls ----------


def ncbi_params(**params) -> dict:
    """Add the identification params NCBI asks scripts to send."""
    params["tool"] = "public-health-rag"
    if os.getenv("NCBI_EMAIL"):
        params["email"] = os.getenv("NCBI_EMAIL")
    if os.getenv("NCBI_API_KEY"):
        params["api_key"] = os.getenv("NCBI_API_KEY")
    return params


def search_pmc(session: PoliteSession, query: str, retmax: int) -> list[str]:
    """Return PMC numeric IDs for open-access articles matching `query`, most relevant first."""
    params = ncbi_params(
        db="pmc",
        term=f"({query}) AND open access[filter]",
        retmax=retmax,
        sort="relevance",
        retmode="json",
    )
    response = session.get(f"{EUTILS}/esearch.fcgi", params=params)
    return response.json()["esearchresult"]["idlist"]


def fetch_article_xml(session: PoliteSession, pmc_id: str) -> bytes:
    """Download one article's full JATS XML."""
    params = ncbi_params(db="pmc", id=pmc_id, retmode="xml")
    return session.get(f"{EUTILS}/efetch.fcgi", params=params).content


def first_article(xml_bytes: bytes) -> ET.Element | None:
    """efetch wraps articles in <pmc-articleset>; return the first <article>."""
    root = ET.fromstring(xml_bytes)
    return root if root.tag == "article" else root.find("article")


# ---------- Main ----------


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, help="stop after this many articles (for testing)")
    parser.add_argument("--per-term", type=int, default=DEFAULT_PER_TERM,
                        help=f"articles to keep per search term (default {DEFAULT_PER_TERM})")
    args = parser.parse_args(argv)

    config = load_config()
    out_dir = PROJECT_ROOT / config["paths"]["raw_data"] / "pmc"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = PROJECT_ROOT / config["paths"]["sources_manifest"]

    # 3 req/s without a key, 10 with one; stay a bit under each.
    session = PoliteSession(min_interval=0.12 if os.getenv("NCBI_API_KEY") else 0.35)

    seen: set[str] = set()
    rows: list[dict[str, str]] = []
    skipped = 0

    for name, query in SEARCH_TERMS.items():
        if args.limit and len(rows) >= args.limit:
            break
        # Ask for extra candidates, since some will fail the license/full-text check.
        ids = search_pmc(session, query, retmax=args.per_term * 4)
        kept_for_term = 0
        print(f"\n[{name}] {len(ids)} candidates")

        for pmc_id in ids:
            if kept_for_term >= args.per_term or (args.limit and len(rows) >= args.limit):
                break
            if pmc_id in seen:
                continue
            seen.add(pmc_id)

            path = out_dir / f"PMC{pmc_id}.xml"
            if path.exists():
                xml_bytes = path.read_bytes()
            else:
                try:
                    xml_bytes = fetch_article_xml(session, pmc_id)
                except Exception as err:  # keep going if one article fails
                    print(f"  ! PMC{pmc_id}: download failed ({err})")
                    continue

            article = first_article(xml_bytes)
            if article is None:
                skipped += 1
                continue
            info = parse_article(article)
            if not is_usable(info):
                skipped += 1
                print(f"  - PMC{pmc_id}: skipped (type={info['article_type']}, "
                      f"license={info['license']}, body={info['body_chars']} chars)")
                continue

            path.write_bytes(xml_bytes)
            rows.append(manifest_row(info, path))
            kept_for_term += 1
            print(f"  + {info['pmcid']} [{info['license']}] {info['title'][:70]}")

    upsert_rows(manifest_path, rows)
    print(f"\nKept {len(rows)} articles, skipped {skipped}. Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
