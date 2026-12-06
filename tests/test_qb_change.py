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


def test_backup_with_partial_game_still_flags():
    """Mistake caught Dec 6: Rudolph threw 15 passes in relief, so a 'last passer' check missed the change."""
    w = _weekly()
    w = w[~((w.player == "Old Starter") & (w.week == 5))]
    relief = dict(opp="CIN", week=5, pass_yds=142, carries=0, rush_yds=0, completions=9, ints=0, pass_tds=1,
                  targets=0, rec=0, rec_yds=0, tds=0, attempts=15, player="Backup Guy", pos="QB", team="NO")
    w = pd.concat([w, pd.DataFrame([relief])], ignore_index=True)
    board = pd.concat([_board(), pd.DataFrame([dict(player="Backup Guy", stat="pass_att", line=26.5, over=-110,
                                                    under=-110, home="NO", away="GB",
                                                    commence="2026-12-06T18:00:00Z")])], ignore_index=True)
    inj = pd.DataFrame(columns=["team", "player", "status", "comment"])
    p = nflprops.price(board, w, pd.DataFrame(), inj, set())
    wo = p[p.player == "Wide Out"].iloc[0]
    assert not wo.rule_ok and "QB change" in wo.note
