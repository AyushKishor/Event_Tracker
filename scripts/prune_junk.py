#!/usr/bin/env python3
"""Remove junk rows from tracker.xlsx: search-result rows that are not real events (articles, calendars, sales pages,
generic summits, duplicates of a flagship that has its own page) plus rows with garbled text.

Usage: python scripts/prune_junk.py [--dry-run]
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from refresh import load_config  # noqa: E402
from tracker import extract, workbook  # noqa: E402

import yaml  # noqa: E402

H = workbook.IDX


LISTING = ("Discovery", "Seattle AI Week", "New Tech Northwest", "Luma", "Meetup", "Eventbrite")


def is_junk(row: list, cfg: dict, matchers: list) -> str:
    """'' if the row is fine, else the reason."""
    name, source = str(row[H["Name"]] or ""), str(row[H["Source"]] or "")
    if source.startswith("Legacy"):
        return ""
    if extract.MOJIBAKE_RE.search(name) or "&amp;" in name:
        return "garbled text"
    if "(search)" in source:
        return "date from a web-search snippet (re-checked against the company's own site on the next refresh)"
    if source.startswith(LISTING) or "Events Calendar" in name:
        clean = extract.clean_search_title(name)
        if not extract.search_title_ok(clean, str(row[H["Organiser/Host"]] or ""), cfg):
            return "not a real event title"
        if extract.has_keyword(clean, cfg.get("skip_words", [])):
            return "small community event"
        if extract.is_flagship_copy(clean, matchers):
            return "duplicate of a flagship with its own page"
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workbook", type=Path, default=ROOT / "tracker.xlsx")
    args = ap.parse_args()
    cfg = load_config(ROOT / "config.yaml")
    watch = yaml.safe_load((ROOT / "sources.yaml").read_text())["sources"]
    flagships = extract.flagship_matchers(watch)

    rows = workbook.load_rows(args.workbook)
    keep, drop = [], []
    for r in rows:
        why = is_junk(r, cfg, flagships)
        (drop if why else keep).append((r, why))
    for r, why in drop:
        print(f"  drop [{why}] {workbook.date_label(workbook._to_date(r[H['Date']]), None):<14} {r[H['Name']]}")
    print(f"{len(rows)} rows -> {len(keep)} kept, {len(drop)} dropped")
    if not args.dry_run:
        workbook.write(args.workbook, [r for r, _ in keep])
    return 0


if __name__ == "__main__":
    sys.exit(main())
