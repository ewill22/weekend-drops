"""The published count is the number of albums that survived. A wrong number fails."""

from pathlib import Path

import pytest

from weekend_drops import publish, weekend_count

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "catalog.csv"
FRIDAY = ROOT / "data" / "friday_2026-06-26.csv"
EMPTY = ROOT / "data" / "empty_friday.csv"
DAY = "2026-06-26"

# The North Room, Glass Stair (digital three days ahead of the vinyl),
# Paper Lantern with a new release-group id, and Second Desk (inside the
# two-year grace). Four albums. The deluxe edition of Glass Stair is a title
# refusal, so it never reaches the edition picker.
KEPT = {"rg-north-room", "rg-glass-digital", "rg-lantern-2", "rg-late-work"}


def test_published_count_is_the_surviving_albums():
    result = weekend_count(FRIDAY, CATALOG, DAY)
    assert result["status"] == "ok"
    assert result["count"] == 4
    assert {row["release_group_id"] for row in result["rows"]} == KEPT


def test_counting_every_feed_row_is_the_wrong_number():
    """The feed has 10 rows. Publishing 10 counts bootlegs, represses, and albums already in the store."""
    result = weekend_count(FRIDAY, CATALOG, DAY)
    feed_rows = sum(1 for _ in FRIDAY.open()) - 1
    assert feed_rows == 10
    assert result["count"] != feed_rows


def test_old_repress_is_refused():
    result = weekend_count(FRIDAY, CATALOG, DAY)
    reasons = {item["release_group_id"]: item["reason"] for item in result["refused"]}
    assert reasons["rg-blue-window"] == "old_repress"


def test_already_in_catalog_matches_the_id_not_the_title():
    result = weekend_count(FRIDAY, CATALOG, DAY)
    reasons = {item["release_group_id"]: item["reason"] for item in result["refused"]}
    assert reasons["rg-lantern"] == "already_in_catalog"
    kept = {row["release_group_id"] for row in result["rows"]}
    assert "rg-lantern-2" in kept


def test_posthumous_phantom_is_refused_and_the_grace_year_is_kept():
    result = weekend_count(FRIDAY, CATALOG, DAY)
    reasons = {item["release_group_id"]: item["reason"] for item in result["refused"]}
    assert reasons["rg-phantom"] == "posthumous_phantom"
    assert "rg-late-work" in {row["release_group_id"] for row in result["rows"]}


def test_bootleg_compilation_and_deluxe_title_are_refused():
    result = weekend_count(FRIDAY, CATALOG, DAY)
    reasons = {item["release_group_id"]: item["reason"] for item in result["refused"]}
    assert reasons["rg-bootleg"] == "not_official"
    assert reasons["rg-hits"] == "excluded_kind"
    assert reasons["rg-deluxe"] == "reissue_title"


def test_empty_feed_is_a_real_zero():
    result = weekend_count(EMPTY, CATALOG, DAY)
    assert result["status"] == "ok"
    assert result["count"] == 0
    assert result["rows"] == []


def test_missing_feed_is_unknown_not_zero():
    result = weekend_count(ROOT / "data" / "no-such-file.csv", CATALOG, DAY)
    assert result["status"] == "unknown"
    assert result["count"] is None


def test_unknown_is_not_published(tmp_path):
    result = weekend_count(ROOT / "data" / "no-such-file.csv", CATALOG, DAY)
    out = tmp_path / "published.json"
    assert publish(result, out) is False
    assert not out.exists()


def test_known_count_is_published(tmp_path):
    result = weekend_count(EMPTY, CATALOG, DAY)
    out = tmp_path / "published.json"
    assert publish(result, out) is True
    assert '"count": 0' in out.read_text()
