import pandas as pd

from sportsedge import preflight as PF


def _nfl_weekly():
    rows = []
    for wk in range(1, 7):
        z = dict(opp="CIN", week=wk, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                 targets=0, rec=0, rec_yds=0, tds=0, attempts=0)
        rows.append({**z, "player": "Old Starter", "pos": "QB", "team": "NO", "attempts": 36, "completions": 24})
        rows.append({**z, "player": "Wide Out", "pos": "WR", "team": "NO", "targets": 10, "rec": 7, "rec_yds": 85})
    return pd.DataFrame(rows)


def _pick(**k):
    base = dict(source="mine", sport="nfl", game="GB @ NO", player="Wide Out", stat="rec", side="over", line=6.5)
    return pd.DataFrame([{**base, **k}])


def _priced(**k):
    base = dict(player="Wide Out", stat="rec", line=6.5, over=-110, under=-110, mu=7.0, season=7.0,
                model_over=0.58, rule_ok=True, note="", mkt_ok_o=True, mkt_ok_u=True)
    return pd.DataFrame([{**base, **k}])


def _verdict(res):
    return max((lvl for lvl, _ in res[0][2]), key=PF.RANK.get, default="PASS")


def test_nfl_qb_change_blocks():
    inj = pd.DataFrame([dict(team="x", player="Old Starter", status="Out")])
    res = PF.nfl_checks(_pick(), _priced(), _nfl_weekly(), inj, set())
    assert _verdict(res) == "BLOCK" and any("QB change" in m for _, m in res[0][2])


def _pin_weight(monkeypatch, w=0.3):
    """The shrunk-edge check reads the learned model weight; pin it so a learn run can't flip these tests."""
    monkeypatch.setattr("sportsedge.staking._ENV_WEIGHT", None)
    monkeypatch.setattr("sportsedge.learn.load", lambda: {"model_weight": w, "disabled": [], "stake_mult": 1.0})


def test_nfl_clean_pick_passes(monkeypatch):
    _pin_weight(monkeypatch)
    # clean = a real edge too: 65% at -110 shrinks to +2.1% (58% would be +0.0%, under the 1.5% bar)
    res = PF.nfl_checks(_pick(), _priced(model_over=0.65), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]),
                        set())
    assert _verdict(res) == "PASS"


def test_nfl_wrong_team_and_weather_and_market():
    p = _pick(game="SF @ NYG")
    res = PF.nfl_checks(p, _priced(), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert any("plays for NO" in m for _, m in res[0][2])
    res = PF.nfl_checks(_pick(), _priced(), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), {"NO"})
    assert any("weather" in m for _, m in res[0][2])
    res = PF.nfl_checks(_pick(), _priced(mkt_ok_o=False), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert any("market check" in m for _, m in res[0][2])


def test_nfl_model_far_from_line_blocks():
    res = PF.nfl_checks(_pick(stat="rec_yds", line=84.5, side="under"),
                        _priced(stat="rec_yds", line=84.5, mu=44.0, season=70.0, model_over=0.3),
                        _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert _verdict(res) == "BLOCK" and any("data error" in m for _, m in res[0][2])


def _nba_box(mins_recent=20):
    rows = []
    dates = pd.date_range("2026-11-01", periods=10, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        m = mins_recent if i >= 7 else 20
        rows.append(dict(game_date=d, team="UTAH", player="Bench Guy", min=m, pts=11, reb=3, ast=2))
        rows.append(dict(game_date=d, team="UTAH", player="Big Starter", min=32, pts=20, reb=8, ast=3))
    return pd.DataFrame(rows)


def _nba_pick():
    return pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Bench Guy", stat="pts",
                              side="under", line=11.5)])


def _nba_priced():
    return pd.DataFrame([dict(player="Bench Guy", stat="pts", line=11.5, over=-110, under=-110, mu=10.5,
                              season=11.0, model_over=0.42, rule_ok=False, rule_note="role player",
                              mkt_ok_o=True, mkt_ok_u=True)])


NAMES = {"UTAH": "Utah Jazz", "MIL": "Milwaukee Bucks"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])


def test_nba_role_change_blocks():
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(mins_recent=30), NO_INJ, NAMES)
    assert _verdict(res) == "BLOCK" and any("role changed" in m for _, m in res[0][2])


def test_nba_questionable_teammate_waits():
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Big Starter", status="Questionable")])
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(), inj, NAMES)
    assert _verdict(res) == "WAIT"


def test_nba_clean_under_passes(monkeypatch):
    _pin_weight(monkeypatch)
    res = PF.nba_checks(_nba_pick(), _nba_priced().assign(model_over=0.35), _nba_box(), NO_INJ, NAMES)
    assert _verdict(res) == "PASS"


