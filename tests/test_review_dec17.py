"""Dec 17 learning review (Wed Dec 16, 13 NBA games). MISTAKES #67 (the deep-dive sim priced bench overs at minutes
well above the players' last-10: Rotowire / last-5 minutes times a 1.20 blowout bench factor) and two news-shadow
grading fixes (grade what was known before each tip; match Rotowire's abbreviated first names)."""
import pandas as pd

from sportsedge import newsfeed as N
from sportsedge import preflight as PF


# ---- #67: a pick's assumed minutes vs his last 10 ----

def _box(player="Brayden Burries", team="MIL", minutes=(24, 26, 25, 23, 25, 26, 24, 25, 25, 25)):
    dates = pd.date_range("2026-11-20", periods=len(minutes), freq="2D").strftime("%Y-%m-%d")
    return pd.DataFrame([dict(game_date=d, team=team, player=player, min=m, starter=0) for d, m in zip(dates, minutes)])


def test_minutes_assumption_warns_on_the_dec16_bench_overs():
    """Burries reb O5.5 was priced at 33.9 minutes against 24.8 his last 10; he played 27 and had 3 rebounds."""
    msg = PF.minutes_assumption("over", 33.9, 24.8)
    assert msg and "33.9 minutes vs 24.8" in msg and "MISTAKES #67" in msg
    assert PF.minutes_assumption("over", 29.0, 22.5)                 # Eason: +6.5, 1.29x
    assert PF.minutes_assumption("over", 28.9, 24.0)                 # Smart: +4.9, 1.20x


def test_minutes_assumption_quiet_when_small_or_against_the_pick():
    assert PF.minutes_assumption("over", 33.8, 34.0) is None         # McDaniels: the sim matched his last 10
    assert PF.minutes_assumption("over", 38.0, 34.5) is None         # +3.5: under the 4-minute bar
    assert PF.minutes_assumption("over", 40.0, 35.5) is None         # +4.5 but only 1.13x: a starter's normal swing
    assert PF.minutes_assumption("under", 21.8, 10.0) is None        # LeVert's under: more minutes work against it
    assert PF.minutes_assumption("over", None, 24.8) is None         # no assumption given
    assert PF.minutes_assumption("over", 30.0, float("nan")) is None  # no history


def test_minutes_assumption_warns_unders_priced_at_too_few_minutes():
    msg = PF.minutes_assumption("under", 16.0, 24.0)
    assert msg and "toward the under" in msg


def test_minutes_checks_read_the_proj_min_column_and_the_box():
    picks = pd.DataFrame([dict(sport="nba", game="MIL @ HOU", player="Brayden Burries", stat="reb", side="over",
                               line=5.5, proj_min=33.9),
                          dict(sport="nba", game="MIL @ HOU", player="Brayden Burries", stat="pts", side="over",
                               line=13.5, proj_min=float("nan")),
                          dict(sport="nba", game="MIL @ HOU", player="Somebody Else", stat="pts", side="over",
                               line=9.5, proj_min=30.0)])
    out = PF.minutes_assumption_checks(picks, _box())
    assert list(out) == [0] and out[0][0][0] == "WARN"
    # a pick file with no proj_min column is untouched
    assert PF.minutes_assumption_checks(picks.drop(columns="proj_min"), _box()) == {}


# ---- news shadow: grade what was known before the tip ----

def _log():
    rows = [dict(ts_utc="2026-12-16T23:40Z", day="2026-12-16", source="official", team="MIN", player="Bones Hyland",
                 key=N.name_key("Bones Hyland"), status="Questionable", proj_min=None, starter=None),
            dict(ts_utc="2026-12-17T03:00Z", day="2026-12-16", source="official", team="MIN", player="Bones Hyland",
                 key=N.name_key("Bones Hyland"), status="Out", proj_min=None, starter=None),
            dict(ts_utc="2026-12-16T23:40Z", day="2026-12-16", source="minutes", team="SA", player="V. Wembanyama",
                 key=N.name_key("V. Wembanyama"), status=None, proj_min=37.0, starter=None)]
    return pd.DataFrame(rows)


def _nbox():
    return pd.DataFrame([dict(game_date="2026-12-16", team="MIN", player="Rudy Gobert", min=18, starter=True),
                         dict(game_date="2026-12-16", team="SA", player="Victor Wembanyama", min=27, starter=True),
                         dict(game_date="2026-12-15", team="SA", player="Victor Wembanyama", min=31, starter=True)])


def test_grade_with_tip_times_uses_the_last_snapshot_before_the_tip():
    """Dec 16: the day's last snapshot (01:40Z) came after 12 of 13 tips. Hyland was Questionable on every pre-tip
    report and ruled out later; graded at the last snapshot he looked like a clean 'Out'."""
    r = N.grade("2026-12-16", box=_nbox(), log=_log(), save=False, tips={"MIN": "2026-12-17T02:47Z",
                                                                          "SA": "2026-12-17T00:30Z"})
    assert r["official"] == {"Questionable": "0/1 played"} and r["pre_tip"]
    r = N.grade("2026-12-16", box=_nbox(), log=_log(), save=False)
    assert r["official"] == {"Out": "0/1 played"} and not r["pre_tip"]


def test_grade_matches_rotowire_initials_to_the_box():
    """'V. Wembanyama' (Rotowire minutes) used to be graded as 'did not play' and dropped from the minutes error."""
    r = N.grade("2026-12-16", box=_nbox(), log=_log(), save=False)
    assert r["minutes_n"] == 1 and r["minutes_mae_rotowire"] == 10.0 and r["minutes_mae_last10"] == 4.0
