"""Loading and checking labeled data for training.

Input CSV columns:  raw_text, category, urgency   (required)
                    ui_category                    (optional: the product's own 13 categories, e.g. Delivery, Fraud-Safety)
                    message_id, source, notes      (optional)
Same format as data/synthetic_seed_dataset.csv and the labeling guidelines.
"""

import csv
import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from app.services.text import normalize_text
from app.services.ui import UI_CATEGORIES
from app.taxonomy import Category, Urgency

REQUIRED_COLUMNS = ("raw_text", "category", "urgency")
CATEGORIES = {c.value for c in Category}
URGENCIES = {u.value for u in Urgency}


class DataError(Exception):
    """The labeled data cannot be used. The message says what to fix."""


@dataclass
class Row:
    text: str  # normalized with the same function the API uses
    category: str
    urgency: str
    source: str  # 'synthetic...' or anything else (counted as real)
    ui_category: str | None = None  # product category, when the file has one


@dataclass
class LoadStats:
    files: list[str] = field(default_factory=list)
    rows_read: int = 0
    skipped_unclear: int = 0
    duplicates_removed: int = 0
    conflicting_texts_dropped: int = 0
    conflict_examples: list[str] = field(default_factory=list)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_one(path: Path, stats: LoadStats) -> list[Row]:
    if not path.exists():
        raise DataError(f"File not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")

        rows, problems = [], []
        for line_no, record in enumerate(reader, start=2):  # line 1 is the header
            stats.rows_read += 1
            if (record.get("notes") or "").strip().lower() == "unclear":
                stats.skipped_unclear += 1
                continue
            raw = record["raw_text"] or ""
            category = (record["category"] or "").strip()
            urgency = (record["urgency"] or "").strip()
            ui_category = (record.get("ui_category") or "").strip() or None
            where = f"{path.name} line {line_no} ({record.get('message_id') or 'no id'})"
            if not raw.strip():
                problems.append(f"{where}: raw_text is empty")
            elif category not in CATEGORIES:
                problems.append(f"{where}: unknown category '{category}'")
            elif urgency not in URGENCIES:
                problems.append(f"{where}: unknown urgency '{urgency}'")
            elif ui_category is not None and ui_category not in UI_CATEGORIES:
                problems.append(f"{where}: unknown ui_category '{ui_category}'")
            else:
                rows.append(Row(normalize_text(raw), category, urgency, (record.get("source") or "unknown").strip().lower(), ui_category))
        if problems:
            shown = "\n  ".join(problems[:10])
            more = f"\n  ... and {len(problems) - 10} more" if len(problems) > 10 else ""
            raise DataError(f"{len(problems)} row(s) cannot be used:\n  {shown}{more}")
    stats.files.append(path.name)
    return rows


def load_labeled(paths: list[Path]) -> tuple[list[Row], LoadStats]:
    """Read the CSV file(s), keep one row per distinct text, and drop texts that carry
    two different labels (a labeler disagreement that needs a human decision)."""
    stats = LoadStats()
    all_rows: list[Row] = []
    for path in paths:
        all_rows.extend(_read_one(Path(path), stats))

    by_text: dict[str, list[Row]] = defaultdict(list)
    for row in all_rows:
        by_text[row.text].append(row)

    kept: list[Row] = []
    for text, group in by_text.items():
        labels = {(r.category, r.urgency) for r in group}
        ui_labels = {r.ui_category for r in group if r.ui_category}
        if len(labels) > 1 or len(ui_labels) > 1:
            stats.conflicting_texts_dropped += 1
            if len(stats.conflict_examples) < 5:
                stats.conflict_examples.append(f"'{text[:60]}' labeled {sorted(labels)}{' / ' + str(sorted(ui_labels)) if len(ui_labels) > 1 else ''}")
            continue
        stats.duplicates_removed += len(group) - 1
        first = group[0]
        if ui_labels and not first.ui_category:  # one copy had the product category, keep it
            first.ui_category = next(iter(ui_labels))
        kept.append(first)
    return kept, stats


def is_synthetic(row: Row) -> bool:
    return row.source.startswith("synthetic")