# ---- Dec 8 audit (MISTAKES #17, #18)

def _dec8_box(cold=True, early_exit=True):
    """12 UTAH games. Cold Scorer: 10 pts a game, 4 over the last 5 when cold, same 9 shots throughout.
    Hurt Wing: 20 min for 5 games, 28 for 6, then 4 in the last game when he got hurt (season average 22.7)."""
    rows = []
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        pts = 4 if (cold and i >= 7) else 10
        rows.append(dict(game_date=d, team="UTAH", player="Cold Scorer", min=26, pts=pts, fga=9, reb=3, ast=2,
                         starter=1))
        wing = 20 if i < 5 else 28
        if early_exit and i == len(dates) - 1:
            wing = 4
        rows.append(dict(game_date=d, team="UTAH", player="Hurt Wing", min=wing, pts=9, fga=7, reb=4, ast=1, starter=0))
        rows.append(dict(game_date=d, team="UTAH", player="Big Starter", min=32, pts=20, fga=15, reb=8, ast=3,
                         starter=1))
    return pd.DataFrame(rows)


def _dec8_pick(stat="pts", side="under", line=7.5):
    return pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Cold Scorer", stat=stat,
                              side=side, line=line)])


def _dec8_priced(stat="pts", line=7.5):
    return pd.DataFrame([dict(player="Cold Scorer", stat=stat, line=line, over=-110, under=-110, mu=7.4, season=7.5,
                              model_over=0.45, rule_ok=False, rule_note="role player", mkt_ok_o=True, mkt_ok_u=True)])


def test_cold_points_under_warns():
    """#17, Flemings U7.5 pts: 2, 4, 2, 11, 4 against 7.0 a game on steady shots. Cold runs regress (18%, 169 games)."""
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), _dec8_box(cold=True), NO_INJ, NAMES)[0][2]]
    assert any("cold run (points)" in m for m in msgs)
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), _dec8_box(cold=False), NO_INJ, NAMES)[0][2]]
    assert not any("cold run" in m for m in msgs)
    # unders only, and only points
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(side="over"), _dec8_priced(), _dec8_box(), NO_INJ, NAMES)[0][2]]
    assert not any("cold run (points)" in m for m in msgs)
    assert PF.cold_points(_dec8_box(cold=True).query("player == 'Cold Scorer'")) is not None
    assert PF.cold_points(_dec8_box(cold=True).query("player == 'Cold Scorer'").head(9)) is None   # < 10 games


def test_cold_rebounds_under_warns():
    """#32 (Dec 11), Pritchard U2.5 reb: 2, 1, 3, 1, 2 over his last 5 against 2.9 a game. After cold rebound runs
    the next game came in 17% above the model's base (212 player-games), so the cold run is not a reason."""
    box = _dec8_box(cold=False, early_exit=False)
    cold = box.copy()
    m = cold.player == "Cold Scorer"
    cold.loc[m, "reb"] = 4
    cold.loc[cold[m].index[-5:], "reb"] = 1                     # season 2.75, last 5 1.0 (0.36x)
    pick, priced = _dec8_pick(stat="reb", line=2.5), _dec8_priced(stat="reb", line=2.5)
    msgs = [m for _, m in PF.nba_checks(pick, priced, cold, NO_INJ, NAMES)[0][2]]
    assert any("cold run (rebounds)" in m for m in msgs)
    # steady rebounder (3 a game throughout): no WARN
    msgs = [m for _, m in PF.nba_checks(pick, priced, box, NO_INJ, NAMES)[0][2]]
    assert not any("cold run" in m for m in msgs)
    # overs, and other stats, are not flagged by this check
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(stat="reb", side="over", line=2.5), priced, cold, NO_INJ,
                                        NAMES)[0][2]]
    assert not any("cold run (rebounds)" in m for m in msgs)
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), cold, NO_INJ, NAMES)[0][2]]
    assert not any("cold run (rebounds)" in m for m in msgs)
    # the real Pritchard log (24 games) fires; fewer than 10 games or a season under 2 rebounds doesn't
    real = pd.DataFrame({"reb": [4, 1, 1, 2, 3, 7, 3, 1, 6, 5, 6, 1, 1, 4, 1, 6, 1, 4, 3, 2, 1, 3, 1, 2]})
    assert PF.cold_rebounds(real) is not None
    assert PF.cold_rebounds(cold[m].head(9)) is None
    assert PF.cold_rebounds(pd.DataFrame({"reb": [2, 2, 2, 2, 2, 2, 2, 0, 0, 0, 0, 0]})) is None   # season 1.2
    # a moderate dip (0.8x) is not a cold run
    assert PF.cold_rebounds(pd.DataFrame({"reb": [5] * 10 + [4] * 5})) is None


