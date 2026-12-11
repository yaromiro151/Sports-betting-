"""Dec 9 learning review (night of Dec 8): live picks priced from the live snapshot (MISTAKES #20), foul trouble,
and the cold-run threes bar at 0.7x."""
import pandas as pd

from sportsedge import live as L
from sportsedge import preflight as PF
from sportsedge import props as P

NAMES = {"MEM": "Memphis Grizzlies", "SA": "San Antonio Spurs"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])


def _box():
    rows = []
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    for d in dates:
        rows.append(dict(game_date=d, team="MEM", player="Wing Scorer", min=28, pts=11, reb=3, ast=2, starter=1))
        rows.append(dict(game_date=d, team="MEM", player="Big Center", min=26, pts=10, reb=9, ast=2, starter=1))
    return pd.DataFrame(rows)


def _pregame(player="Wing Scorer", stat="pts", line=11.5, over=-126, under=-104, model_over=0.535, rule_ok=False):
    """The pregame board row (DK's pregame prices and the pregame model): what the Dec 8 live gate run quoted."""
    return pd.DataFrame([dict(player=player, stat=stat, line=line, over=over, under=under, mu=11.0, season=11.0,
                              model_over=model_over, rule_ok=rule_ok, rule_note="role player" if not rule_ok else "",
                              mkt_ok_o=False, mkt_ok_u=True)])


def _snap(player="Wing Scorer", stat="pts", line=11.5, over=-105, under=-125, model_over=0.678, stale=False,
          pf=0.0, period=2, mins_left=13.9):
    """The live snapshot row (live DK prices and the calibrated live model), as `sportsedge live` writes it."""
    return pd.DataFrame([dict(stale=stale, game="SA @ MEM (Halftime, 62-49)", player=player, team="MEM", stat=stat,
                              line=line, over=over, under=under, now=7.0, mins=12.0, mins_left=mins_left, need=5.0,
                              exp_left=6.2, model_over=model_over, edge_over=0.166, edge_under=-0.233, rule10=False,
                              role=False, heat=1.0, hot=False, pf=pf, period=period)])


def _pick(player="Wing Scorer", stat="pts", side="over", line=11.5, source="extra"):
    return pd.DataFrame([dict(source=source, sport="nba", game="SA @ MEM", player=player, stat=stat, side=side,
                              line=line)])


def _msgs(res):
    return [(lvl, m) for lvl, m in res[0][2]]


def _verdict(res):
    return max((lvl for lvl, _ in res[0][2]), key=PF.RANK.get, default="PASS")


def test_live_pick_is_priced_from_the_live_snapshot_not_the_pregame_board():
    """MISTAKES #20, Wells O11.5 pts at SA @ MEM halftime: the gate quoted DK -126 (pregame); the live price was -105."""
    old = _msgs(PF.nba_checks(_pick(), _pregame(), _box(), NO_INJ, NAMES))
    assert any("-126" in m for _, m in old)                      # without a snapshot: the pregame path, as before
    new = _msgs(PF.nba_checks(_pick(), _pregame(), _box(), NO_INJ, NAMES, live=_snap()))
    assert not any("-126" in m for _, m in new)
    assert any("live DK -105" in m and "+16.6%" in m for _, m in new)
    # nothing is loosened: the pregame market and rule BLOCKs stay, labelled as pregame reads
    assert any(lvl == "BLOCK" and m.startswith("pregame market check") for lvl, m in new)
    assert any(lvl == "BLOCK" and m.startswith("pregame rule: role player") for lvl, m in new)


def test_live_edge_under_the_live_minimum_blocks():
    lr = _snap(model_over=0.55)                                  # +3.8% at -105: a pregame-sized edge, not live
    res = PF.nba_checks(_pick(), _pregame(rule_ok=True).assign(mkt_ok_o=True), _box(), NO_INJ, NAMES, live=lr)
    assert _verdict(res) == "BLOCK"
    assert any("under the 10% live minimum" in m and "live DK -105" in m for _, m in _msgs(res))
    # the under side reads the live under price (-125) and 1 - model
    res = PF.nba_checks(_pick(side="under"), _pregame(rule_ok=True).assign(mkt_ok_o=True), _box(), NO_INJ, NAMES,
                        live=lr)
    assert any("live DK -125" in m for _, m in _msgs(res))


def test_live_pick_missing_stale_or_on_another_line_blocks():
    good = dict(rule_ok=True)
    res = PF.nba_checks(_pick(player="Big Center"), _pregame(**good), _box(), NO_INJ, NAMES, live=_snap())
    assert any("not in the live snapshot" in m for _, m in _msgs(res))
    res = PF.nba_checks(_pick(), _pregame(**good), _box(), NO_INJ, NAMES, live=_snap(stale=True))
    assert any(lvl == "BLOCK" and "stale" in m for lvl, m in _msgs(res))
    res = PF.nba_checks(_pick(line=12.5), _pregame(**good), _box(), NO_INJ, NAMES, live=_snap())
    assert any(lvl == "BLOCK" and "live line is 11.5, not 12.5" in m for lvl, m in _msgs(res))
    # the day's own picks ("mine") are pregame picks even when a snapshot is passed
    res = PF.nba_checks(_pick(source="mine"), _pregame(), _box(), NO_INJ, NAMES, live=_snap())
    assert not any("live" in m for _, m in _msgs(res))


