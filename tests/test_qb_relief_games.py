"""MISTAKES #21: a backup-turned-starter's relief cameos must not drag down his passing projection."""
import pandas as pd

from sportsedge import nflprops


def _w():
    base = dict(opp="MIN", pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                targets=0, rec=0, rec_yds=0, tds=0, attempts=0, pos="QB", team="NE")
    rows = [dict(base, player="Backup Qb", week=1, attempts=5, completions=3, pass_yds=30),
            dict(base, player="Backup Qb", week=2, attempts=3, completions=1, pass_yds=21),
            dict(base, player="Backup Qb", week=3, attempts=24, completions=12, pass_yds=81),
            dict(base, player="Backup Qb", week=4, attempts=22, completions=17, pass_yds=188),
            dict(base, player="Backup Qb", week=5, attempts=25, completions=19, pass_yds=265)]
    return pd.DataFrame(rows)


def _board(stat="pass_att", line=28.5):
    return pd.DataFrame([dict(player="Backup Qb", stat=stat, line=line, over=-110, under=-110,
                              home="NE", away="MIN", commence="2026-12-11T01:15:00Z")])


def _inj():
    return pd.DataFrame(columns=["team", "player", "status", "comment"])


def test_relief_cameos_dropped_from_passing_history():
    p = nflprops.price(_board(), _w(), pd.DataFrame(), _inj(), set()).iloc[0]
    assert p.season == round((24 + 22 + 25) / 3, 1)
    assert p.games == 3
    assert "3" not in p.log.split(", ") and "5" not in p.log.split(", ")


def test_one_start_keeps_full_history():
    w = _w()[_w().week <= 3]   # only one 10+ attempt game: not enough to switch
    p = nflprops.price(_board(), w, pd.DataFrame(), _inj(), set()).iloc[0]
    assert p.games == 3


def test_non_passing_stats_untouched():
    w = _w().assign(carries=[1, 1, 4, 4, 4], rush_yds=[2, 2, 20, 20, 25])
    p = nflprops.price(_board("rush_att", 3.5), w, pd.DataFrame(), _inj(), set()).iloc[0]
    assert p.games == 5
