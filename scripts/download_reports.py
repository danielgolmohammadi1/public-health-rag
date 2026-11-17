"""Download SAMHSA and CDC public reports listed in data/report_urls.csv.

report_urls.csv is a hand-curated list
(columns: doc_id, title, url, source, date, license, method). `method` is either:
  - download: fetched from `url` and saved to data/raw/reports/<doc_id>.pdf or .html,
    depending on what the server returns.
  - manual: the site blocks scripts (e.g. library.samhsa.gov), so you download the file
    yourself from `url` and save it as data/raw/manual/<doc_id>.pdf (or .html).
    The script only checks that it's there.
Every document found on disk is recorded in data/sources.csv.

Re-running is safe: files already on disk are not downloaded again.

Usage:
  python -m scripts.download_reports --limit 5   # quick test run
  python -m scripts.download_reports             # full download
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from rag.config import PROJECT_ROOT, load_config
from scripts.manifest import upsert_rows
from scripts.net import PoliteSession

SEED_FILE = PROJECT_ROOT / "data" / "report_urls.csv"
SEED_FIELDS = ["doc_id", "title", "url", "source", "date", "license", "method"]
METHODS = {"download", "manual"}


def read_seed_file(path: str | Path) -> list[dict[str, str]]:
    """Read the curated URL list and check rows are complete, valid, and unique."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    seen: set[str] = set()
    for line_no, row in enumerate(rows, start=2):  # line 1 is the header
        missing = [field for field in SEED_FIELDS if not (row.get(field) or "").strip()]
        if missing:
            raise ValueError(f"{path}:{line_no} is missing {missing}")
        if row["method"] not in METHODS:
            raise ValueError(f"{path}:{line_no} method must be one of {sorted(METHODS)}")
        if row["doc_id"] in seen:
            raise ValueError(f"{path}:{line_no} duplicate doc_id {row['doc_id']!r}")
        seen.add(row["doc_id"])
    return rows


def file_extension(content_type: str, url: str) -> str:
    """Pick .pdf or .html from the response's Content-Type, falling back to the URL."""
    content_type = content_type.lower()
    if "pdf" in content_type:
        return ".pdf"
    if "html" in content_type:
        return ".html"
    return ".pdf" if url.lower().split("?")[0].endswith(".pdf") else ".html"


def existing_file(out_dir: Path, doc_id: str) -> Path | None:
    for ext in (".pdf", ".html"):
        path = out_dir / f"{doc_id}{ext}"
        if path.exists():
            return path
    return None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, help="stop after this many reports (for testing)")
    args = parser.parse_args(argv)

    config = load_config()
    raw_dir = PROJECT_ROOT / config["paths"]["raw_data"]
    out_dir = raw_dir / "reports"
    manual_dir = raw_dir / "manual"
    out_dir.mkdir(parents=True, exist_ok=True)
    manual_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = PROJECT_ROOT / config["paths"]["sources_manifest"]

    seeds = read_seed_file(SEED_FILE)
    if args.limit:
        seeds = seeds[: args.limit]

    session = PoliteSession(min_interval=1.0)  # government sites: one request per second
    rows: list[dict[str, str]] = []
    failed: list[str] = []
    missing_manual: list[dict[str, str]] = []

    for seed in seeds:
        if seed["method"] == "manual":
            path = existing_file(manual_dir, seed["doc_id"])
            if path is None:
                missing_manual.append(seed)
                print(f"  ? {seed['doc_id']}: waiting for manual download")
                continue
            print(f"  = {seed['doc_id']} (manual file found)")
        elif (path := existing_file(out_dir, seed["doc_id"])) is None:
            try:
                response = session.get(seed["url"])
            except Exception as err:  # keep going if one report fails
                print(f"  ! {seed['doc_id']}: download failed ({err})")
                failed.append(seed["doc_id"])
                continue
            ext = file_extension(response.headers.get("Content-Type", ""), seed["url"])
            path = out_dir / f"{seed['doc_id']}{ext}"
            path.write_bytes(response.content)
            print(f"  + {seed['doc_id']} ({len(response.content) // 1024} KB)")
        else:
            print(f"  = {seed['doc_id']} (already downloaded)")

        row = {field: seed[field] for field in SEED_FIELDS if field != "method"}
        row["local_path"] = path.relative_to(PROJECT_ROOT).as_posix()
        rows.append(row)

    upsert_rows(manifest_path, rows)
    print(f"\nSaved {len(rows)} reports, {len(failed)} failed. Manifest: {manifest_path}")
    if failed:
        print("Failed:", ", ".join(failed))
    for seed in missing_manual:
        target = (manual_dir / f"{seed['doc_id']}.pdf").relative_to(PROJECT_ROOT)
        print(f"\nManual download needed: {seed['title']}\n  from: {seed['url']}\n"
              f"  save as: {target}\n  then re-run this script.")


if __name__ == "__main__":
    main()