def test_fresh_absence_survives_an_early_exit():
    """#18, Dort: hurt 4 minutes into ATL's last game, season average 24.5 (< 25), 28 a game before. The check must
    still call him a fresh absence; the median of his last 10 games ignores the exit."""
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Hurt Wing", status="Out")])
    box = _dec8_box(cold=False, early_exit=True)
    wing = box[box.player == "Hurt Wing"]
    assert wing["min"].mean() < 25 and PF.regular_minutes(wing) >= 25
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), box, inj, NAMES)[0][2]]
    assert any("fresh absence: Hurt Wing" in m for m in msgs)
    # questionable instead of out: WAIT (he played the last game, 20+ min by the same measure)
    inj_q = inj.assign(status="Questionable")
    res = PF.nba_checks(_dec8_pick(), _dec8_priced(), box, inj_q, NAMES)
    assert _verdict(res) == "WAIT"
    # a steady 22-minute bench player is still below the fresh-absence bar (the change only adds real cases)
    steady = box.assign(min=box["min"].where(box.player != "Hurt Wing", 22))
    msgs = [m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), steady, inj, NAMES)[0][2]]
    assert not any("fresh absence" in m for m in msgs)


# ---- Dec 8 5:30 PM re-price (MISTAKES #19): quote the staking function's edge and stake, not a hand blend

def _threes_row(over, under, model_over):
    return pd.DataFrame([dict(player="Bench Guy", stat="3pm", line=2.5, over=over, under=under, mu=2.3, season=2.6,
                              model_over=model_over, rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)])


def _threes_pick(side="under"):
    return pd.DataFrame([dict(source="extra", sport="nba", game="MIL @ UTAH", player="Bench Guy", stat="3pm",
                              side=side, line=2.5)])


def test_shrunk_edge_under_the_bar_warns_with_the_function_numbers(monkeypatch):
    """Tatum U2.5 threes at DK -103 (over -127), model under 61.2%: proposed at +3.2% and $4 from a blend toward
    Pinnacle's fair price. staking.single (blend with DK's own no-vig) gives p 0.517, +0.9%."""
    _pin_weight(monkeypatch)
    row = _threes_row(-127, -103, 0.388)
    s = PF.stake_check(row.iloc[0].to_dict(), "under")
    assert s["p_shrunk"] == 0.517 and s["edge"] == 0.009
    res = PF.nba_checks(_threes_pick(), row, _nba_box(), NO_INJ, NAMES)
    msgs = [m for lvl, m in res[0][2] if lvl == "WARN"]
    assert _verdict(res) == "WARN" and any("shrunk edge +0.9%" in m and "1.5% bar" in m for m in msgs)
    # White U2.5 threes at 11:47 (-168, over +127, model 76.5%): +1.4%, dropped by hand on the same bar
    res = PF.nba_checks(_threes_pick(), _threes_row(127, -168, 0.235), _nba_box(), NO_INJ, NAMES)
    assert any("shrunk edge +1.4%" in m for _, m in res[0][2])


def test_shrunk_edge_at_or_over_the_bar_is_quiet(monkeypatch):
    """Flemings U0.5 threes at +109 (over -143), model under 60.8%: +1.8%, placed at $4. No shrunk-edge line."""
    _pin_weight(monkeypatch)
    row = _threes_row(-143, 109, 0.392)
    assert PF.stake_check(row.iloc[0].to_dict(), "under")["edge"] == 0.018
    res = PF.nba_checks(_threes_pick(), row, _nba_box(), NO_INJ, NAMES)
    assert not any("shrunk edge" in m for _, m in res[0][2])
    # one-sided board (no under price): falls back to the typical margin instead of failing
    one = _threes_row(-127, float("nan"), 0.70)
    assert PF.stake_check(one.iloc[0].to_dict(), "over") is not None
    assert PF.stake_check(one.iloc[0].to_dict(), "under") is None


# ---- Dec 10 audit (MISTAKES #24): a questionable star who sat only the last game

