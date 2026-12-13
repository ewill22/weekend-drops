"""Which albums are new on a Friday.

Fake-data stand-in for the Guapa record-store weekend check.
No network. No live catalog. See README.md for the grain.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

REPRESS_WINDOW_DAYS = 10
POSTHUMOUS_GRACE_YEARS = 2
EXCLUDED_KINDS = {"compilation", "live", "demo", "remix", "dj-mix"}
REISSUE_TITLE = re.compile(r"\b(deluxe|remaster|anniversary)\b", re.IGNORECASE)
REMIX_TITLE = re.compile(r"\b(remixes|remixed)\b", re.IGNORECASE)


def plain_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (title or "").lower())


def is_old_repress(first_release_date: str, friday: str, max_age_days: int = REPRESS_WINDOW_DAYS) -> bool:
    """True when this Friday's pressing is a repress of an album that already debuted."""
    if not first_release_date:
        return False
    try:
        first_year = int(str(first_release_date)[:4])
        friday_year = int(str(friday)[:4])
    except (ValueError, TypeError):
        return False
    if len(str(first_release_date)) >= 10 and len(str(friday)) >= 10:
        try:
            first = datetime.strptime(str(first_release_date)[:10], "%Y-%m-%d").date()
            target = datetime.strptime(str(friday)[:10], "%Y-%m-%d").date()
            return (target - first).days > max_age_days
        except ValueError:
            pass
    return first_year < friday_year


def is_posthumous_phantom(ended_year: str, friday: str) -> bool:
    """True when the artist's project ended more than two years before this Friday."""
    if not ended_year:
        return False
    try:
        return int(str(friday)[:4]) > int(ended_year) + POSTHUMOUS_GRACE_YEARS
    except (ValueError, TypeError):
        return False


def refusal(row: dict, friday: str, catalog_ids: set[str]) -> str | None:
    """Why this row is not a new album, or None when it is."""
    status = (row.get("status") or "").strip().lower()
    if status != "official":
        return "not_official"
    kind = (row.get("kind") or "").strip().lower()
    if kind in EXCLUDED_KINDS:
        return "excluded_kind"
    title = row.get("title") or ""
    if REMIX_TITLE.search(title):
        return "remix_title"
    if REISSUE_TITLE.search(title):
        return "reissue_title"
    group_id = (row.get("release_group_id") or "").strip()
    if not group_id:
        return "missing_id"
    if group_id in catalog_ids:
        return "already_in_catalog"
    if is_old_repress(row.get("first_release_date") or "", friday):
        return "old_repress"
    if is_posthumous_phantom(row.get("ended_year") or "", friday):
        return "posthumous_phantom"
    return None


def _keep_standard_edition(rows: list[dict]) -> list[dict]:
    """Same artist and same plain title on one Friday: keep the fewer-track edition."""
    chosen: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = ((row.get("artist_id") or "").strip(), plain_title(row.get("title") or ""))
        current = chosen.get(key)
        if current is None or _tracks(row) < _tracks(current):
            chosen[key] = row
    return list(chosen.values())


def _tracks(row: dict) -> int:
    try:
        return int(row.get("tracks") or 0)
    except (ValueError, TypeError):
        return 0


def _read_csv(path: Path) -> tuple[str, list[dict]]:
    """Return ('ok', rows) or ('unknown', []). A missing or unreadable file is unknown."""
    if not path.is_file():
        return "unknown", []
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            return "ok", list(csv.DictReader(handle))
    except OSError:
        return "unknown", []


def weekend_count(feed_path: Path, catalog_path: Path, friday: str) -> dict:
    """The number of albums that are new on `friday`.

    status 'ok' means both files were read. count is then the number of surviving
    rows, and zero is a real zero. status 'unknown' means a file could not be
    read. count is null. Nothing should be published.
    """
    feed_status, feed = _read_csv(Path(feed_path))
    catalog_status, catalog = _read_csv(Path(catalog_path))
    if feed_status != "ok" or catalog_status != "ok":
        return {"friday": friday, "status": "unknown", "count": None, "rows": [], "refused": []}

    catalog_ids = {
        (row.get("release_group_id") or "").strip()
        for row in catalog
        if (row.get("release_group_id") or "").strip()
    }
    kept = []
    refused = []
    for row in feed:
        reason = refusal(row, friday, catalog_ids)
        if reason:
            refused.append({
                "release_group_id": row.get("release_group_id"),
                "artist_name": row.get("artist_name"),
                "title": row.get("title"),
                "reason": reason,
            })
        else:
            kept.append(row)
    rows = _keep_standard_edition(kept)
    return {
        "friday": friday,
        "status": "ok",
        "count": len(rows),
        "rows": rows,
        "refused": refused,
    }


def publish(result: dict, out_path: Path) -> bool:
    """Write the Friday file only when the count is known. A guard, not a prompt."""
    if result.get("status") != "ok" or result.get("count") is None:
        return False
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return True


REASONS = {
    "not_official": "bootleg or promo, not an official release",
    "excluded_kind": "compilation, live album, demo, or remix",
    "remix_title": "the title says it is a remix album",
    "reissue_title": "the title says deluxe, remaster, or anniversary",
    "missing_id": "no release-group id",
    "already_in_catalog": "this release-group id is already in the store",
    "old_repress": "first released more than 10 days before this Friday",
    "posthumous_phantom": "the artist ended more than 2 years before this Friday",
}


def report(result: dict) -> str:
    """Plain-language account of one Friday. This is what the repo shows."""
    lines = [f"Friday {result['friday']}", f"status: {result['status']}"]
    if result["status"] != "ok":
        lines.append("count: unknown")
        lines.append("Nothing is published. A missing file is not a count of zero.")
        return "\n".join(lines)
    lines.append(f"count: {result['count']}")
    lines.append("")
    lines.append("New this Friday")
    if not result["rows"]:
        lines.append("  (none)")
    for row in result["rows"]:
        lines.append(f"  {row.get('artist_name')} — {row.get('title')}")
    lines.append("")
    lines.append("Refused")
    if not result["refused"]:
        lines.append("  (none)")
    for item in result["refused"]:
        why = REASONS.get(item["reason"], item["reason"])
        lines.append(f"  {item.get('artist_name')} — {item.get('title')}: {why}")
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parent
    friday = "2026-06-26"
    result = weekend_count(root / "data" / "friday_2026-06-26.csv", root / "data" / "catalog.csv", friday)
    print(report(result))
    print()
    missing = weekend_count(root / "data" / "no-such-file.csv", root / "data" / "catalog.csv", friday)
    print(report(missing))


if __name__ == "__main__":
    main()
