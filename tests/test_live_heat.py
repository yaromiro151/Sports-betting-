import pandas as pd

from sportsedge import live


def _season():
    return pd.DataFrame({"player": ["A"] * 10, "_n": ["a"] * 10, "min": [25.0] * 10, "pts": [12.0] * 10,
                         "ast": [3.0] * 10, "game_date": [f"2026-11-{i:02d}" for i in range(1, 11)]})


def test_heat_ratio_flags_a_scoring_heater():
    row = pd.Series({"_n": "a", "min": 11.0, "pts": 15.0})
    assert live.heat_ratio(row, _season()) > live.HOT


def test_heat_ratio_needs_real_volume():
    row = pd.Series({"_n": "a", "min": 4.0, "pts": 6.0})       # too few minutes to call it a heater
    assert live.heat_ratio(row, _season()) == 1.0


def _season_full():
    s = _season()
    return s.assign(reb=5.0, starter=1, **{"3pm": 1.0})


def _row(pts):
    return pd.Series({"player": "A", "_n": "a", "team": "LAC", "min": 12.0, "pts": pts, "ast": 2.0,
                      "reb": 2.0, "3pm": 1.0, "starter": 1, "pf": 0})


def test_live_calibration_scales_assists_but_not_points(monkeypatch):
    game = {"played": 24.0, "lead": 5}
    cal = {s: live.project(_row(6.0), _season_full(), game, s)[0] for s in ("ast", "pts")}
    monkeypatch.setattr(live, "LIVE_CAL", {})
    raw = {s: live.project(_row(6.0), _season_full(), game, s)[0] for s in ("ast", "pts")}
    assert abs(cal["ast"] - 0.90 * raw["ast"]) < 1e-9
    assert abs(cal["pts"] - raw["pts"]) < 1e-9


def test_hot_scorer_assists_cut_by_ten_percent():
    game = {"away": "MIN", "home": "LAC", "detail": "Halftime", "away_score": 50, "home_score": 73,
            "leader": "LAC", "lead": 23, "played": 24.0}
    board = pd.DataFrame({"player": ["A"], "stat": ["ast"], "line": [4.5], "over": [160], "under": [-210]})
    season = _season_full().drop(columns="_n")
    cold = live.price_live(board, _row(6.0).to_frame().T.drop(columns="_n"), season, game).iloc[0]
    hot = live.price_live(board, _row(15.0).to_frame().T.drop(columns="_n"), season, game).iloc[0]
    assert bool(hot.hot) and not bool(cold.hot)
    assert abs(hot.exp_left - round(cold.exp_left * live.HOT_AST, 1)) <= 0.1
    assert hot.model_over < cold.model_over


def test_live_min_edge_default():
    import inspect
    assert live.LIVE_MIN_EDGE == 0.10
    assert inspect.signature(live.check).parameters["min_edge"].default == live.LIVE_MIN_EDGE
