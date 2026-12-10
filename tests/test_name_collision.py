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


# ---- Audit additions (Dec 10): the first fix only covered `load`; preflight, grading, ESPN weeks and live did not ----
import sys
import types

_ZERO = dict(attempts=0, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0, targets=0, rec=0,
             rec_yds=0, tds=0)


def _fake_nflreadpy(stats: pd.DataFrame, snaps: pd.DataFrame):
    class _T:
        def __init__(self, df):
            self.df = df

        def to_pandas(self):
            return self.df.copy()
    m = types.ModuleType("nflreadpy")
    m.load_player_stats = lambda seasons: _T(stats)
    m.load_snap_counts = lambda seasons: _T(snaps)
    return m


def test_weekly_drops_defense_before_the_zero_fill(monkeypatch):
    """`weekly` (used by preflight and grading) drops the LB, and the WR's snap-only zero game keeps his position.
    Before: the zero row took the LB's position (last row for the name) and `load` then threw it away."""
    def st(name, pos, team, wk, tg, rc):
        return dict(player_display_name=name, position=pos, team=team, opponent_team="ATL", week=wk,
                    season_type="REG", attempts=0, passing_yards=0, carries=0, rushing_yards=0, completions=0,
                    passing_interceptions=0, passing_tds=0, targets=tg, receptions=rc, receiving_yards=10 * rc,
                    rushing_tds=0, receiving_tds=0)
    stats = pd.DataFrame([st("Justin Jefferson", "WR", "MIN", wk, 10, 8) for wk in (1, 2, 3)]
                         + [st("Justin Jefferson", "LB", "CLE", wk, 0, 0) for wk in (1, 2, 3, 4)])
    snaps = pd.DataFrame([dict(player="Justin Jefferson", position="WR", team="MIN", opponent="DET", week=4,
                               game_type="REG", offense_snaps=40)])
    monkeypatch.setitem(sys.modules, "nflreadpy", _fake_nflreadpy(stats, snaps))
    w = nflprops.weekly(2026)
    jj = w[w.player == "Justin Jefferson"].sort_values("week")
    assert set(jj.pos) == {"WR"} and set(jj.team) == {"MIN"}
    assert list(jj.week) == [1, 2, 3, 4] and jj.rec.iloc[-1] == 0      # the real zero game survives
    assert w.attrs["zero_filled"] is True


def test_espn_weeks_drop_defensive_namesakes(monkeypatch):
    """Weeks nflverse hasn't posted come from ESPN box scores, which list tacklers too, and `load` maps their position
    by name: the CLE LB came back as a "WR". Rows need an offensive stat or a known offensive player on that team."""
    base = [dict(_ZERO, player="Justin Jefferson", pos="WR", team="MIN", opp="ATL", week=wk, targets=10, rec=8)
            for wk in range(1, 6)]
    base += [dict(_ZERO, player="Return Man", pos="WR", team="MIN", opp="ATL", week=wk, targets=1, rec=1)
             for wk in range(1, 6)]
    monkeypatch.setattr(nflprops, "weekly", lambda season: pd.DataFrame(base))
    monkeypatch.setattr(nflprops.store, "load_games", lambda league: pd.DataFrame([dict(
        season=2026, status="final", espn_id="1", game_id="2026_06_MIN_DET")]))
    espn = [dict(_ZERO, player="Justin Jefferson", pos="", team="MIN", opp="DET", week=6, targets=12, rec=9),
            dict(_ZERO, player="Justin Jefferson", pos="", team="CLE", opp="PIT", week=6),     # the LB: tackles only
            dict(_ZERO, player="Return Man", pos="", team="MIN", opp="DET", week=6),           # kick returns only
            dict(_ZERO, player="Some Tackler", pos="", team="DET", opp="MIN", week=6)]
    monkeypatch.setattr(nflprops, "_espn_box", lambda eid, wk: espn)
    w = nflprops.load(2026)
    jj = w[w.player == "Justin Jefferson"]
    assert set(jj.team) == {"MIN"} and len(jj) == 6
    assert ((w.player == "Return Man") & (w.week == 6)).any()          # a known player's zero game stays
    assert "Some Tackler" not in set(w.player)


def _qb_window_weekly(extra):
    rows = []
    for wk in range(1, 7):
        qb = "QB Old" if wk <= 2 else "QB New"
        rows.append(dict(_ZERO, player=qb, pos="QB", team="MIN", opp="ATL", week=wk, attempts=32))
        rows.append(dict(_ZERO, player="Justin Jefferson", pos="WR", team="MIN", opp="ATL", week=wk,
                         targets=12, rec=4 if wk <= 2 else 9))
    return pd.DataFrame(rows + extra)


def _price_jj(w):
    board = pd.DataFrame([dict(player="Justin Jefferson", stat="rec", line=7.5, over=110, under=-135,
                               home="NE", away="MIN", commence="2026-12-11T01:15:00Z")])
    inj = pd.DataFrame(columns=["team", "player", "status", "comment"])
    return nflprops.price(board, w, pd.DataFrame(), inj, set()).iloc[0]


def test_current_qb_window_only_uses_the_teams_own_rows():
    """The current-QB window is a list of MIN weeks; a row from another team in one of those weeks (a namesake that
    got past the filter, or a traded receiver's old team) is not a game with today's QB."""
    clean = _price_jj(_qb_window_weekly([]))
    assert clean.games == 4 and clean.season == 9.0
    stray = dict(_ZERO, player="Justin Jefferson", pos="WR", team="CLE", opp="PIT", week=5)
    p = _price_jj(_qb_window_weekly([stray]))
    assert p.games == 4 and p.season == 9.0 and p.team == "MIN"


def test_live_check_uses_current_offense_only_data(monkeypatch, tmp_path):
    """nfllive.check read a Nov 26 CSV (weeks 1-11) that still held defensive namesakes (MISTAKES #25, #26)."""
    from sportsedge import nfllive
    rows = pd.DataFrame([dict(_ZERO, player="Justin Jefferson", pos=pos, team=t, opp="ATL", week=wk, rec=r)
                         for wk in range(1, 5) for pos, t, r in (("WR", "MIN", 8), ("LB", "CLE", 0))])
    seen = {}
    monkeypatch.setattr(nfllive, "live_state", lambda eid: (dict(home="NE", away="MIN"), pd.DataFrame()))
    monkeypatch.setattr("sportsedge.sources.oddsapi_nfl.props", lambda ids: (pd.DataFrame([dict(over=1)]), 99))
    monkeypatch.setattr(nfllive, "price", lambda board, now, season, game: seen.setdefault("s", season))
    monkeypatch.setattr(nflprops, "load", lambda season=2026: rows)
    nfllive.check("1", "x")                                             # default: fresh data, not the old CSV
    assert set(seen.pop("s").pos) == {"WR"}
    f = tmp_path / "weekly.csv"
    rows.to_csv(f, index=False)
    nfllive.check("1", "x", season_csv=str(f))                          # a passed CSV is filtered too
    assert set(seen["s"].pos) == {"WR"}
