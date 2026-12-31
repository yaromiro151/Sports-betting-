"""Dec 31 (user OK Dec 30: "Yes to replace current nba projections"): the new pregame projection, sportsedge/projection.py."""
import numpy as np
import pandas as pd
import pytest

from sportsedge import live, preflight as PF, projection as J, props

TEAMS = ["AAA", "BBB", "CCC", "DDD"]


def _box(days=16, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(days):
        order = TEAMS if d % 2 else ["AAA", "CCC", "BBB", "DDD"]
        for g, (a, h) in enumerate([(order[0], order[1]), (order[2], order[3])]):
            for team, opp in ((a, h), (h, a)):
                for i in range(9):
                    lvl = [26, 20, 16, 13, 11, 9, 7, 5, 4][i]
                    fga = max(1, int(rng.poisson(lvl * .75)))
                    tpa = int(rng.binomial(fga, .4))
                    rows.append(dict(game_id=f"{d}-{g}", game_date=f"2026-11-{d + 1:02d}", team=team, opp=opp, home=int(team == h),
                                     player=f"{team} P{i}", pid=f"{team}{i}", starter=int(i < 5), min=36 - 3 * i,
                                     pts=int(rng.poisson(lvl)), reb=int(rng.poisson(6 - i * .4)), ast=int(rng.poisson(4 - i * .3)),
                                     tpa=tpa, fga=fga, fgm=int(rng.binomial(fga, .46)), fta=3, ftm=2, oreb=1, tov=2,
                                     **{"3pm": int(rng.binomial(tpa, .36))}))
    return pd.DataFrame(rows)


PRIOR = pd.DataFrame([dict(pid="AAA0", player="AAA P0", n=70, min=34.0, pts=27.0, reb=6.0, ast=4.0, **{"3pm": 2.5})])
DAY = "2026-11-16"


def test_saved_weights_are_complete():
    for s in J.STATS:
        w = J.weights()[s]
        assert set(w["coef"]) == set(w["mean"]) == set(w["sd"]) == set(J.names(s))
        assert 0.02 < J.spread(s) < 0.4
    p = J.load_prior(2027)
    assert len(p) > 400 and p.pid.is_unique and {"n", "min", *J.STATS} <= set(p.columns)
    assert J.season_of("2026-12-31") == J.season_of("2027-02-01") == J.season_of("2026-10-21") == 2027


def test_no_peeking_and_tonight_equals_training():
    """The same game priced as "tonight" (no stats yet, box as of that morning) and as a past game must get the same numbers."""
    box = _box()
    box = box[~((box.game_date == DAY) & (box.player == "AAA P1"))]           # AAA P1 sits that night
    train = J.features(box, PRIOR)
    train = train[train.game_date == DAY]
    games = [(x.opp, x.team) for x in box[(box.game_date == DAY) & (box.home == 1)][["team", "opp"]].drop_duplicates().itertuples()]
    live_ = J.project(box[box.game_date < DAY], games, DAY, {"AAA1"}, PRIOR).set_index("pid")
    assert len(live_) == len(train) == 35
    for s in J.STATS:
        mu, _ = J.predict(train, s)
        mu.index = train.pid
        pd.testing.assert_series_equal(live_[s].sort_index(), mu.sort_index(), check_names=False)
    changed = box.copy()
    changed.loc[changed.game_date == DAY, ["pts", "reb", "ast", "3pm", "min", "fga"]] += 9     # tonight's own result can't matter
    again = J.features(changed, PRIOR)
    pd.testing.assert_series_equal(J.predict(again[again.game_date == DAY], "pts")[0].reset_index(drop=True),
                                   J.predict(train, "pts")[0].reset_index(drop=True))


def test_teammate_out_raises_and_out_player_is_not_projected():
    box = _box()[lambda d: d.game_date < DAY]
    full = J.project(box, [("AAA", "BBB")], DAY, set(), PRIOR).set_index("pid")
    out = J.project(box, [("AAA", "BBB")], DAY, {"AAA0"}, PRIOR).set_index("pid")
    assert "AAA0" in full.index and "AAA0" not in out.index
    assert out.pts["AAA1"] > full.pts["AAA1"] and out.pts_out["AAA1"] > full.pts_out["AAA1"]
    assert out.nout["AAA1"] == 1 and out.nout["BBB1"] == 0
    assert set(full.team) == {"AAA", "BBB"}


def test_player_traded_today_is_priced_from_his_average():
    """His last box score is for a team that isn't playing; DK lists him with his new one."""
    box = _box()[lambda d: d.game_date < DAY]
    p = J.project(box, [("AAA", "BBB")], DAY, set(), PRIOR, listed={"CCC0"}).set_index("pid")
    assert p.team["CCC0"] == "?" and p.pts_out["CCC0"] == pytest.approx(1.0, abs=.05)
    assert 0.75 < p.pts["CCC0"] / box[box.pid == "CCC0"].pts.mean() < 1.25


def _board(player="AAA P0", stat="pts", line=24.5):
    return pd.DataFrame([dict(commence="2026-11-17T00:10:00Z", player=player, stat=stat, line=line, over=-110, under=-110,
                              away="AAA", home="BBB")])


def test_price_board_uses_the_new_projection(monkeypatch):
    monkeypatch.setattr(J, "load_prior", lambda season: PRIOR)
    box = _box()
    d = props.team_defense(box)
    assert props.board_day(_board(), box) == DAY                               # 00:10Z on the 17th is still the 16th in New York
    r = props.price_board(_board(), box, d, set(), set(), set()).iloc[0]
    want = J.project(box[box.game_date < DAY], [("AAA", "BBB")], DAY, set(), PRIOR).set_index("pid").pts["AAA0"]
    assert r.mu == pytest.approx(want, abs=.051) and r.k == J.spread("pts")
    assert r.model_over == pytest.approx(props.prob_at_least(want, J.spread("pts"), 25), abs=.001)
    ghost = pd.concat([box, box.head(1).assign(player="Never Played", pid="zz", min=0, pts=0)])
    assert props.price_board(_board("Never Played"), ghost, d, set(), set(), set()).empty


def test_halftime_model_keeps_its_own_spread():
    assert live.DISP == {"pts": 0.05, "reb": 0.06, "ast": 0.09, "3pm": 0.18}


def test_streak_checks_read_the_new_projection():
    cold = pd.DataFrame({"pts": [20] * 12 + [14] * 5})
    row = dict(stat="pts", mu=17.0, line=18.5, over=-110, under=-110)
    assert PF.season_base_edge(cold, row) is not None                          # an old board: the cold run is the edge
    new = PF.season_base_edge(cold, dict(row, k=0.19))                         # still a WARN, re-priced on the new numbers
    assert new and "mu 17.9" in new and "2026-27" in new
    m = pd.DataFrame([dict(k=0.19)])
    msg = "cold run (points): 4.0 a game last 5 vs 7.0 season; after cold runs scoring came in 18% above the model's base"
    assert PF._cold_text(msg, m).startswith("cold run (points): 4.0") and "18%" not in PF._cold_text(msg, m)
    assert PF._cold_text(msg, pd.DataFrame()) == msg == PF._cold_text(msg, pd.DataFrame([dict(mu=3)]))
    assert not PF._new_model(dict(row, k=float("nan"))) and not PF._new_model(row)
    hot = pd.DataFrame({"pts": [10] * 12 + [16] * 5})
    msg = PF.hot_base_edge(hot, dict(stat="pts", mu=12.0, line=11.5, over=-110, under=-110, k=0.19))
    assert msg and "2026-27" in msg
