"""Read and update data/sources.csv, the list of every document in the corpus.

Each row describes one downloaded document. `doc_id` is the primary key: it is stable across
re-downloads and is later stored on every chunk, so answers and eval results can point back
to the exact source document.
"""

from __future__ import annotations

import csv
from pathlib import Path

FIELDS = ["doc_id", "title", "url", "source", "date", "license", "local_path"]


def read_manifest(path: str | Path) -> list[dict[str, str]]:
    """Return all rows of the manifest, or an empty list if it doesn't exist yet."""
    path = Path(path)
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def upsert_rows(path: str | Path, new_rows: list[dict[str, str]]) -> None:
    """Add rows to the manifest, replacing any existing row with the same doc_id.

    Rows are written sorted by doc_id so the file diffs cleanly in git.
    """
    for row in new_rows:
        missing = [field for field in FIELDS if not row.get(field)]
        if missing:
            raise ValueError(f"Row {row.get('doc_id')!r} is missing fields: {missing}")

    rows_by_id = {row["doc_id"]: row for row in read_manifest(path)}
    for row in new_rows:
        rows_by_id[row["doc_id"]] = {field: row[field] for field in FIELDS}

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows_by_id[doc_id] for doc_id in sorted(rows_by_id))
