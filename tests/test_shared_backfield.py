"""MISTAKES #23: an RB's rushing projection uses only games his board backfield partner also played."""
import pandas as pd

from sportsedge import nflprops

BASE = dict(opp="NE", pass_yds=0, completions=0, ints=0, pass_tds=0, targets=0, rec=0, rec_yds=0, tds=0,
            attempts=0, pos="RB", team="MIN")
# Jones: four big games while Mason was out (weeks 2-5), then 6 shared games
JONES = [(1, 12, 40), (2, 23, 105), (3, 17, 58), (4, 20, 94), (5, 25, 113),
         (7, 8, 26), (8, 5, 22), (9, 5, 16), (10, 11, 47), (11, 8, 30), (12, 9, 40)]
MASON_WEEKS = [1, 7, 8, 9, 10, 11, 12]


def _w(qb_rusher=False):
    rows = [dict(BASE, player="Aaron Jones", week=wk, carries=c, rush_yds=y) for wk, c, y in JONES]
    rows += [dict(BASE, player="Jordan Mason", week=wk, carries=12, rush_yds=50) for wk in MASON_WEEKS]
    if qb_rusher:
        rows += [dict(BASE, player="Running Qb", pos="QB", week=wk, carries=5, rush_yds=30, attempts=30)
                 for wk in range(1, 13)]
    return pd.DataFrame(rows)


def _board(players=("Aaron Jones", "Jordan Mason")):
    return pd.DataFrame([dict(player=p, stat="rush_yds", line=37.5, over=-110, under=-110,
                              home="NE", away="MIN", commence="2026-12-11T01:15:00Z") for p in players])


def _inj():
    return pd.DataFrame(columns=["team", "player", "status", "comment"])


def _jones(board, w=None):
    p = nflprops.price(board, _w() if w is None else w, pd.DataFrame(), _inj(), set())
    return p[p.player == "Aaron Jones"].iloc[0]


def test_only_shared_games_used():
    p = _jones(_board())
    assert p.games == len(MASON_WEEKS)
    shared = [y for wk, c, y in JONES if wk in MASON_WEEKS]
    assert p.season == round(sum(shared) / len(shared), 1)
    assert not p.rule_ok            # ~8 carries with Mason: low volume


def test_no_partner_on_board_keeps_full_history():
    p = _jones(_board(("Aaron Jones",)))
    assert p.games == len(JONES)


def test_qb_rushing_prop_is_not_a_backfield_partner():
    board = pd.concat([_board(("Aaron Jones",)), _board(("Running Qb",))], ignore_index=True)
    p = _jones(board, _w(qb_rusher=True))
    assert p.games == len(JONES)
