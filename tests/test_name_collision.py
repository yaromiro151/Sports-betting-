"""MISTAKES #25: a defensive player with the same name must not enter an offensive player's history."""
import pandas as pd

from sportsedge import nflprops


def _weekly(_season=2026):
    base = dict(opp="ATL", attempts=0, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0, tds=0)
    rows = [dict(base, player="Justin Jefferson", pos="WR", team="MIN", week=wk, targets=10, rec=8, rec_yds=90)
            for wk in range(1, 6)]
    rows += [dict(base, player="Justin Jefferson", pos="LB", team="CLE", opp="LV", week=wk, targets=0, rec=0,
                  rec_yds=0) for wk in (2, 4)]
    rows += [dict(base, player="Some Kicker", pos="K", team="MIN", week=1, targets=0, rec=0, rec_yds=0)]
    return pd.DataFrame(rows)


def test_defensive_namesake_rows_dropped(monkeypatch):
    monkeypatch.setattr(nflprops, "weekly", _weekly)
    monkeypatch.setattr(nflprops.store, "load_games", lambda league: pd.DataFrame(
        columns=["season", "status", "espn_id", "game_id"]))
    w = nflprops.load(2026)
    jj = w[w.player == "Justin Jefferson"]
    assert set(jj.pos) == {"WR"} and len(jj) == 5
    assert "Some Kicker" not in set(w.player)


def test_price_uses_only_the_receiver(monkeypatch):
    monkeypatch.setattr(nflprops, "weekly", _weekly)
    monkeypatch.setattr(nflprops.store, "load_games", lambda league: pd.DataFrame(
        columns=["season", "status", "espn_id", "game_id"]))
    w = nflprops.load(2026)
    board = pd.DataFrame([dict(player="Justin Jefferson", stat="rec", line=7.5, over=110, under=-135,
                               home="NE", away="MIN", commence="2026-12-11T01:15:00Z")])
    inj = pd.DataFrame(columns=["team", "player", "status", "comment"])
    p = nflprops.price(board, w, pd.DataFrame(), inj, set()).iloc[0]
    assert p.season == 8.0 and p.games == 5
