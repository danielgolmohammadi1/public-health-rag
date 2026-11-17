"""Milestone 2 tests: parsing and manifest logic for the download scripts.

These use small saved fixtures, so they never touch the network.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from rag.config import PROJECT_ROOT
from scripts.download_pmc import (
    extract_date,
    first_article,
    is_allowed_license,
    is_usable,
    license_from_url,
    manifest_row,
    parse_article,
)
from scripts.download_reports import file_extension, read_seed_file
from scripts.manifest import FIELDS, read_manifest, upsert_rows

FIXTURE = Path(__file__).parent / "fixtures" / "pmc_article.xml"


def load_fixture(body_text: str = "word " * 1000) -> ET.Element:
    xml = FIXTURE.read_text().replace("BODY_PLACEHOLDER", body_text)
    return first_article(xml.encode())


# ---------- PMC parsing ----------


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://creativecommons.org/licenses/by/4.0/", "CC-BY-4.0"),
        ("http://creativecommons.org/licenses/by-nc/3.0/", "CC-BY-NC-3.0"),
        ("https://creativecommons.org/licenses/by-nc-nd/4.0/", "CC-BY-NC-ND-4.0"),
        ("https://creativecommons.org/publicdomain/zero/1.0/", "CC0-1.0"),
        ("https://example.com/terms", None),
    ],
)
def test_license_from_url(url, expected):
    assert license_from_url(url) == expected


@pytest.mark.parametrize(
    "license_id, allowed",
    [
        ("CC-BY-4.0", True),
        ("CC-BY-NC-4.0", True),
        ("CC0-1.0", True),
        ("CC-BY-NC-ND-4.0", False),
        ("CC-BY-SA-4.0", False),
        (None, False),
    ],
)
def test_is_allowed_license(license_id, allowed):
    assert is_allowed_license(license_id) is allowed


def test_parse_article_reads_metadata():
    info = parse_article(load_fixture())
    assert info["pmcid"] == "PMC1234567"
    assert info["title"] == "Retention in buprenorphine treatment: a cohort study"
    assert info["date"] == "2023-03-05"
    assert info["license"] == "CC-BY-4.0"
    assert is_usable(info)


def test_license_found_in_text_when_no_href():
    article = load_fixture()
    lic = next(article.iter("license"))
    lic.attrib.clear()
    for ref in list(lic):
        if ref.tag.endswith("license_ref"):
            lic.remove(ref)
    lic.find("license-p").text = "See https://creativecommons.org/licenses/by-nc/4.0/ for terms."
    assert parse_article(article)["license"] == "CC-BY-NC-4.0"


def test_conference_abstract_is_not_usable():
    article = load_fixture()
    article.set("article-type", "abstract")
    assert not is_usable(parse_article(article))


def test_abstract_only_article_is_not_usable():
    info = parse_article(load_fixture(body_text="too short"))
    assert not is_usable(info)


def test_extract_date_handles_month_names_and_missing_day():
    article = ET.fromstring(
        "<article><pub-date><month>Sep</month><year>2021</year></pub-date></article>"
    )
    assert extract_date(article) == "2021-09"


def test_manifest_row_has_every_field():
    info = parse_article(load_fixture())
    path = PROJECT_ROOT / "data" / "raw" / "pmc" / "PMC1234567.xml"
    row = manifest_row(info, path)
    assert set(row) == set(FIELDS)
    assert row["doc_id"] == "pmc_PMC1234567"
    assert row["local_path"] == "data/raw/pmc/PMC1234567.xml"


# ---------- Reports ----------


def test_file_extension():
    assert file_extension("application/pdf", "https://x.gov/a") == ".pdf"
    assert file_extension("text/html; charset=utf-8", "https://x.gov/a.pdf") == ".html"
    assert file_extension("", "https://x.gov/report.PDF") == ".pdf"


def test_read_seed_file_rejects_duplicates(tmp_path):
    seed = tmp_path / "seeds.csv"
    seed.write_text(
        "doc_id,title,url,source,date,license,method\n"
        "a,T,https://x.gov/a,CDC,2020,Public domain,download\n"
        "a,T,https://x.gov/b,CDC,2020,Public domain,download\n"
    )
    with pytest.raises(ValueError, match="duplicate"):
        read_seed_file(seed)


def test_read_seed_file_rejects_unknown_method(tmp_path):
    seed = tmp_path / "seeds.csv"
    seed.write_text(
        "doc_id,title,url,source,date,license,method\n"
        "a,T,https://x.gov/a,CDC,2020,Public domain,scrape\n"
    )
    with pytest.raises(ValueError, match="method"):
        read_seed_file(seed)


def test_real_seed_file_is_valid():
    rows = read_seed_file(PROJECT_ROOT / "data" / "report_urls.csv")
    assert len(rows) >= 10
    assert all(row["url"].startswith("https://") for row in rows)
    assert any(row["method"] == "manual" for row in rows)


# ---------- Manifest ----------


def make_row(doc_id: str, title: str = "Title") -> dict[str, str]:
    return {
        "doc_id": doc_id, "title": title, "url": "https://x", "source": "S",
        "date": "2024", "license": "CC-BY-4.0", "local_path": f"data/raw/{doc_id}",
    }


def test_upsert_adds_replaces_and_sorts(tmp_path):
    path = tmp_path / "sources.csv"
    upsert_rows(path, [make_row("b"), make_row("a")])
    upsert_rows(path, [make_row("a", title="New title"), make_row("c")])

    rows = read_manifest(path)
    assert [row["doc_id"] for row in rows] == ["a", "b", "c"]
    assert rows[0]["title"] == "New title"


def test_upsert_rejects_incomplete_rows(tmp_path):
    row = make_row("a")
    row["license"] = ""
    with pytest.raises(ValueError, match="license"):
        upsert_rows(tmp_path / "sources.csv", [row])


def test_read_manifest_missing_file_returns_empty(tmp_path):
    assert read_manifest(tmp_path / "nope.csv") == []
