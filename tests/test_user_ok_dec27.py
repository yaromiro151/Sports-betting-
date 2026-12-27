"""Dec 27, user OK on review decisions 1-9 (history/reviews/2026-12-26.md): what changed in code.
1 close the gap-overs shadow; 2 the official injury report as a WARN-only second source; 4b held overs whose line fell
1+; 5 the pregame NFL weight at 0; 6 a fresh absence BLOCKs an NBA pregame under."""
import json
import subprocess
import sys
from datetime import datetime, timezone

import pandas as pd

from sportsedge import learn, newsfeed, preflight as PF, staking
from tests.test_review_dec15 import INJ, NAMES, _box, _pick, _priced

L = {"model_weight": 0.10, "model_weight_nfl": 0.0, "disabled": [], "stake_mult": 1.0}


def test_nfl_pregame_weight_is_separate(monkeypatch):
    monkeypatch.setattr("sportsedge.learn.load", lambda: dict(L))
    assert staking.model_weight("nfl") == 0.0
    assert staking.model_weight("nfl", live=True) == 0.10          # live NFL keeps the shared weight
    assert staking.model_weight("nba") == staking.model_weight() == 0.10
    nfl = staking.single(0.99, -110, other=-110, sport="nfl")
    assert nfl["p_shrunk"] == 0.5 and nfl["stake"] == 0            # DK's own no-vig price, so never a stake
    assert staking.single(0.99, -110, other=-110, sport="nba")["p_shrunk"] > 0.5
    row = dict(over=-110, under=-110, model_over=0.99)
    assert PF.stake_check(row, "over", "nfl")["stake"] == 0
    assert PF.stake_check(row, "over")["edge"] > PF.stake_check(row, "over", "nfl")["edge"]


def test_weekly_learn_keeps_the_nfl_weight(monkeypatch, tmp_path):
    monkeypatch.setattr(learn, "PATH", tmp_path / "learned.json")
    learn.save(dict(L, updated="2026-12-21"))
    assert learn.review(write=False)["learned"]["model_weight_nfl"] == 0.0


def test_the_saved_settings_carry_the_nfl_weight():
    assert json.loads(learn.PATH.read_text())["model_weight_nfl"] == 0.0


def test_fresh_absence_blocks_a_pregame_under():
    res = PF.nba_checks(_pick(), _priced(), _box(star_sat_last=False), INJ, NAMES)[0][2]
    assert [lvl for lvl, m in res if m.startswith("fresh absence: Big Star")] == ["BLOCK"]


def test_official_report_disagreements():
    d = PF.official_disagrees
    assert d("Out", "Questionable") and d("Out", "Available") and not d("Out", "Out") and not d("Out", "Doubtful")
    assert d("", "Out") and d("Day-To-Day", "Out") and d("", "Questionable")
    assert not d("Questionable", "Questionable") and not d("", "Available") and not d("Day-To-Day", "Probable")


def test_official_report_only_warns():
    none = pd.DataFrame(columns=["team_name", "player", "status", "comment"])
    off = {newsfeed.name_key("Big Star"): ("Out", 1.0), newsfeed.name_key("Bench Guard"): ("Questionable", 1.0)}
    args = (_pick(), _priced(), _box(star_sat_last=False), none, NAMES)
    base, res = PF.nba_checks(*args)[0][2], PF.nba_checks(*args, official=off)[0][2]
    new = [x for x in res if x not in base]
    assert len(new) == 2 and {lvl for lvl, _ in new} == {"WARN"}
    assert any("teammate Big Star Out" in m for _, m in new) and any("Bench Guard Questionable" in m for _, m in new)


def test_official_status_takes_the_latest_snapshot_of_the_day():
    log = pd.DataFrame([
        dict(ts_utc="2026-12-26T16:40Z", day="2026-12-26", source="official", key="a", status="Questionable"),
        dict(ts_utc="2026-12-26T21:00Z", day="2026-12-26", source="official", key="a", status="Out"),
        dict(ts_utc="2026-12-26T22:00Z", day="2026-12-26", source="espn", key="a", status="Available")])
    now = datetime(2026, 12, 26, 23, 0, tzinfo=timezone.utc)
    assert newsfeed.official_status("2026-12-26", log, now) == {"a": ("Out", 2.0)}
    assert newsfeed.official_status("2026-12-27", log, now) == {}


def test_a_team_that_has_not_filed_is_a_warning_mistake77():
    log = pd.DataFrame([
        dict(ts_utc="2026-12-27T16:48Z", day="2026-12-27", source="official_unfiled", team="POR"),
        dict(ts_utc="2026-12-27T16:48Z", day="2026-12-27", source="official_unfiled", team="DET"),
        dict(ts_utc="2026-12-27T18:45Z", day="2026-12-27", source="official_unfiled", team="DET"),
        dict(ts_utc="2026-12-27T18:45Z", day="2026-12-27", source="official", team="POR")])
    assert newsfeed.unfiled("2026-12-27", log) == {"DET"} and newsfeed.unfiled("2026-12-28", log) == set()
    none = pd.DataFrame(columns=["team_name", "player", "status", "comment"])
    args = (_pick(), _priced(), _box(star_sat_last=False), none, NAMES)
    game = args[0].game.iloc[0].split(" @ ")
    new = [x for x in PF.nba_checks(*args, unfiled={game[1]})[0][2] if x not in PF.nba_checks(*args)[0][2]]
    assert [lvl for lvl, _ in new] == ["WARN"] and game[1] in new[0][1]
    assert PF.nba_checks(*args, unfiled={"ZZZ"})[0][2] == PF.nba_checks(*args)[0][2]


def test_out_with_a_questionable_comment_holds_an_over_mistake78():
    now = datetime(2026, 12, 27, 19, 0, tzinfo=timezone.utc)
    row = lambda status, comment, d="2026-12-27T15:00Z": dict(team_name="X", player="P", status=status, comment=comment, date=d)
    inj = pd.DataFrame([row("Out", "Shamet (calf) is listed as questionable for Sunday's game."),
                        row("Out", "He was listed as questionable but has been ruled out for Sunday's game."),
                        row("Out", "Listed as questionable for Wednesday's game.", "2026-12-23T15:00Z"),
                        row("Out", "Out for the season."), row("Questionable", "Listed as questionable.")])
    assert PF.may_return(inj, now).tolist() == [True, False, False, False, False]
    game = _pick().game.iloc[0].split(" @ ")
    team = _box(star_sat_last=True).query("player == 'Big Star'").team.iloc[0]
    assert team in game
    over = _pick().assign(side="over")
    star = lambda c: pd.DataFrame([dict(team_name=NAMES[team], player="Big Star", status="Out", comment=c)])
    msgs = lambda c: PF.nba_checks(over, _priced(), _box(star_sat_last=True), star(c), NAMES)[0][2]
    assert any(l == "WAIT" and "if he returns" in m for l, m in msgs("Star is listed as questionable for Sunday's game."))
    assert not any("if he returns" in m for _, m in msgs("Star has been ruled out for Sunday's game."))


def test_the_gap_overs_shadow_is_closed():
    r = subprocess.run([sys.executable, "-m", "sportsedge.shadow", "log", "2026-12-27"], capture_output=True, text=True)
    assert r.returncode == 0 and "closed 2026-12-27" in r.stdout
