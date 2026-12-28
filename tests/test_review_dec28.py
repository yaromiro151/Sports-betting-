"""Dec 28 review. #79: a player a source dropped from its list was still graded with his old status. #80: the over WAIT for a
questionable teammate went silent once he was cleared. #81: the official-report WARN named a teammate traded away."""
import pandas as pd

from sportsedge import newsfeed as N, preflight as PF
from tests.test_review_dec15 import NAMES, _box, _pick, _priced

DAY = "2026-12-27"


def _row(ts, source, player, team, status):
    return dict(ts_utc=f"{DAY}T{ts}Z", day=DAY, source=source, team=team, player=player, key=N.name_key(player), status=status,
                reason="", starter=None, pct_play=None, proj_min=None)


def test_a_player_dropped_from_the_list_is_not_graded_mistake79():
    log = pd.DataFrame([
        _row("16:53", "espn", "Grayson Allen", "CHA", "Out"), _row("16:53", "espn", "Naz Reid", "CHA", "Out"),
        _row("20:07", "espn", "Naz Reid", "CHA", "Out"),                    # Allen is off ESPN's list by now
        _row("16:53", "espn", "Joel Embiid", "PHI", "Out"),                 # PHI tipped before the second snapshot
        _row("16:53", "minutes", "Grayson Allen", "CHA", "")])
    box = pd.DataFrame([dict(game_date=d, team=t, player=p, min=m, starter=1) for d in ("2026-12-26", DAY) for t, p, m in
                        [("CHA", "Grayson Allen", 34), ("PHI", "Joel Embiid", 31), ("CHA", "Brandon Miller", 36)]])
    tips = {"CHA": f"{DAY}T23:10Z", "PHI": f"{DAY}T18:00Z"}
    r = N.grade(DAY, box=box, log=log, save=False, tips=tips)
    assert r["espn"] == {"Out": "1/2 played"}                               # Reid (sat) and Embiid (played), not Allen
    keep = N._still_listed(log, log, tips)
    assert keep.tolist() == [False, False, True, True, True]


NONE = pd.DataFrame(columns=["team_name", "player", "status", "comment"])


def _msgs(side="over", inj=NONE, official=None, unfiled=None, sat=True):
    return [m for lvl, m in PF.nba_checks(_pick().assign(side=side), _priced(), _box(star_sat_last=sat), inj, NAMES,
                                          official=official, unfiled=unfiled)[0][2] if m.startswith("cleared teammate")
            and lvl == "WARN"]


def test_an_over_is_still_flagged_when_the_teammate_is_cleared_mistake80():
    team = _box(star_sat_last=True).query("player == 'Big Star'").team.iloc[0]
    star = N.name_key("Big Star")
    m = _msgs(official={star: ("Available", 0.5)})
    assert len(m) == 1 and "Big Star" in m[0] and "with him" in m[0]
    assert len(_msgs(official={"someone": ("Out", 0.5)})) == 1               # filed without him on it: back too
    assert _msgs(official={star: ("Out", 0.5)}) == [] and _msgs(official={star: ("Questionable", 0.5)}) == []
    listed = pd.DataFrame([dict(team_name=NAMES[team], player="Big Star", status="Out", comment="Out.")])
    assert _msgs(inj=listed, official={"someone": ("Out", 0.5)}) == []       # ESPN still has him out
    assert _msgs(official=None) == [] and _msgs(official={star: ("Available", 0.5)}, unfiled={team}) == []
    assert _msgs(side="under", official={star: ("Available", 0.5)}) == []
    assert _msgs(official={star: ("Available", 0.5)}, sat=False) == []       # he played the last game: nothing changes


def test_a_traded_player_is_not_a_teammate_mistake81():
    box = _box(star_sat_last=False)
    star = N.name_key("Big Star")
    row = box[box.player == "Big Star"].iloc[-1]
    msgs = lambda b: [m for _, m in PF.nba_checks(_pick(), _priced(), b, NONE, NAMES, official={star: ("Doubtful", 0.5)})[0][2]
                      if "teammate Big Star" in m]
    assert len(msgs(box)) == 1
    moved = pd.concat([box, pd.DataFrame([{**row.to_dict(), "team": "ZZZ", "game_date": "2026-12-31"}])], ignore_index=True)
    assert msgs(moved) == []                                                 # Hachimura, LAC -> DEN


def test_the_gate_says_when_its_board_prices_are_old_mistake83():
    import numpy as np
    import pandas as pd
    from sportsedge.preflight import board_drift_checks
    pick = dict(source="extra", game="CLE @ BOS", side="over")
    picks = pd.DataFrame([{**pick, "player": "James Harden", "stat": "ast", "line": 6.5},
                          {**pick, "player": "Paul George", "stat": "reb", "line": 4.5},
                          {**pick, "player": "Jayson Tatum", "stat": "pts", "line": 27.5}])
    board = pd.DataFrame([dict(player="James Harden", stat="ast", line=6.5, over=-121, under=-109),
                          dict(player="Paul George", stat="reb", line=4.5, over=-112, under=-114),
                          dict(player="Jayson Tatum", stat="pts", line=27.5, over=-111, under=-115)])
    snap = pd.DataFrame([dict(player="James Harden", stat="ast", line=6.5, over=106, under=-139),
                         dict(player="Paul George", stat="reb", line=4.5, over=-115, under=-111),
                         dict(player="Jayson Tatum", stat="pts", line=26.5, over=-116, under=-110)]).assign(
        sharp_over=[0.4919, np.nan, np.nan], cons_over=0.5, n_books=6)
    got = board_drift_checks(picks, board, snap, "2026-12-28T1807")
    assert set(got) == {0, 2} and all(lvl == "WARN" for v in got.values() for lvl, _ in v)   # George barely moved
    assert "was -121, +106 at 1807Z" in got[0][0][1] and "+0.6%, passes" in got[0][0][1]
    assert "its line is 26.5" in got[2][0][1]
    assert board_drift_checks(picks, board, pd.DataFrame(), "") == {}
