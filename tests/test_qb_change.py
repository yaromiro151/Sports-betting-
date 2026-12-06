import pandas as pd

from sportsedge import nflprops


def _weekly():
    rows = []
    for wk in range(1, 6):
        base = dict(opp="CIN", week=wk, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                    targets=0, rec=0, rec_yds=0, tds=0, attempts=0)
        rows.append({**base, "player": "Old Starter", "pos": "QB", "team": "NO", "attempts": 36, "completions": 24,
                     "pass_yds": 250, "pass_tds": 1})
        rows.append({**base, "player": "Wide Out", "pos": "WR", "team": "NO", "targets": 10, "rec": 7, "rec_yds": 85})
    return pd.DataFrame(rows)


def _board():
    return pd.DataFrame([dict(player="Wide Out", stat="rec", line=6.5, over=-110, under=-110,
                              home="NO", away="GB", commence="2026-12-06T18:00:00Z")])


def test_qb_out_blocks_pass_catcher():
    inj = pd.DataFrame([dict(team="New Orleans Saints", player="Old Starter", status="Out", comment="inactive")])
    p = nflprops.price(_board(), _weekly(), pd.DataFrame(), inj, set())
    assert not p.rule_ok.iloc[0]
    assert "QB change" in p.note.iloc[0]


def test_same_qb_no_flag():
    inj = pd.DataFrame(columns=["team", "player", "status", "comment"])
    p = nflprops.price(_board(), _weekly(), pd.DataFrame(), inj, set())
    assert "QB change" not in p.note.iloc[0]
