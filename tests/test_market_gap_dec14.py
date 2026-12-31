"""Dec 14 (user OK): market-gap study fixes. 1) a big usage boost is dropped on a player already running hot;
2) preflight BLOCKs pregame overs with a hot run plus an injury boost; 3) shadow log of assists/rebounds overs
where the model sits 20%+ above the line."""
import pandas as pd
import pytest

from sportsedge import preflight as PF, props, shadow


def _box(last5_ast: float):
    rows = []
    for g in range(12):
        hot = g >= 7
        for team, opp in (("AAA", "BBB"), ("BBB", "AAA")):
            for name, ast in ((f"{team} Guard", last5_ast if (hot and team == "AAA") else 6.0), (f"{team} Big", 2.0)):
                rows.append(dict(pid=name, game_id=str(g), game_date=f"2026-11-{g + 1:02d}", team=team, opp=opp, player=name,
                                 min=34, pts=20, reb=5, ast=ast, **{"3pm": 2}, tpa=6, fga=15, fgm=7, fta=4, oreb=1,
                                 tov=2, starter=True))
    return pd.DataFrame(rows)


def _board():
    return pd.DataFrame([dict(player="AAA Guard", stat="ast", line=6.5, over=-110, under=-110,
                              home="AAA", away="BBB")])


def _price(box, boost):
    d = props.team_defense(box)
    uf = {(props._norm("AAA Guard"), "ast"): boost}
    return props.price_board(_board(), box, d, set(), set(), set(), usage_factors=uf).iloc[0]


# Dec 31: the board prices from projection.py; the old formula and its boost rule live on in `mu_old`, the comparison column.
def test_big_boost_dropped_when_already_hot():
    hot = _box(9.0)                                    # last 5 at 9 vs a season of 7.25: 1.24x
    r = _price(hot, 1.10)
    assert r.usage_raw == pytest.approx(1.10)
    assert r.mu_old == pytest.approx(_price(hot, 1.0).mu_old)


def test_boost_kept_when_not_hot_or_small():
    flat = _box(6.0)
    assert _price(flat, 1.10).mu_old > _price(flat, 1.0).mu_old
    assert _price(_box(9.0), 1.03).mu_old > _price(_box(9.0), 1.0).mu_old      # small boosts were accurate with the boost


def test_old_usage_layer_no_longer_moves_the_projection():
    """Absences count once: inside projection.py. The usage layer only feeds the hot-run-plus-boost BLOCK."""
    flat = _box(6.0)
    assert _price(flat, 1.20).mu == _price(flat, 1.0).mu


def _g(last5, season_rest=6.0, n=15):
    vals = [season_rest] * (n - 5) + [last5] * 5
    return pd.DataFrame({"game_date": [f"2026-11-{i + 1:02d}" for i in range(n)], "ast": vals})


def test_preflight_blocks_hot_run_plus_boost():
    g = _g(11.0)                                       # last 5 at 11 vs season 7.67: 1.43x
    assert PF.hot_boost_block(g, dict(stat="ast", usage_raw=1.072, usage=1.0))
    assert PF.hot_boost_block(g, dict(stat="ast", usage=1.072))          # old boards: no usage_raw column
    assert PF.hot_boost_block(g, dict(stat="ast", usage_raw=1.03)) is None
    assert PF.hot_boost_block(_g(7.0), dict(stat="ast", usage_raw=1.10)) is None   # not hot


def test_shadow_log_grade_report(tmp_path, monkeypatch):
    monkeypatch.setattr(shadow, "PATH", tmp_path / "shadow.csv")
    priced = pd.DataFrame([
        dict(matchup="A @ B", player="Gap Guard", team="B", stat="ast", line=6.5, over=-110, under=-110, mu=8.5,
             season=7.0, l5=7.5, usage=1.0, usage_raw=1.0, model_over=0.7, cons_over=0.53),
        dict(matchup="A @ B", player="Hot Boost", team="B", stat="reb", line=5.5, over=+100, under=-120, mu=7.0,
             season=5.0, l5=7.0, usage=1.0, usage_raw=1.08, model_over=0.68, cons_over=0.5),
        dict(matchup="A @ B", player="Close", team="B", stat="ast", line=6.5, over=-110, under=-110, mu=7.0,
             season=7.0, l5=7.0, usage=1.0, usage_raw=1.0, model_over=0.55, cons_over=0.5),
        dict(matchup="A @ B", player="Scorer", team="B", stat="pts", line=20.5, over=-110, under=-110, mu=30.0,
             season=25.0, l5=25.0, usage=1.0, usage_raw=1.0, model_over=0.8, cons_over=0.5),
    ])
    rows = shadow.log(priced, "2026-12-15")
    assert sorted(rows.player) == ["Gap Guard", "Hot Boost"]            # 1.2x+ gaps, assists and rebounds only
    assert bool(rows.set_index("player").loc["Gap Guard", "clean"]) is True
    assert bool(rows.set_index("player").loc["Hot Boost", "clean"]) is False
    shadow.log(priced, "2026-12-15")
    assert len(shadow.load()) == 2                                       # logged once
    box = pd.DataFrame([dict(player="Gap Guard", game_date="2026-12-15", min=30, ast=9, reb=3),
                        dict(player="Hot Boost", game_date="2026-12-15", min=0, ast=0, reb=0)])
    d = shadow.grade(box).set_index("player")
    assert d.loc["Gap Guard", "result"] == "W" and d.loc["Gap Guard", "profit"] == pytest.approx(0.909, abs=1e-3)
    assert d.loc["Hot Boost", "result"] == "V"                           # DNP
    rep = shadow.report()
    assert rep.n.sum() == 1 and rep.roi.iloc[0] == pytest.approx(0.909, abs=1e-3)
