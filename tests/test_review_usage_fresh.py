"""Learning review Dec 4: usage boosts shrink for absences already in recent form; CLV helper."""
import numpy as np
import pandas as pd
import pytest

from sportsedge import review, usage
from sportsedge.props import _norm


def _box(star_sits_last: int):
    rows = []
    for g in range(12):
        star_plays = g < 12 - star_sits_last
        for name, mins, pts in [("Star", 34, 30), ("Wing", 32, 15), ("Big", 28, 12), ("Bench", 18, 6)]:
            if name == "Star" and not star_plays:
                continue
            bump = 1.3 if (not star_plays and name == "Wing") else 1.0
            rows.append(dict(game_id=str(g), game_date=f"2026-11-{g + 1:02d}", team="AAA", player=name,
                             min=mins, pts=pts * bump, reb=5, ast=3, **{"3pm": 1}))
    return pd.DataFrame(rows)


INJ = pd.DataFrame([dict(team_name="Team A", status="Out", player="Star")])


def test_fresh_share_counts_recent_games_played():
    assert usage.fresh_share(_box(0), "AAA", ["Star"]) == 1.0            # just went out
    assert usage.fresh_share(_box(3), "AAA", ["Star"]) == pytest.approx(0.4)   # played 2 of the last 5
    assert usage.fresh_share(_box(6), "AAA", ["Star"]) == 0.0            # missed all of the last 5


def test_new_absence_keeps_full_boost():
    box = _box(0)
    raw = usage.factors(box, "AAA", ["Star"]).set_index(["player", "stat"]).factor
    lf = usage.league_factors(box, INJ, ["AAA"], {"AAA": "Team A"})
    assert lf[(_norm("Wing"), "pts")] == pytest.approx(raw[("Wing", "pts")], abs=1e-3)
    assert lf[(_norm("Wing"), "pts")] > 1.0


def test_old_absence_boost_is_scaled_down():
    box = _box(3)
    raw = usage.factors(box, "AAA", ["Star"]).set_index(["player", "stat"]).factor[("Wing", "pts")]
    lf = usage.league_factors(box, INJ, ["AAA"], {"AAA": "Team A"})[(_norm("Wing"), "pts")]
    assert 1.0 < lf < raw
    assert lf == pytest.approx(1 + (raw - 1) * 0.4, abs=1e-3)
    gone = usage.league_factors(_box(6), INJ, ["AAA"], {"AAA": "Team A"})
    assert all(v == 1.0 for v in gone.values())                          # fully in recent form: no boost


def test_clv_same_line_and_line_moves():
    picks = pd.DataFrame([
        dict(date="d", player="A", stat="pts", side="under", line=15.5, price=-102, result="W"),
        dict(date="d", player="B", stat="reb", side="under", line=4.5, price=110, result="L"),
        dict(date="d", player="C", stat="ast", side="over", line=10.5, price=110, result="L"),
        dict(date="d", player="D", stat="ast", side="over", line=5.5, price=-110, result="L"),
    ])
    snap = pd.DataFrame([
        dict(player="A", stat="pts", line=15.5, over=-105, under=-126),   # under got pricier: toward us
        dict(player="B", stat="reb", line=4.5, over=-130, under=120),     # under got cheaper: against us
        dict(player="C", stat="ast", line=9.5, over=-120, under=-105),    # line fell: against an over
    ])
    out = review.clv(picks, snap).set_index("player")
    assert "D" not in out.index                                          # not in the snapshot
    assert out.loc["A", "move"] > 5 and out.loc["B", "move"] < 0
    assert np.isnan(out.loc["C", "move"]) and out.loc["C", "line_move"] == -1.0
