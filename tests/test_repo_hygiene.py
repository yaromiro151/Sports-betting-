"""MISTAKES #33 (Dec 11): the pre-tip commit ran `git add -f data/` and committed 103 ignored data files (the game
cache `data/cache.db`, the season box scores `data/nba_box_2027.csv`, JSON pulls, undated live files, old snapshots),
and they were pushed. No secret was in them, and the next commit untracked them. `data/` is ignored on purpose: the
dated boards and live snapshots that reviews grade are force-added one at a time, by name.

These tests fail when a tracked file under data/ isn't one of those dated boards or snapshots, when one is large, or
when an env or database file is tracked anywhere. Untrack with `git rm --cached <file>` (the file stays on disk)."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# The kinds tracked before Dec 11: nba_live_<date>*.csv, priced_<date>*.csv, props_<date>*.csv and the NFL ones.
DATA_OK = re.compile(r"^data/(nba_live|nfl_live|priced|props|nfl_priced|nfl_props)_\d{4}-\d{2}-\d{2}[\w.-]*\.csv$")
NEVER = re.compile(r"(^|/)\.env($|\.)|\.(db|sqlite3?)$")
MAX_BYTES = 1_000_000          # the largest tracked board is under 200 KB


def stray_data_files(paths: list[str]) -> list[str]:
    """Tracked paths under data/ that aren't a dated board or live snapshot."""
    return [p for p in paths if p.startswith("data/") and not DATA_OK.match(p)]


def never_tracked(paths: list[str]) -> list[str]:
    return [p for p in paths if NEVER.search(p)]


def _tracked(*paths: str) -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files", "-z", *paths], cwd=ROOT, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [p for p in out.stdout.decode().split("\0") if p]


def test_the_dec11_accident_is_caught():
    committed = ["data/cache.db", "data/nba_box_2027.csv", "data/gbla_extra.json", "data/live_afterq1.csv",
                 "data/nfl_priced_wk12.csv", "data/nfl_lines_thu.json", "data/nba_live_2026-11-29_4pm_half.csv",
                 "history/consensus/nba_2026-12-11T2340.csv"]
    assert stray_data_files(committed) == ["data/cache.db", "data/nba_box_2027.csv", "data/gbla_extra.json",
                                           "data/live_afterq1.csv", "data/nfl_priced_wk12.csv",
                                           "data/nfl_lines_thu.json"]
    assert never_tracked(committed) == ["data/cache.db"]
    assert never_tracked([".env", "config/.env.local", "sportsedge/envelope.py"]) == [".env", "config/.env.local"]


def test_the_usual_tracked_kinds_pass():
    ok = ["data/priced_2026-12-11-wembyout.csv", "data/props_2026-12-11-1705.csv", "data/nba_live_2026-12-11_half.csv",
          "data/nfl_priced_2026-12-10_minne.csv", "data/nfl_props_2026-12-10.csv", "data/nfl_live_2026-12-10_tnfHalf.csv"]
    assert stray_data_files(ok) == []


def test_only_dated_boards_and_snapshots_are_tracked_under_data():
    bad = stray_data_files(_tracked("data"))
    assert not bad, f"ignored data files are tracked (MISTAKES #33), untrack with git rm --cached: {bad[:10]}"


def test_no_large_data_file_is_tracked():
    big = [p for p in _tracked("data") if (ROOT / p).is_file() and (ROOT / p).stat().st_size > MAX_BYTES]
    assert not big, f"large data files are tracked (MISTAKES #33): {big}"


def test_no_env_or_database_file_is_tracked():
    bad = never_tracked(_tracked())
    assert not bad, f"env or database files are tracked (MISTAKES #33): {bad}"
