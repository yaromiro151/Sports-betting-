"""Dec 11 learning review (night of Dec 10): MISTAKES #28 (the foul WARN said the live minutes ignore fouls when a
starter's are already cut), #29 (NFL live history read in row order, not week order: Cody White on LV) and #30 (NFL
live picks gated on pregame lines through `preflight --csv`, which also replaced the day's pre-game record)."""
import pandas as pd

from sportsedge import live as L
from sportsedge import nfllive
from sportsedge import preflight as PF

NAMES = {"LAL": "Los Angeles Lakers", "UTAH": "Utah Jazz"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])


# ---- #28: tonight's starter flag in the snapshot, and a foul WARN that says whether the minutes are already cut ----

def _season():
    rows = []
    for d in range(1, 11):
        # a season role player (under 80% starts) who starts tonight, like LaRavia, and a true bench big
        rows.append(dict(player="Wing Starter", game_date=f"2026-11-{d:02d}", min=24.0, reb=4.5, pts=8.0, ast=2.0,
                         starter=int(d > 6), **{"3pm": 1}))
        rows.append(dict(player="Bench Big", game_date=f"2026-11-{d:02d}", min=18.0, reb=5.0, pts=6.0, ast=1.0,
                         starter=0, **{"3pm": 0}))
    return pd.DataFrame(rows)


def _now(fouls=3.0):
    z = dict(team="LAL", min=9.0, pts=2.0, reb=3.0, ast=1.0, **{"3pm": 0}, fouls=fouls)
    return pd.DataFrame([dict(z, player="Wing Starter", starter=1), dict(z, player="Bench Big", starter=0)])


GAME = dict(away="UTAH", home="LAL", away_score=51, home_score=55, played=21.3, lead=4, leader="LAL",
            detail="2:40 - 2nd", period=2)
BOARD = pd.DataFrame([dict(player="Wing Starter", stat="reb", line=4.5, over=-140, under=110),
                      dict(player="Bench Big", stat="reb", line=4.5, over=-140, under=110)])


def test_snapshot_has_tonights_starter_not_just_the_season_role():
    out = L.price_live(BOARD, _now(), _season(), GAME).set_index("player")
    assert out.loc["Wing Starter", "role"]                 # the season read says role player ...
    assert out.loc["Wing Starter", "starter"] == 1         # ... but he started tonight, and `project` cut his minutes
    assert out.loc["Bench Big", "starter"] == 0
    cut = out.loc["Wing Starter", "mins_left"]
    uncut = L.price_live(BOARD, _now(fouls=1.0), _season(), GAME).set_index("player").loc["Wing Starter", "mins_left"]
    assert abs(cut - round(L.FOUL_HALF_CUT * uncut, 1)) <= 0.11


def test_foul_note_says_whether_the_minutes_already_carry_the_cut():
    base = dict(pf=3.0, period=2, mins_left=14.5)
    starter = PF.foul_note({**base, "starter": 1})
    assert "already include the 0.89x first-half foul cut" in starter and "don't cut them again" in starter
    assert "ignore" not in starter
    bench = PF.foul_note({**base, "starter": 0})
    assert "no foul cut (bench tonight)" in bench and "0.90x" in bench and "69 games" in bench
    unknown = PF.foul_note(base)                            # snapshots before Dec 11 have no starter column
    assert "check the live box" in unknown
    five = PF.foul_note(dict(pf=5.0, period=4, mins_left=5.0, starter=0))
    assert "0.83x five-foul cut" in five


def test_live_gate_quotes_the_right_foul_note():
    snap = L.price_live(BOARD, _now(), _season(), GAME)
    snap["team_lead"] = 4.0
    pre = pd.DataFrame([dict(player="Wing Starter", stat="reb", line=4.5, over=-130, under=100, mu=4.5, season=4.5,
                             model_over=0.5, rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)])
    box = _season().assign(team="LAL")
    pick = pd.DataFrame([dict(source="extra", sport="nba", game="UTAH @ LAL", player="Wing Starter", stat="reb",
                              side="over", line=4.5)])
    msgs = [m for _, m in PF.nba_checks(pick, pre, box, NO_INJ, NAMES, live=snap)[0][2]]
    foul = [m for m in msgs if m.startswith("foul trouble")]
    assert foul and "already include" in foul[0]


# ---- #29: NFL live history in week order ----

def _nfl_season():
    z = dict(pos="WR", attempts=0, completions=0, pass_yds=0, ints=0, pass_tds=0, carries=0, rush_yds=0, tds=0)
    rows = [dict(z, player="Traded Wr", team="LV", opp="X", week=wk, targets=2, rec=1, rec_yds=10) for wk in range(1, 8)]
    rows += [dict(z, player="Traded Wr", team="MIN", opp="X", week=wk, targets=5, rec=3, rec_yds=40) for wk in (10, 11, 13)]
    # zero games filled from snap counts are appended AFTER the nflverse rows (`nflprops.fill_zero_games`)
    rows += [dict(z, player="Traded Wr", team="LV", opp="X", week=wk, targets=0, rec=0, rec_yds=0) for wk in (8, 9)]
    rows += [dict(z, player="Min Qb", pos="QB", team="MIN", opp="X", week=wk, attempts=35, completions=22, pass_yds=240,
                  targets=0, rec=0, rec_yds=0) for wk in (10, 11, 13)]
    return pd.DataFrame(rows)


