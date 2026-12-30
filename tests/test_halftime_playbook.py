"""Dec 10 review: the halftime playbook (1,505 halftime and late-2nd-quarter lines, Nov 25 - Dec 8)."""
import pandas as pd

from sportsedge import live as L
from sportsedge import preflight as PF


def _row(**kw):
    r = dict(stale=False, game="NY @ CHA (Halftime, 55-52)", player="Bench Shooter", team="NY", stat="3pm",
             line=1.5, over=-115, under=-115, now=1.0, mins=10.0, mins_left=12.0, need=1.0, exp_left=1.4,
             model_over=0.70, edge_over=0.165, edge_under=-0.2, rule10=False, role=True, heat=1.0, hot=False,
             pf=1.0, period=2)
    r.update(kw)
    return r


def test_team_lead_from_column_or_game_text():
    assert L.team_lead_of(_row()) == 3                                   # NY is away: 55-52
    assert L.team_lead_of(_row(team="CHA")) == -3
    assert L.team_lead_of(_row(team_lead=-7.0)) == -7                    # the column wins when present
    assert L.team_lead_of(_row(game="NY @ CHA (8:12 - 2nd, 40-31)", team="CHA")) == -9


def test_close_game_bench_threes_pass_and_rank_first():
    df = pd.DataFrame([_row(player="Starter Scorer", stat="pts", role=False, line=20.5, now=12.0, need=9.0,
                            exp_left=10.5, edge_over=0.12),
                       _row()])
    out = L.halftime_playbook(df)
    assert out.ht_ok.all()
    assert list(out.player) == ["Bench Shooter", "Starter Scorer"]         # tier 1 before tier 4
    assert list(out.ht_tier) == [1, 4]


def test_each_losing_halftime_spot_fails():
    cases = {
        "team up": _row(game="NY @ CHA (Halftime, 60-50)"),               # up 10
        "team down": _row(game="NY @ CHA (Halftime, 45-56)"),             # down 11
        "projection": _row(need=3.0, exp_left=1.4),
        "assist": _row(stat="ast"),
        "rung high": _row(stat="reb", need=3.0, exp_left=4.2),
        "+111 to +150": _row(over=125),
        "live minimum": _row(edge_over=0.06),
    }
    for key, r in cases.items():
        why = L.halftime_why(r)
        assert why and any(key in w for w in why), (key, why)
    assert L.halftime_why(_row()) == []
    assert L.halftime_why(_row(game="NY @ CHA (Halftime, 50-55)")) == []  # down 5 is still close


def _pick(side="over", stat="3pm", line=1.5):
    return pd.Series(dict(player="Bench Shooter", stat=stat, side=side, line=line))


def test_preflight_blocks_halftime_unders_and_playbook_misses():
    res = PF.live_checks(_pick(side="under"), _row())
    assert any(lvl == "BLOCK" and "live unders lost" in m for lvl, m in res)
    res = PF.live_checks(_pick(), _row(game="NY @ CHA (Halftime, 63-48)", edge_over=0.2, model_over=0.735))
    assert any(lvl == "BLOCK" and "halftime playbook: team up 15" in m for lvl, m in res)
    res = PF.live_checks(_pick(), _row(game="NY @ CHA (Halftime, 48-55)", edge_over=0.2, model_over=0.735))
    assert any(lvl == "BLOCK" and "halftime playbook: team down 7" in m for lvl, m in res)
    res = PF.live_checks(_pick(), _row())
    assert not any(lvl == "BLOCK" for lvl, m in res)
    # second half: the playbook doesn't apply (it was measured on first-half snapshots only)
    res = PF.live_checks(_pick(), _row(game="NY @ CHA (End of 3rd, 90-75)", period=3, model_over=0.735))
    assert not any("halftime playbook" in m for _, m in res)


NAMES = {"NY": "New York Knicks", "CHA": "Charlotte Hornets"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])


def _box():
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    return pd.DataFrame([dict(game_date=d, team="NY", player="Bench Shooter", min=24, pts=9, reb=2, ast=1, starter=0,
                              **{"3pm": 1.6}) for d in dates])


def _pregame():
    return pd.DataFrame([dict(player="Bench Shooter", stat="3pm", line=1.5, over=-120, under=-105, mu=1.6, season=1.6,
                              model_over=0.55, rule_ok=False, rule_note="role player", mkt_ok_o=True, mkt_ok_u=True)])


def _live_pick():
    return pd.DataFrame([dict(source="extra", sport="nba", game="NY @ CHA", player="Bench Shooter", stat="3pm",
                              side="over", line=1.5)])


def test_pregame_rule_waived_for_halftime_playbook_overs_after_the_user_ok(monkeypatch):
    assert PF.HT_PREGAME_RULE_WAIVED is True                                  # user OK, Dec 10
    snap = pd.DataFrame([_row()])
    monkeypatch.setattr(PF, "HT_PREGAME_RULE_WAIVED", False)
    res = PF.nba_checks(_live_pick(), _pregame(), _box(), NO_INJ, NAMES, live=snap)
    assert any(lvl == "BLOCK" and "pregame rule: role player" in m for lvl, m in res[0][2])
    monkeypatch.setattr(PF, "HT_PREGAME_RULE_WAIVED", True)
    res = PF.nba_checks(_live_pick(), _pregame(), _box(), NO_INJ, NAMES, live=snap)
    assert any(lvl == "WARN" and "waived for halftime" in m for lvl, m in res[0][2])
    assert not any(lvl == "BLOCK" for lvl, _ in res[0][2])
    # a line that misses the playbook keeps the pregame BLOCK even with the waiver
    snap = pd.DataFrame([_row(game="NY @ CHA (Halftime, 66-50)")])
    res = PF.nba_checks(_live_pick(), _pregame(), _box(), NO_INJ, NAMES, live=snap)
    assert any(lvl == "BLOCK" and "pregame rule: role player" in m for lvl, m in res[0][2])


