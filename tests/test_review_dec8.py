"""Checks added in the Dec 8 review (night of Dec 7).

- MISTAKES #13: nflverse has no row for a receiver's zero-target games (Horton). Snap counts fill them with zeros;
  a player with no snaps (inactive) is not filled. Preflight counts team games, not player rows.
- Fears U1.5 threes: a cold run on steady attempts. WARN (makes regress; the model's under edge is noise).
- MISTAKES #15: Jalen Green was traded PHX -> NO and nobody's history knew. WARN on roster arrivals and departures.
"""
import pandas as pd

from sportsedge import nflprops
from sportsedge import preflight as PF
from sportsedge.props import _norm

Z = dict(attempts=0, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0, targets=0, rec=0,
         rec_yds=0, tds=0)


def _weekly():
    rows = []
    for wk in range(1, 9):
        rows.append({**Z, "player": "Main QB", "pos": "QB", "team": "SEA", "opp": "DAL", "week": wk,
                     "attempts": 30, "completions": 20})
        rows.append({**Z, "player": "Wide Out", "pos": "WR", "team": "SEA", "opp": "DAL", "week": wk,
                     "targets": 9, "rec": 6, "rec_yds": 80})
        if wk in (2, 3, 6):   # the fringe receiver only shows up when he's targeted
            rows.append({**Z, "player": "Fringe Guy", "pos": "WR", "team": "SEA", "opp": "DAL", "week": wk,
                         "targets": 2, "rec": 2, "rec_yds": 20})
    return pd.DataFrame(rows)


def _snaps():
    rows = []
    for wk in range(1, 9):
        if wk != 8:           # week 8: inactive (no snaps), so no zero row
            rows.append(dict(player="Fringe Guy", position="WR", team="SEA", opponent="DAL", week=wk,
                             offense_snaps=12.0, game_type="REG"))
        rows.append(dict(player="Big Lineman", position="T", team="SEA", opponent="DAL", week=wk,
                         offense_snaps=60.0, game_type="REG"))
    return pd.DataFrame(rows)


def test_fill_zero_games_adds_snap_games_without_stats():
    w = nflprops.fill_zero_games(_weekly(), _snaps())
    g = w[w.player == "Fringe Guy"].sort_values("week")
    assert list(g.week) == [1, 2, 3, 4, 5, 6, 7]          # week 8 (no snaps) is not a zero game
    assert g.rec.tolist() == [0, 2, 2, 0, 0, 2, 0]
    assert (g.rec >= 1).mean() < 0.5                        # was 3 of 3 before the fill
    assert "Big Lineman" not in set(w.player)               # only skill players already in the stats
    assert len(w[w.player == "Wide Out"]) == 8              # existing rows untouched


def test_fill_zero_games_handles_no_snaps():
    w = _weekly()
    assert nflprops.fill_zero_games(w, pd.DataFrame()).equals(w)


def test_missing_team_games_counts_team_games_not_rows():
    k, n, team = nflprops.missing_team_games(_weekly(), "Fringe Guy")
    assert (k, n, team) == (4, 7, "SEA")                    # weeks 4, 5, 7, 8 of weeks 2-8
    w = nflprops.fill_zero_games(_weekly(), _snaps())
    assert nflprops.missing_team_games(w, "Fringe Guy")[0] == 1   # only the inactive week is left
    assert nflprops.missing_team_games(w, "Wide Out")[0] == 0


def _nfl_pick(player="Fringe Guy", stat="rec", side="over", line=0.5):
    return pd.DataFrame([dict(source="mine", sport="nfl", game="DAL @ SEA", player=player, stat=stat, side=side,
                              line=line)])


def _nfl_priced(player="Fringe Guy"):
    return pd.DataFrame([dict(player=player, stat="rec", line=0.5, over=-200, under=150, mu=1.0, season=1.0,
                              model_over=0.6, rule_ok=False, note="low volume", mkt_ok_o=True, mkt_ok_u=True)])


