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