def test_halftime_run_filters_teams_and_first_half(tmp_path, monkeypatch):
    from sportsedge import halftime as HT
    monkeypatch.setattr(HT, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    priced = pd.DataFrame([_row(), _row(player="Other Game", team="LAL", game="UTAH @ LAL (Halftime, 50-50)"),
                           _row(player="Second Half", period=3)])
    res = HT.run(["NY", "CHA"], "t", date="2026-12-10", min_edge=0.99, priced=priced)
    assert list(res["board"].player) == ["Bench Shooter"]
    assert res["picks"].empty and res["snapshot"].exists()
    # pin the blend weight: the weekly learn changes history/learned.json (0.30 -> 0.20 on Dec 14)
    from sportsedge import staking
    monkeypatch.setattr(staking, "model_weight", lambda *a, **k: 0.3)
    staked = HT.stakes(pd.DataFrame([_row(model_over=0.72, over=-130, under=100)]))
    assert staked.stake.iloc[0] == 5


def test_pregame_market_block_is_a_warn_for_halftime_playbook_overs(monkeypatch):
    pre = _pregame().assign(rule_ok=True, mkt_ok_o=False)
    snap = pd.DataFrame([_row()])
    res = PF.nba_checks(_live_pick(), pre, _box(), NO_INJ, NAMES, live=snap)
    assert any(lvl == "WARN" and "pregame market check" in m and "user Dec 10" in m for lvl, m in res[0][2])
    assert not any(lvl == "BLOCK" for lvl, _ in res[0][2])
    monkeypatch.setattr(PF, "HT_PREGAME_MARKET_WAIVED", False)
    res = PF.nba_checks(_live_pick(), pre, _box(), NO_INJ, NAMES, live=snap)
    assert any(lvl == "BLOCK" and "pregame market check" in m for lvl, m in res[0][2])
    # a line that misses the playbook keeps the block
    monkeypatch.setattr(PF, "HT_PREGAME_MARKET_WAIVED", True)
    res = PF.nba_checks(_live_pick(), pre, _box(), NO_INJ, NAMES, live=pd.DataFrame([_row(game="NY @ CHA (Halftime, 66-50)")]))
    assert any(lvl == "BLOCK" and "pregame market check" in m for lvl, m in res[0][2])


def _season_min(mins=30.0):
    return pd.DataFrame([dict(player="A", _n="a", game_date=f"2026-11-{d:02d}", min=mins, pts=15.0, reb=5.0, ast=3.0,
                              **{"3pm": 2.0}) for d in range(1, 11)])


def _r(m, starter, fouls=0.0):
    return pd.Series({"player": "A", "_n": "a", "team": "X", "min": m, "pts": 6.0, "reb": 2.0, "ast": 1.0,
                      "3pm": 1.0, "starter": starter, "fouls": fouls})


def test_halftime_minutes_blend_user_ok_dec11():
    g = {"played": 24.0, "lead": 3}
    season = _season_min(30.0)
    # bench player at half his usual pace (7.5 of a usual 15 per half): 0.2 x 30 + 0.8 x 15 x 0.975 = 17.7 total
    _, ml = L.project(_r(7.5, 0), season, g, "pts")
    assert abs(ml - (0.2 * 30 + 0.8 * 15 * 0.975 - 7.5)) < 1e-9
    # starter on pace: 0.3 x 30 + 0.7 x 30 x 1.025 = 30.5 total
    _, ml = L.project(_r(15.0, 1), season, g, "pts")
    assert abs(ml - (0.3 * 30 + 0.7 * 30 * 1.025 - 15.0)) < 1e-9
    # no extra foul cut inside the blend window
    _, m0 = L.project(_r(12.0, 1, 0), season, g, "pts")
    _, m3 = L.project(_r(12.0, 1, 3), season, g, "pts")
    assert m0 == m3
    # outside the window (3rd quarter) the old rules apply
    _, mq3 = L.project(_r(20.0, 1), season, {"played": 30.0, "lead": 3}, "pts")
    assert abs(mq3 - (30.0 - 20.0)) < 1e-9
    note = PF.foul_note(dict(pf=3.0, period=2, mins_left=12.0, starter=1))
    assert "halftime minutes blend" in note and "don't cut them again" in note


def test_blowout_cut_applies_in_late_q2_blend_window_mistake57():
    season = _season_min(30.0)
    _, late_q2 = L.project(_r(11.0, 1), season, {"played": 21.2, "lead": 24}, "pts")
    _, close = L.project(_r(11.0, 1), season, {"played": 21.2, "lead": 3}, "pts")
    assert abs(late_q2 - close * 0.85) < 1e-9
    # bench players are not cut
    _, b24 = L.project(_r(11.0, 0), season, {"played": 21.2, "lead": 24}, "pts")
    _, b3 = L.project(_r(11.0, 0), season, {"played": 21.2, "lead": 3}, "pts")
    assert b24 == b3