def test_foul_trouble_rule_and_warn():
    """Edey: 3 fouls in 6 first-half minutes; the live model gave him 12.8 more minutes and nothing flagged it."""
    assert PF.foul_trouble(3, 2) and PF.foul_trouble(4, 1) and PF.foul_trouble(5, 4)
    assert not PF.foul_trouble(2, 2) and not PF.foul_trouble(4, 3)     # 4 entering the 4th: no effect (167 games)
    assert not PF.foul_trouble(float("nan"), 2) and not PF.foul_trouble(3, float("nan"))
    edey = _snap(player="Big Center", stat="reb", line=6.5, over=-115, under=-115, model_over=0.782, pf=3.0,
                 mins_left=12.8)
    pre = _pregame(player="Big Center", stat="reb", line=6.5, over=100, under=-130, model_over=0.443)
    res = PF.nba_checks(_pick(player="Big Center", stat="reb", line=6.5), pre, _box(), NO_INJ, NAMES, live=edey)
    assert any(lvl == "WARN" and "foul trouble: 3 fouls by period 2" in m and "12.8" in m for lvl, m in _msgs(res))
    # fewer minutes help an under: no foul WARN on that side
    res = PF.nba_checks(_pick(player="Big Center", stat="reb", side="under", line=6.5), pre, _box(), NO_INJ, NAMES,
                        live=edey)
    assert not any("foul trouble" in m for _, m in _msgs(res))
    # old snapshots have no pf/period columns: skipped, not an error
    res = PF.nba_checks(_pick(player="Big Center", stat="reb", line=6.5), pre, _box(), NO_INJ, NAMES,
                        live=edey.drop(columns=["pf", "period"]))
    assert not any("foul trouble" in m for _, m in _msgs(res))


def _shooter(l5_makes):
    """15 games: 2.0 threes a game on 6 attempts, then the last 5 at `l5_makes` on the same attempts."""
    rows = []
    for i, d in enumerate(pd.date_range("2026-11-01", periods=15, freq="2D").strftime("%Y-%m-%d")):
        rows.append({"game_date": d, "team": "BOS", "player": "Wing", "min": 35, "3pm": l5_makes if i >= 10 else 2,
                     "tpa": 6, "pts": 20, "starter": 1})
    return pd.DataFrame(rows)


def test_cold_threes_bar_is_0_7():
    """Tatum (Dec 8): makes 0.61x the season over his last 5 on 0.81x attempts, under the old 0.6 bar; he made 7.
    Makes at 0.6-0.7x came in 13% above the attempts model (70 player-games)."""
    assert PF.COLD_THREES == 0.7
    g = _shooter(1.2)            # season 1.73, last 5 1.2 = 0.69x
    assert g["3pm"].tail(5).mean() / g["3pm"].mean() > 0.6
    assert PF.cold_threes(g) is not None
    assert PF.cold_threes(_shooter(1.6)) is None      # 0.86x: not cold


def test_live_box_carries_fouls_and_the_snapshot_shows_them():
    keys = ["minutes", "points", "fieldGoalsMade-fieldGoalsAttempted", "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
            "freeThrowsMade-freeThrowsAttempted", "offensiveRebounds", "rebounds", "assists", "turnovers", "fouls"]
    data = {"boxscore": {"players": [
        {"team": {"abbreviation": "MEM"}, "statistics": [{"keys": keys, "athletes": [
            {"athlete": {"displayName": "Big Center", "id": "1"}, "starter": True,
             "stats": ["6", "3", "1-3", "0-0", "1-2", "2", "4", "0", "2", "3"]}]}]},
        {"team": {"abbreviation": "SA"}, "statistics": [{"keys": keys, "athletes": []}]}]}}
    game = dict(game_id="x", game_date="", home="MEM")
    assert "fouls" not in P._parse_box(game, data)[0]                 # the season cache is unchanged
    row = P._parse_box(game, data, fouls=True)[0]
    assert row["fouls"] == 3.0 and row["reb"] == 4.0
    season = pd.DataFrame([dict(player="Big Center", game_date=f"2026-11-{d:02d}", min=26.0, reb=9.0, pts=10.0,
                                ast=2.0, starter=1, **{"3pm": 0}) for d in range(1, 11)])
    board = pd.DataFrame([dict(player="Big Center", stat="reb", line=6.5, over=-115, under=-115)])
    g = dict(away="SA", home="MEM", away_score=62, home_score=49, played=24.0, lead=13, leader="SA",
             detail="Halftime", period=2)
    out = L.price_live(board, pd.DataFrame([row]), season, g)
    assert out.pf.iloc[0] == 3.0 and out.period.iloc[0] == 2
    # user OK Dec 9: 3 first-half fouls on a starter cut his minutes left to 0.89x
    out0 = L.price_live(board, pd.DataFrame([{**row, "fouls": 0.0}]), season, g)
    assert abs(out.mins_left.iloc[0] - round(L.FOUL_HALF_CUT * out0.mins_left.iloc[0], 1)) <= 0.11


import pytest as _pytest


@_pytest.fixture(autouse=True)
def _pre_blend_minutes(monkeypatch):
    """These tests cover the minutes rules from before the Dec 11 halftime blend (user OK Dec 11)."""
    from sportsedge import live as _live
    monkeypatch.setattr(_live, "HT_MINUTES_BLEND", False)