def test_questionable_teammate_who_sat_only_the_last_game_warns():
    """Giannis (MIA, 32 min) sat MIA's last game and was questionable for Bam U9.5 reb. The WAIT needs 'played the
    last game', so nothing fired for him and the pick note named only Klay."""
    box = _dec8_box(cold=False, early_exit=False)
    last = box.game_date.max()
    sat_last = box[~((box.player == "Big Starter") & (box.game_date == last))]
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Big Starter", status="Day-To-Day")])
    res = PF.nba_checks(_dec8_pick(), _dec8_priced(), sat_last, inj, NAMES)
    msgs = [m for lvl, m in res[0][2] if lvl == "WARN"]
    assert any("Big Starter questionable (32 min) sat the last game" in m for m in msgs)
    assert not any(lvl == "WAIT" for lvl, _ in res[0][2])          # the waitlist rule itself is unchanged
    # played the last game: the usual WAIT, not this line
    res = PF.nba_checks(_dec8_pick(), _dec8_priced(), box, inj, NAMES)
    assert _verdict(res) == "WAIT" and not any("sat the last game" in m for _, m in res[0][2])
    # sat the last two: an older absence, already in the recent games
    prev = sorted(box.game_date.unique())[-2]
    sat_two = sat_last[~((sat_last.player == "Big Starter") & (sat_last.game_date == prev))]
    assert not any("sat the last game" in m for _, m in PF.nba_checks(_dec8_pick(), _dec8_priced(), sat_two, inj,
                                                                       NAMES)[0][2])
    # overs are not held for a teammate's status
    assert not any("sat the last game" in m for _, m in PF.nba_checks(_dec8_pick(side="over"), _dec8_priced(),
                                                                       sat_last, inj, NAMES)[0][2])


def test_main_on_a_day_with_no_picks(capsys):
    from sportsedge import preflight as PF
    PF.main(["1999-01-01"])
    assert "No picks to check" in capsys.readouterr().out


def test_run_sees_one_player_per_name(monkeypatch):
    """MISTAKES #25 (audit): `run` read `nflprops.weekly` directly, so a defensive namesake whose last row came after
    the WR's made preflight call Justin Jefferson a Brown (BLOCK, wrong team) and count the LB's zero games."""
    from sportsedge import nflprops
    z = dict(opp="ATL", attempts=0, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0, tds=0)
    w = pd.DataFrame([dict(z, player="Justin Jefferson", pos="WR", team="MIN", week=wk, targets=10, rec=8, rec_yds=90)
                      for wk in range(1, 6)]
                     + [dict(z, player="Justin Jefferson", pos="LB", team="CLE", week=wk, targets=0, rec=0, rec_yds=0)
                        for wk in (5, 6)])
    w.attrs["zero_filled"] = True
    monkeypatch.setattr(nflprops, "weekly", lambda season: w)
    monkeypatch.setattr(nflprops, "injuries", lambda: pd.DataFrame(columns=["team", "player", "status", "comment"]))
    monkeypatch.setattr(PF, "load_picks", lambda date, extra=None: pd.DataFrame([dict(
        source="mine", sport="nfl", game="MIN @ NE", player="Justin Jefferson", stat="rec", side="over", line=7.5)]))
    out = PF.run("2026-07-01").iloc[0]
    assert out.team == "MIN"
    assert "plays for CLE" not in out.reasons and "games of history" not in out.reasons


def _room_weekly(mate_weeks=(1, 2, 6)):
    """NO: QB Old weeks 1-2, QB New weeks 3-6; Wide Out every week; Other Guy (6 targets) only in `mate_weeks`."""
    rows = []
    for wk in range(1, 7):
        z = dict(opp="CIN", week=wk, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                 targets=0, rec=0, rec_yds=0, tds=0, attempts=0, team="NO")
        rows.append({**z, "player": "QB Old" if wk <= 2 else "QB New", "pos": "QB", "attempts": 34})
        rows.append({**z, "player": "Wide Out", "pos": "WR", "targets": 12, "rec": 8, "rec_yds": 95})
        if wk in mate_weeks:
            rows.append({**z, "player": "Other Guy", "pos": "WR", "targets": 6, "rec": 4, "rec_yds": 50})
    return pd.DataFrame(rows)


def test_receiver_room_change_warns_on_overs(monkeypatch):
    """MISTAKES #27: the WR2 missed 3 of the 4 games with today's QB and played the last game: WARN on the over."""
    _pin_weight(monkeypatch)
    none = pd.DataFrame(columns=["player", "status"])
    res = PF.nfl_checks(_pick(), _priced(model_over=0.65), _room_weekly(), none, set())
    msgs = [m for _, m in res[0][2]]
    assert any("receiver room: Other Guy" in m and "3 of the 4" in m and "QB New" in m for m in msgs)
    # quiet when the mate is still out, when he played the window, and on an under
    out = pd.DataFrame([dict(player="Other Guy", status="Out")])
    assert not any("receiver room" in m for _, m in PF.nfl_checks(_pick(), _priced(), _room_weekly(), out, set())[0][2])
    full = _room_weekly(mate_weeks=range(1, 7))
    assert not any("receiver room" in m for _, m in PF.nfl_checks(_pick(), _priced(), full, none, set())[0][2])
    under = PF.nfl_checks(_pick(side="under"), _priced(), _room_weekly(), none, set())
    assert not any("receiver room" in m for _, m in under[0][2])