def test_preflight_warns_on_missing_team_games():
    none = pd.DataFrame(columns=["player", "status"])
    res = PF.nfl_checks(_nfl_pick(side="under"), _nfl_priced(), _weekly(), none, set())
    msgs = [m for _, m in res[0][2]]
    assert any("no row for 4 of SEA's 7 games" in m for m in msgs)
    res = PF.nfl_checks(_nfl_pick("Wide Out", side="under", line=5.5), _nfl_priced("Wide Out"), _weekly(), none, set())
    assert not any("no row for" in m for _, m in res[0][2])
    # once the snap counts have filled the zero games, the gaps left are games he didn't play: no WARN
    w = nflprops.fill_zero_games(_weekly(), _snaps())
    res = PF.nfl_checks(_nfl_pick(side="under"), _nfl_priced(), w, none, set(), zero_filled=True)
    assert not any("no row for" in m for _, m in res[0][2])


NAMES = {"NO": "New Orleans Pelicans", "GS": "Golden State Warriors", "PHX": "Phoenix Suns"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status", "comment"])


def _nba_box(cold=True):
    rows = []
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        recent = i >= 7
        makes = (0 if i % 2 else 1) if (cold and recent) else (1 if i % 2 else 2)
        rows.append({"game_date": d, "team": "NO", "player": "Cold Guard", "min": 33, "pts": 15, "reb": 4, "ast": 5,
                     "3pm": makes, "tpa": 4, "starter": 1})
        for k in range(3):
            rows.append({"game_date": d, "team": "NO", "player": f"Regular {k}", "min": 30, "pts": 12, "reb": 5,
                         "ast": 2, "3pm": 1, "tpa": 3, "starter": 1})
        rows.append({"game_date": d, "team": "NO", "player": "Traded Away", "min": 26, "pts": 11, "reb": 3, "ast": 2,
                     "3pm": 1, "tpa": 3, "starter": 1})
        rows.append({"game_date": d, "team": "PHX", "player": "New Guard", "min": 28, "pts": 15, "reb": 3, "ast": 3,
                     "3pm": 2, "tpa": 6, "starter": 1})
    return pd.DataFrame(rows)


def _nba_pick(stat="3pm", line=1.5):
    return pd.DataFrame([dict(source="mine", sport="nba", game="GS @ NO", player="Cold Guard", stat=stat,
                              side="under", line=line)])


def _nba_priced(stat="3pm", line=1.5):
    names = ["Cold Guard", "Regular 0", "Regular 1", "Regular 2", "Traded Away"]
    return pd.DataFrame([dict(player=n, team="NO", stat=stat, line=line, over=113, under=-150, mu=0.7, season=1.0,
                              model_over=0.25, rule_ok=False, rule_note="low-volume threes", mkt_ok_o=True,
                              mkt_ok_u=True) for n in names])


def test_cold_threes_under_warns():
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(cold=True), NO_INJ, NAMES)
    assert any(lvl == "WARN" and "cold run" in m for lvl, m in res[0][2])
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(cold=False), NO_INJ, NAMES)
    assert not any("cold run" in m for _, m in res[0][2])
    # only threes unders: a points under on the same player is not flagged
    res = PF.nba_checks(_nba_pick("pts", 15.5), _nba_priced("pts", 15.5), _nba_box(cold=True), NO_INJ, NAMES)
    assert not any("cold run" in m for _, m in res[0][2])


def test_roster_arrival_and_departure_warn():
    roster = {"NO": ["Cold Guard", "Regular 0", "Regular 1", "Regular 2", "New Guard"]}   # Traded Away is gone
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(), NO_INJ, NAMES, roster)
    msgs = [m for _, m in res[0][2]]
    assert any("new teammate: New Guard joined from PHX" in m for m in msgs)
    assert any("Traded Away (26 min) is no longer on the roster" in m for m in msgs)
    # same roster as the box scores: nothing to say; no roster data: check skipped
    same = {"NO": ["Cold Guard", "Regular 0", "Regular 1", "Regular 2", "Traded Away"]}
    for r in (same, None):
        res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(), NO_INJ, NAMES, r)
        assert not any("roster" in m or "new teammate" in m for _, m in res[0][2])


def test_roster_changes_helper():
    box = _nba_box().assign(_n=lambda d: d.player.map(_norm))
    dates = sorted(box[box.team == "NO"].game_date.unique())
    arr, dep = PF.roster_changes(box, "NO", ["Cold Guard", "New Guard"], dates)
    assert [a[0] for a in arr] == ["New Guard"]
    assert {d[0] for d in dep} == {"Regular 0", "Regular 1", "Regular 2", "Traded Away"}