def test_nfl_live_reads_history_in_week_order():
    """Cody White (LV -> MIN in week 13) came out on LV at TNF halftime, and the 'last 3 games' were the appended
    zero weeks: Tai Felton's recent rec_yds read 8 a game instead of 18."""
    now = pd.DataFrame([dict(player="Min Qb", team="MIN", attempts=18, completions=11, pass_yds=120, pass_tds=0, ints=0,
                             carries=0, rush_yds=0, rec=0, rec_yds=0, targets=0, tds=0)])
    board = pd.DataFrame([dict(player="Traded Wr", stat="rec_yds", line=10.5, over=-115, under=-115)])
    game = dict(home="NE", away="MIN", home_score=3.0, away_score=0.0, played=30.0, detail="Halftime")
    out = nfllive.price(board, now, _nfl_season(), game).iloc[0]
    assert out.team == "MIN"
    # season mean 190/12 = 15.8, last 3 weeks (10, 11, 13) = 40: per game 25.5; half the game left, half weight
    # on tonight's pace (0 so far) -> 6.4. In row order the last 3 were weeks 13, 8, 9 (13.3 a game) -> 3.7
    assert abs(out.exp_left - 6.4) < 0.11


# ---- #30: NFL live picks judged on the live row; extra-pick runs keep the day's record ----

def _nfl_board():
    return pd.DataFrame([dict(player="Traded Wr", stat="rec", line=2.5, over=150, under=-195, mu=1.4, season=1.0,
                              model_over=0.32, rule_ok=False, note="low volume", mkt_ok_o=True, mkt_ok_u=True)])


def _nfl_snap(**kw):
    r = dict(player="Traded Wr", team="MIN", stat="rec", line=4.5, over=145, under=-195, now=3.0, need=2.0,
             exp_left=1.9, model_over=0.55, edge_over=0.141, edge_under=-0.211, stale=False, qb_change=False, note="")
    r.update(kw)
    return pd.DataFrame([r])


def _nfl_pick(line=4.5, source="extra"):
    return pd.DataFrame([dict(source=source, sport="nfl", game="MIN @ NE", player="Traded Wr", stat="rec",
                              side="over", line=line)])


def _nfl_msgs(live, pick=None):
    res = PF.nfl_checks(pick if pick is not None else _nfl_pick(), _nfl_board(), _nfl_season(), NO_INJ, set(),
                        zero_filled=True, live=live)
    return res[0][2]


def test_nfl_live_pick_is_judged_on_the_live_row_with_pregame_reads_labelled():
    msgs = _nfl_msgs(_nfl_snap())
    text = [m for _, m in msgs]
    assert any(m.startswith("live edge +14.2% at live DK +145") for m in text)
    # the pregame reads stay (nothing loosened) but say they are pregame: the TNF run quoted "model 1.4 vs line 2.5"
    assert ("BLOCK", "pregame rule: low volume") in msgs
    assert any(lvl == "BLOCK" and m.startswith("pregame model 1.4 vs line 2.5") for lvl, m in msgs)
    # without a snapshot (pregame picks), the old wording
    old = [m for _, m in _nfl_msgs(None)]
    assert "rule: low volume" in old and not any("live edge" in m for m in old)


def test_nfl_live_pick_missing_moved_stale_or_qb_change_blocks():
    assert any("not in the live snapshot" in m for _, m in _nfl_msgs(_nfl_snap(player="Someone Else")))
    assert any("live line is 4.5, not 5.5" in m for _, m in _nfl_msgs(_nfl_snap(), _nfl_pick(line=5.5)))
    assert any(lvl == "BLOCK" and "stale" in m for lvl, m in _nfl_msgs(_nfl_snap(stale=True)))
    qb = _nfl_msgs(_nfl_snap(stale=True, qb_change=True, note="QB change: Backup for Starter"))
    assert any(lvl == "BLOCK" and "QB change: Backup for Starter" in m for lvl, m in qb)
    # the day's own pregame picks are not live picks even with a snapshot passed
    assert not any("live" in m for _, m in _nfl_msgs(_nfl_snap(), _nfl_pick(source="mine")))


def test_extra_and_live_runs_never_write_the_days_record():
    assert PF.out_path("2026-12-10", today="2026-12-10").name == "2026-12-10.csv"
    assert PF.out_path("2026-12-10", today="2026-12-10", extra_csv="x/2026-12-10-tnf-half-picks.csv").name == \
        "2026-12-10-extra-2026-12-10-tnf-half-picks.csv"
    assert PF.out_path("2026-12-10", today="2026-12-11", extra_csv="a.csv").name == "2026-12-10-rerun-extra-a.csv"
    assert PF.out_path("2026-12-10", today="2026-12-10", extra_csv="a.csv",
                       live_csv="data/nfl_live_2026-12-10_tnfHalf.csv").name == \
        "2026-12-10-live-nfl_live_2026-12-10_tnfHalf.csv"


import pytest as _pytest


@_pytest.fixture(autouse=True)
def _pre_blend_minutes(monkeypatch):
    """These tests cover the minutes rules from before the Dec 11 halftime blend (user OK Dec 11)."""
    from sportsedge import live as _live
    monkeypatch.setattr(_live, "HT_MINUTES_BLEND", False)
