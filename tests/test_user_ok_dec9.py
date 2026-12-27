"""Dec 9 rule changes the user approved: foul-trouble minutes, threes recent weight 0.2, live stakes 1%,
NFL receivers from current-QB games, SD floor on QB attempts/completions."""
import pandas as pd

from sportsedge import live, nflprops, props, staking


def _season():
    return pd.DataFrame([dict(player="A", _n="a", game_date=f"2026-11-{d:02d}", min=34.0, pts=20.0, reb=8.0,
                              ast=4.0, starter=1, **{"3pm": 2.0}) for d in range(1, 11)])


def _row(fouls, starter=1):
    return pd.Series({"player": "A", "_n": "a", "team": "X", "min": 14.0, "pts": 8.0, "reb": 3.0, "ast": 1.0,
                      "3pm": 1.0, "starter": starter, "fouls": fouls})


def test_three_first_half_fouls_cut_starter_minutes():
    g = {"played": 24.0, "lead": 4}
    _, m0 = live.project(_row(0), _season(), g, "pts")
    _, m3 = live.project(_row(3), _season(), g, "pts")
    _, m3b = live.project(_row(3, starter=0), _season(), g, "pts")
    assert abs(m3 - live.FOUL_HALF_CUT * m0) < 1e-9
    assert m3b == m0                                   # evidence was for starters only


def test_four_fouls_late_no_cut_five_fouls_cut():
    g = {"played": 36.0, "lead": 4}
    _, m0 = live.project(_row(0), _season(), g, "pts")
    _, m4 = live.project(_row(4), _season(), g, "pts")
    _, m5 = live.project(_row(5), _season(), g, "pts")
    assert m4 == m0 and abs(m5 - live.FOUL_FIVE_CUT * m0) < 1e-9


def test_threes_recent_attempts_weighted_point_two():
    g = pd.DataFrame({"tpa": [8.0] * 15 + [4.0] * 5, "3pm": [3.0] * 20})
    pct = (60 + props.LEAGUE_3P * props.THREES_PRIOR) / (140 + props.THREES_PRIOR)
    assert abs(props.threes_base(g) - (0.8 * 7.0 + 0.2 * 4.0) * pct) < 1e-9


def test_live_stakes_capped_at_one_percent(monkeypatch):
    # pin the blend weight these caps were written under; the weekly learn moves the live one (Dec 21)
    monkeypatch.setattr(staking, "model_weight", lambda *a, **k: 0.2)
    assert staking.single(0.90, -110, bankroll=500, side="over", live=True)["stake"] <= 5
    assert staking.single(0.90, -110, bankroll=500, side="over")["stake"] == 10


def _nfl():
    base = dict(opp="NE", pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                targets=0, rec=0, rec_yds=0, tds=0, attempts=0, team="MIN")
    rows = []
    for wk in range(1, 9):
        qb = "Old Qb" if wk <= 4 else "New Qb"
        rows.append(dict(base, week=wk, player=qb, pos="QB", attempts=32, completions=21, pass_yds=230))
        rows.append(dict(base, week=wk, player="Star Wr", pos="WR", targets=12 if wk > 4 else 7,
                         rec=9 if wk > 4 else 4, rec_yds=110 if wk > 4 else 50))
    return pd.DataFrame(rows)


def _board(rows):
    return pd.DataFrame([dict(home="NE", away="MIN", commence="2026-12-11T01:15:00Z", **r) for r in rows])


def _inj():
    return pd.DataFrame(columns=["team", "player", "status", "comment"])


def test_receiver_history_uses_current_qb_games():
    b = _board([dict(player="Star Wr", stat="rec", line=7.5, over=-110, under=-110)])
    p = nflprops.price(b, _nfl(), pd.DataFrame(), _inj(), set()).iloc[0]
    assert p.season == 9.0 and p.games == 4


def test_receiver_history_full_when_new_qb_has_under_three_games():
    w = _nfl()[_nfl().week <= 6]          # New Qb has 2 games: keep everything
    b = _board([dict(player="Star Wr", stat="rec", line=7.5, over=-110, under=-110)])
    p = nflprops.price(b, w, pd.DataFrame(), _inj(), set()).iloc[0]
    assert p.games == 6


def test_qb_attempts_sd_floor():
    w = _nfl()
    w.loc[w.player == "New Qb", "attempts"] = [24, 22, 25, 24]
    b = _board([dict(player="New Qb", stat="pass_att", line=28.5, over=-110, under=-110)])
    p = nflprops.price(b, w, pd.DataFrame(), _inj(), set()).iloc[0]
    assert 0.05 < p.model_over < 0.40        # was ~0.000 with a 2.5-attempt SD


import pytest as _pytest


@_pytest.fixture(autouse=True)
def _pre_blend_minutes(monkeypatch):
    """These tests cover the minutes rules from before the Dec 11 halftime blend (user OK Dec 11)."""
    from sportsedge import live as _live
    monkeypatch.setattr(_live, "HT_MINUTES_BLEND", False)
