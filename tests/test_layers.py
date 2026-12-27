import numpy as np
import pandas as pd

from sportsedge import staking, usage


def test_staking_no_edge_no_stake(monkeypatch):
    # pin the blend weight these caps were written under; the weekly learn moves the live one (Dec 21)
    monkeypatch.setattr(staking, "model_weight", lambda *a, **k: 0.2)
    # model agrees with a fair -110 market -> no stake
    assert staking.single(0.5, -110, 1000)["stake"] == 0
    s = staking.single(0.70, -110, 1000)
    assert 0 < s["stake"] <= 20                      # capped at 2%
    p = staking.parlay([(0.7, -110), (0.7, -110)], 1000)
    assert p["stake"] <= 10 and p["book_american"] > 200


def _box():
    rows = []
    for g in range(12):
        star_plays = g < 9                            # star misses the last 3 games
        players = [("Star", 34, 30), ("Wing", 32, 15), ("Big", 28, 12), ("Bench", 18, 6)]
        for name, mins, pts in players:
            if name == "Star" and not star_plays:
                continue
            bump = 1.3 if (not star_plays and name == "Wing") else 1.0
            rows.append(dict(game_id=str(g), game_date=f"2026-11-{g+1:02d}", team="AAA", player=name,
                             min=mins, pts=pts * bump, reb=5, ast=3, **{"3pm": 1}))
    return pd.DataFrame(rows)


def test_usage_bumps_teammates_when_star_out():
    f = usage.factors(_box(), "AAA", ["Star"])
    pts = f[f.stat == "pts"].set_index("player").factor
    assert pts["Wing"] > 1.05 and pts["Big"] > 1.0
    assert pts.max() <= usage.CAP[1]
