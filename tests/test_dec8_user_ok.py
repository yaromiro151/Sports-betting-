"""Dec 8 rule changes the user approved: minimum stakes on pregame unders, threes from attempts,
per-100 "good defense" (trial), and game script in same-game parlays."""
import numpy as np
import pandas as pd

from sportsedge import props, staking


def test_pregame_under_stake_is_capped_at_minimum(monkeypatch):
    # pin the blend weight these caps were written under; the weekly learn moves the live one (Dec 21)
    monkeypatch.setattr(staking, "model_weight", lambda *a, **k: 0.2)
    under = staking.single(0.80, -110, bankroll=500, side="under")
    over = staking.single(0.80, -110, bankroll=500, side="over")
    live_under = staking.single(0.80, -110, bankroll=500, side="under", live=True)
    assert under["stake"] <= 5 < over["stake"]
    assert live_under["stake"] <= 5                # Dec 9 (user OK): every live bet is capped at 1%


def test_threes_from_attempts_ignores_a_cold_run():
    g = pd.DataFrame({"tpa": [7] * 20, "3pm": [3] * 15 + [0] * 5})
    old = 0.6 * g["3pm"].mean() + 0.4 * g["3pm"].tail(5).mean()   # the pre-Dec 8 makes model
    new = props.threes_base(g)
    assert new > old + 0.5                       # steady attempts: the cold run barely moves it
    assert abs(new - 7 * (45 + 0.364 * 60) / (140 + 60)) < 1e-9


def _row(gid, team, opp, pts, fga, oreb, tov, fta):
    return dict(game_id=gid, team=team, opp=opp, pts=pts, reb=40, ast=25, **{"3pm": 12}, tpa=35,
                fga=fga, fgm=40, fta=fta, oreb=oreb, tov=tov)


def test_good_defense_rank_is_per_100_possessions():
    # B plays slow: A scores 95 on 80 possessions against... A allows 95 on 80 (118.75 per 100),
    # B allows 100 on 100. Per game A looks stingier; per 100 B is.
    box = pd.DataFrame([_row("1", "A", "B", 100, 90, 10, 20, 0), _row("1", "B", "A", 95, 70, 10, 20, 0)])
    d = props.team_defense(box)
    assert d.loc["A", "pts_rank"] == 1 and d.loc["A", "pts100_rank"] == 2
    assert d.loc["B", "pts100_rank"] == 1


def test_parlay_script_penalises_legs_needing_opposite_scripts():
    dog_rb = dict(model_p=0.45, price=-110, mu=15.5, line=16.5, kind="rb_carries", sign=-1, k=0.05)
    fav_qb_att = dict(model_p=0.5, price=-110, mu=31, line=30.5, kind="qb_att", sign=1, k=0.02)
    fav_rb = dict(model_p=0.5, price=-110, mu=18, line=17.5, kind="rb_carries", sign=1, k=0.05)
    dog_qb_att = dict(model_p=0.5, price=-110, mu=33, line=32.5, kind="qb_att", sign=-1, k=0.02)
    def corr(a, b):   # joint script factor beyond each leg's own (mean-shift) factor
        f = lambda legs: staking.parlay_script(legs, 5.5)["script_factor"]
        return f([a, b]) / (f([a]) * f([b]))
    assert staking.parlay_script([dog_rb, fav_rb], 5.5)["conflict"]          # each RB needs his team ahead
    assert corr(dog_rb, fav_rb) < 0.97
    assert not staking.parlay_script([fav_rb, dog_qb_att], 5.5)["conflict"]  # both need SEA ahead
    assert corr(fav_rb, dog_qb_att) > 1.03
    assert staking.parlay_script([dog_rb], 5.5)["script_factor"] < 0.95     # a 5.5-point dog's RB loses carries


def test_parlay_script_neutral_legs_unchanged():
    legs = [dict(model_p=0.55, price=-120, mu=24, line=22.5, k=0.05),
            dict(model_p=0.55, price=-120, mu=7, line=6.5, k=0.09)]
    r = staking.parlay_script(legs, 3.0)
    assert abs(r["script_factor"] - 1) < 1e-9 and not r["conflict"]
