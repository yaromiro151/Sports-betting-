"""MISTAKES.md #11 (Dec 6, HOU @ PIT): the live model priced a backup QB starting (Rudolph) and his receivers on
season rates built from relief snaps and the old starter's games. A QB change now marks those rows stale."""
import pandas as pd

from sportsedge import nfllive


def _season():
    rows = []
    for wk in range(1, 6):
        z = dict(opp="CIN", week=wk, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                 targets=0, rec=0, rec_yds=0, tds=0, attempts=0)
        rows.append({**z, "player": "Old Starter", "team": "PIT", "attempts": 35, "completions": 22, "pass_yds": 230})
        rows.append({**z, "player": "Wide Out", "team": "PIT", "targets": 8, "rec": 5, "rec_yds": 60})
        rows.append({**z, "player": "Other QB", "team": "HOU", "attempts": 36, "completions": 23, "pass_yds": 250})
        rows.append({**z, "player": "Other WR", "team": "HOU", "targets": 9, "rec": 6, "rec_yds": 70})
    # week 5: the backup threw 15 in relief (a "last passer" check would call him the starter)
    rows.append(dict(opp="CIN", week=5, pass_yds=142, carries=0, rush_yds=0, completions=9, ints=0, pass_tds=1,
                     targets=0, rec=0, rec_yds=0, tds=0, attempts=15, player="Backup Guy", team="PIT"))
    return pd.DataFrame(rows)


def _now():
    z = dict(completions=0, pass_yds=0, pass_tds=0, ints=0, carries=0, rush_yds=0, rec=0, rec_yds=0, targets=0, tds=0,
             attempts=0)
    return pd.DataFrame([
        {**z, "player": "Backup Guy", "team": "PIT", "attempts": 20, "completions": 13, "pass_yds": 213},
        {**z, "player": "Wide Out", "team": "PIT", "rec": 3, "rec_yds": 57, "targets": 4},
        {**z, "player": "Other QB", "team": "HOU", "attempts": 25, "completions": 15, "pass_yds": 152},
        {**z, "player": "Other WR", "team": "HOU", "rec": 3, "rec_yds": 40, "targets": 5},
    ])


GAME = dict(home="PIT", away="HOU", home_score=7.0, away_score=3.0, played=30.0, detail="Halftime")


def test_backup_starting_is_a_qb_change():
    assert nfllive.qb_change_live(_now(), _season()) == {"PIT": ("Backup Guy", "Old Starter")}


def test_qb_change_rows_are_stale_and_noted():
    board = pd.DataFrame([dict(player="Backup Guy", stat="pass_yds", line=289.5, over=-120, under=-115),
                          dict(player="Wide Out", stat="rec_yds", line=69.5, over=-115, under=-115),
                          dict(player="Other WR", stat="rec", line=5.5, over=-135, under=100)])
    p = nfllive.price(board, _now(), _season(), GAME).set_index("player")
    assert p.loc["Wide Out", "qb_change"] and p.loc["Wide Out", "stale"]
    assert "QB change" in p.loc["Wide Out", "note"]
    assert not p.loc["Other WR", "qb_change"]
    # the backup's own line is flagged even if his history passes the 3-game minimum
    if "Backup Guy" in p.index:
        assert p.loc["Backup Guy", "stale"]


def test_same_qb_no_flag():
    now = _now()
    now.loc[now.player == "Backup Guy", "player"] = "Old Starter"
    assert nfllive.qb_change_live(now, _season()) == {}
