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


def _no_switches(monkeypatch):
    """For tests about other checks on a pregame points under: keep learned.json's bet-type switches out of them
    (Dec 16 review, MISTAKES #64: a disabled pregame under type is now a BLOCK). Everything else stays as on disk."""
    from sportsedge import learn
    real = learn.load()
    monkeypatch.setattr("sportsedge.learn.load", lambda: dict(real, disabled=[]))


def test_nfl_clean_pick_passes(monkeypatch):
    _pin_weight(monkeypatch)
    # clean = a real edge too: 64% at -110 shrinks to +1.8% (58% would be +0.0%, under the 1.5% bar). Not 65%: that is
    # a 15% raw edge against the no-vig 50%, which the over "too big" BLOCK now measures (user OK Dec 15)
    res = PF.nfl_checks(_pick(), _priced(model_over=0.64), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]),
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


def test_nba_questionable_teammate_waits(monkeypatch):
    _no_switches(monkeypatch)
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


def test_fresh_absence_survives_an_early_exit(monkeypatch):
    """#18, Dort: hurt 4 minutes into ATL's last game, season average 24.5 (< 25), 28 a game before. The check must
    still call him a fresh absence; the median of his last 10 games ignores the exit."""
    _no_switches(monkeypatch)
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

def test_questionable_teammate_who_sat_only_the_last_game_warns(monkeypatch):
    """Giannis (MIA, 32 min) sat MIA's last game and was questionable for Bam U9.5 reb. The WAIT needs 'played the
    last game', so nothing fired for him and the pick note named only Klay."""
    _no_switches(monkeypatch)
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
    # overs don't get this under WARN; since #37 (Dec 12) they WAIT instead: a returning regular cuts their minutes
    over = PF.nba_checks(_dec8_pick(side="over"), _dec8_priced(), sat_last, inj, NAMES)[0][2]
    assert not any("played the one before" in m for _, m in over)
    assert any(lvl == "WAIT" and "if he returns" in m for lvl, m in over)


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


# ---- Dec 12 audit (MISTAKES #34, #35)

MILLER_PTS = [18, 6, 34, 39, 31, 19, 24, 17, 10, 8, 5, 28, 19, 20, 35, 4, 24, 12, 18, 11]      # last 5 at 0.72x
DOSUNMU_AST = [3, 10, 3, 0, 4, 2, 3, 8, 6, 4, 1, 1, 0, 2, 5, 4, 2, 5, 4, 8, 6, 0, 2, 3, 2]     # last 5 at 0.74x
FLEMINGS_PTS = [0, 5, 2, 6, 23, 2, 12, 14, 11, 10, 8, 0, 10, 2, 4, 2, 11, 4, 5]               # last 5 at 0.75x


def test_season_base_edge_warns_when_the_cold_window_is_the_edge(monkeypatch):
    """#34: Miller U19.5 pts (-116, over -110) passed clean at +1.6% with his last 5 at 0.72x (the cold-points bar is
    0.7x); at his season base the shrunk edge is -2.7%. Dosunmu U4.5 ast (-161, over +122): +2.2% on the board, +0.4%
    at his season base, and assists had no cold check at all."""
    _pin_weight(monkeypatch)
    miller = dict(stat="pts", mu=17.5, line=19.5, under=-116, over=-110)
    msg = PF.season_base_edge(pd.DataFrame({"pts": MILLER_PTS}), miller)
    assert msg and "edge from the last 5 only" in msg and "-2.7%" in msg and "0.72x" in msg
    assert PF.cold_points(pd.DataFrame({"pts": MILLER_PTS})) is None          # the 0.7x bar missed him
    dos = dict(stat="ast", mu=3.1, line=4.5, under=-161, over=122)
    msg = PF.season_base_edge(pd.DataFrame({"ast": DOSUNMU_AST}), dos)
    assert msg and "+0.4%" in msg
    # Flemings U8.5 (-130, over +102), last 5 at 0.75x: the edge survives at the season base (+2.2%), so no WARN
    fl = dict(stat="pts", mu=6.3, line=8.5, under=-130, over=102)
    assert PF.season_base_edge(pd.DataFrame({"pts": FLEMINGS_PTS}), fl) is None
    # not cold (last 5 above 0.8x), threes, fewer than 10 games, or a missing price: quiet
    steady = pd.DataFrame({"pts": [19] * 15 + [17] * 5})
    assert PF.season_base_edge(steady, miller) is None
    assert PF.season_base_edge(pd.DataFrame({"3pm": [2] * 10 + [0] * 5}), dict(miller, stat="3pm", line=1.5)) is None
    assert PF.season_base_edge(pd.DataFrame({"pts": MILLER_PTS[-9:]}), miller) is None
    assert PF.season_base_edge(pd.DataFrame({"pts": MILLER_PTS}), dict(miller, under=float("nan"))) is None


def test_season_base_edge_runs_in_nba_checks_for_unders_only(monkeypatch):
    _pin_weight(monkeypatch)
    dates = pd.date_range("2026-11-01", periods=len(MILLER_PTS), freq="2D").strftime("%Y-%m-%d")
    box = pd.DataFrame(dict(game_date=dates, team="UTAH", player="Cold Scorer", min=32, pts=MILLER_PTS, reb=4, ast=3,
                            starter=1))
    priced = pd.DataFrame([dict(player="Cold Scorer", stat="pts", line=19.5, over=-110, under=-116, mu=17.5,
                                season=19.1, model_over=0.336, rule_ok=False, rule_note="not a star",
                                mkt_ok_o=True, mkt_ok_u=True)])
    res = PF.nba_checks(_dec8_pick(line=19.5), priced, box, NO_INJ, NAMES)
    assert _verdict(res) == "WARN" and any("edge from the last 5 only" in m for _, m in res[0][2])
    res = PF.nba_checks(_dec8_pick(side="over", line=19.5), priced, box, NO_INJ, NAMES)
    assert not any("edge from the last 5 only" in m for _, m in res[0][2])


def _dec12_box(bench_starts_when_out=True, out_fresh=True):
    """MIL-like: Kuz Starter (30 min, starts) misses games 4 and 8 of 12; Bench Forward (18 min) starts both of them.
    `out_fresh`: Kuz played the last game (he goes out tonight) or has sat the last two."""
    rows = []
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        kuz_out = i in (4, 8) or (not out_fresh and i >= 10)
        if not kuz_out:
            rows.append(dict(game_date=d, team="UTAH", player="Kuz Starter", min=30, pts=14, reb=6, ast=2, starter=1))
        start = kuz_out and bench_starts_when_out and i in (4, 8)
        rows.append(dict(game_date=d, team="UTAH", player="Bench Forward", min=30 if start else 18, pts=7, reb=3,
                         ast=1, starter=int(start)))
        rows.append(dict(game_date=d, team="UTAH", player="Big Starter", min=32, pts=20, reb=8, ast=3, starter=1))
    return pd.DataFrame(rows)


def _dec12_pick(side="under"):
    return pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Bench Forward", stat="pts",
                              side=side, line=8.5)])


def _dec12_priced():
    return pd.DataFrame([dict(player="Bench Forward", stat="pts", line=8.5, over=-101, under=-126, mu=7.0, season=7.0,
                              model_over=0.30, rule_ok=False, rule_note="role player", mkt_ok_o=True, mkt_ok_u=True)])


def test_likely_replacement_starter_warns():
    """#35, Ament U8.5 pts: Kuzma (MIL starter, 26 min on Dec 10) ruled out; Ament (4 starts in 23) started both MIL
    games Kuzma had missed (35 and 20 min). Preflight said only 'fresh absence: usage may rise'."""
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Kuz Starter", status="Out")])
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(), _dec12_priced(), _dec12_box(), inj, NAMES)[0][2]]
    assert any("fresh absence: Kuz Starter" in m for m in msgs)
    assert any("likely replacement starter: he started 2 of the 2 UTAH games Kuz Starter missed (30 min" in m
               for m in msgs)
    # he came off the bench when Kuz sat: only the fresh-absence line
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(), _dec12_priced(), _dec12_box(bench_starts_when_out=False), inj,
                                        NAMES)[0][2]]
    assert any("fresh absence" in m for m in msgs) and not any("replacement starter" in m for m in msgs)
    # an old absence (sat the last two) is in the recent games already: no fresh line, no replacement line
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(), _dec12_priced(), _dec12_box(out_fresh=False), inj,
                                        NAMES)[0][2]]
    assert not any("replacement starter" in m for m in msgs)
    # overs and a teammate who isn't Out: quiet
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(side="over"), _dec12_priced(), _dec12_box(), inj, NAMES)[0][2]]
    assert not any("replacement starter" in m for m in msgs)
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(), _dec12_priced(), _dec12_box(), NO_INJ, NAMES)[0][2]]
    assert not any("replacement starter" in m for m in msgs)
    # a regular starter is not a "replacement"; a teammate who is a bench player can't be replaced as a starter
    box = _dec12_box()
    g, qg = box[box.player == "Big Starter"], box[box.player == "Kuz Starter"]
    assert PF.replacement_starter(g, qg, sorted(box.game_date.unique())) is None
    g = box[box.player == "Bench Forward"]
    assert PF.replacement_starter(g, qg.assign(starter=0), sorted(box.game_date.unique())) is None


DIABATE_PTS = [10, 8, 12, 9, 11, 7, 10, 9, 8, 11, 10, 14, 7, 10, 19, 15]   # season 10.6, last 5 13.0 (1.22x)


def test_hot_base_edge_warns_when_the_hot_run_is_the_over_edge(monkeypatch):
    """#36, Diabate O9.5 pts (-113/-113): +2.4% on the board, +1.2% at 0.96x the base after a 1.22x hot run."""
    _pin_weight(monkeypatch)
    dia = dict(stat="pts", mu=11.8, line=9.5, over=-113, under=-113)
    msg = PF.hot_base_edge(pd.DataFrame({"pts": DIABATE_PTS}), dia)
    assert msg and "edge from a hot run" in msg and "+1.2%" in msg and "1.22x" in msg
    # not hot, threes, fewer than 10 games, or no over price: quiet
    assert PF.hot_base_edge(pd.DataFrame({"pts": [11] * 15}), dia) is None
    assert PF.hot_base_edge(pd.DataFrame({"3pm": [1] * 10 + [3] * 5}), dict(dia, stat="3pm", line=1.5)) is None
    assert PF.hot_base_edge(pd.DataFrame({"pts": DIABATE_PTS[-9:]}), dia) is None
    assert PF.hot_base_edge(pd.DataFrame({"pts": DIABATE_PTS}), dict(dia, over=float("nan"))) is None
    # a big enough edge survives the 0.96x base
    assert PF.hot_base_edge(pd.DataFrame({"pts": DIABATE_PTS}), dict(dia, mu=14.0)) is None


def test_hot_base_edge_runs_in_nba_checks_for_overs_only(monkeypatch):
    _pin_weight(monkeypatch)
    dates = pd.date_range("2026-11-01", periods=len(DIABATE_PTS), freq="2D").strftime("%Y-%m-%d")
    box = pd.DataFrame(dict(game_date=dates, team="UTAH", player="Cold Scorer", min=32, pts=DIABATE_PTS, reb=4,
                            ast=3, starter=1))
    priced = pd.DataFrame([dict(player="Cold Scorer", stat="pts", line=9.5, over=-113, under=-113, mu=11.8,
                                season=10.6, model_over=0.685, rule_ok=True, mkt_ok_o=True, mkt_ok_u=True)])
    res = PF.nba_checks(_dec8_pick(side="over", line=9.5), priced, box, NO_INJ, NAMES)
    assert any("edge from a hot run" in m for _, m in res[0][2])
    res = PF.nba_checks(_dec8_pick(line=9.5), priced, box, NO_INJ, NAMES)
    assert not any("edge from a hot run" in m for _, m in res[0][2])


def test_questionable_teammate_who_sat_last_game_waits_an_over():
    """#37, Shamet O10.5 pts: Anunoby (questionable, 30+ min) had sat NY's last 2; with him playing Shamet was 10.2
    pts in 26 min, without him 15.2 in 34. Preflight's questionable-teammate WAIT only read unders."""
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Kuz Starter", status="Questionable")])
    box = _dec12_box(out_fresh=False)                 # Kuz sat the last two
    msgs = [(l, m) for l, m in PF.nba_checks(_dec12_pick(side="over"), _dec12_priced(), box, inj, NAMES)[0][2]]
    assert ("WAIT", next(m for l, m in msgs if "if he returns" in m)) in msgs
    # he played the last game: his presence is already in the recent numbers, no over WAIT
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(side="over"), _dec12_priced(), _dec12_box(), inj, NAMES)[0][2]]
    assert not any("if he returns" in m for m in msgs)
    # unders keep their own rules; Out isn't questionable
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(), _dec12_priced(), box, inj, NAMES)[0][2]]
    assert not any("if he returns" in m for m in msgs)
    out = inj.assign(status="Out")
    msgs = [m for _, m in PF.nba_checks(_dec12_pick(side="over"), _dec12_priced(), box, out, NAMES)[0][2]]
    assert not any("if he returns" in m for m in msgs)


def test_points_over_needs_60pct_of_last_10():
    """#41, Sengun O21.5 pts (Dec 13): 5 of his last 10 over passed preflight. RULES Nov 29 / Dec 3 need 60%+."""
    box = _dec8_box(cold=False)                       # Cold Scorer: 10 pts in all 12 games
    pick, priced = _dec8_pick(side="over", line=9.5), _dec8_priced(line=9.5).assign(rule_ok=True, rule_note="")
    res = PF.nba_checks(pick, priced, box, NO_INJ, NAMES)
    assert not any("pregame points over" in m for _, m in res[0][2])           # 10 of 10
    half = box.copy()
    idx = half[half.player == "Cold Scorer"].index[-10:][::2]                 # 5 of the last 10 drop to 8
    half.loc[idx, "pts"] = 8
    res = PF.nba_checks(pick, priced, half, NO_INJ, NAMES)
    assert any(lvl == "BLOCK" and "5 of his last 10" in m for lvl, m in res[0][2])
    # unders and other stats are untouched
    assert PF.points_over_l10(half.query("player == 'Cold Scorer'"), 9.5) is not None
    res = PF.nba_checks(_dec8_pick(side="under", line=9.5), _dec8_priced(line=9.5), half, NO_INJ, NAMES)
    assert not any("pregame points over" in m for _, m in res[0][2])
    res = PF.nba_checks(_dec8_pick(stat="reb", side="over", line=2.5), _dec8_priced(stat="reb", line=2.5), half,
                        NO_INJ, NAMES)
    assert not any("pregame points over" in m for _, m in res[0][2])


def test_nfl_alt_line_off_the_board_warns(monkeypatch):
    """MISTAKES #44: Love 250+ pass yds (alt, -171) was checked against the 268.5 main line at -112 with no word
    that the line differed. A pick on a line the board doesn't have gets a WARN naming the board line."""
    _pin_weight(monkeypatch)
    res = PF.nfl_checks(_pick(line=4.5), _priced(model_over=0.64), _nfl_weekly(),
                        pd.DataFrame(columns=["player", "status"]), set())
    msgs = [m for lvl, m in res[0][2] if lvl == "WARN"]
    assert _verdict(res) == "WARN" and any("isn't on the DK board" in m and "6.5" in m for m in msgs)
    # the board's own line: no such WARN (the clean pick still passes)
    res = PF.nfl_checks(_pick(), _priced(model_over=0.64), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]),
                        set())
    assert _verdict(res) == "PASS" and not any("isn't on the DK board" in m for _, m in res[0][2])


def test_off_board_line_helper():
    assert PF.off_board_line({"line": 268.5}, 249.5)[0][0] == "WARN"
    assert PF.off_board_line({"line": 268.5}, 268.5) == []
    assert PF.off_board_line({"line": float("nan")}, 249.5) == []


# ---- Dec 14 pick-auditor (parlay audit): MISTAKES #52-#54

def test_disabled_over_blocks_pregame_threes_overs(monkeypatch):
    """#52, Bane 4+ threes (+103) went onto two parlays with a WARN only: pregame threes overs are off (learned.json
    disables nba 3pm over; RULES Nov 29 / Dec 3 / Dec 8), but the board's rule_ok (7+ attempts, rested) passed him."""
    off = {"model_weight": 0.3, "disabled": [["nba", "pts", "over"], ["nba", "3pm", "over"]], "stake_mult": 1.0}
    assert "pregame threes over" in PF.disabled_over("3pm", off)
    assert PF.disabled_over("3pm", dict(off, disabled=[])) is None       # turned back on: quiet
    assert PF.disabled_over("pts", off) is None                          # points overs keep their own rule (#41)
    box = _dec8_box(cold=False).assign(**{"3pm": 2, "tpa": 8})
    priced = _dec8_priced(stat="3pm", line=1.5).assign(rule_ok=True, rule_note="", mu=2.0, model_over=0.6)
    monkeypatch.setattr("sportsedge.learn.load", lambda: off)
    res = PF.nba_checks(_dec8_pick(stat="3pm", side="over", line=1.5), priced, box, NO_INJ, NAMES)
    assert any(lvl == "BLOCK" and "pregame threes over" in m for lvl, m in res[0][2])
    res = PF.nba_checks(_dec8_pick(stat="3pm", side="under", line=1.5), priced, box, NO_INJ, NAMES)
    assert not any("pregame threes over" in m for _, m in res[0][2])
    monkeypatch.setattr("sportsedge.learn.load", lambda: dict(off, disabled=[]))
    res = PF.nba_checks(_dec8_pick(stat="3pm", side="over", line=1.5), priced, box, NO_INJ, NAMES)
    assert not any("pregame threes over" in m for _, m in res[0][2])


def _trade_box():
    """NO plays 6 games. Late Arrival: PHX for 4, then NO's last 2 (first NO game inside the last 3). Early Arrival:
    PHX once, then NO from game 2 on (old news). Gone Wing: NO's first 5 games at 30 min, then BKN on game 6's date."""
    rows = []
    dates = pd.date_range("2026-12-01", periods=6, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        rows.append(dict(game_date=d, team="NO", player="Point Guard", min=32, pts=14, reb=3, ast=6, starter=1))
        rows.append(dict(game_date=d, team="NO" if i >= 4 else "PHX", player="Late Arrival", min=28, pts=15, reb=3,
                         ast=3, starter=1))
        rows.append(dict(game_date=d, team="NO" if i >= 1 else "PHX", player="Early Arrival", min=24, pts=10, reb=3,
                         ast=2, starter=0))
        rows.append(dict(game_date=d, team="NO" if i < 5 else "BKN", player="Gone Wing", min=30, pts=16, reb=4,
                         ast=2, starter=1))
    from sportsedge.props import _norm
    return pd.DataFrame(rows).assign(_n=lambda x: x.player.map(_norm))


def test_roster_window_keeps_a_trade_visible_after_the_debut():
    """#53, Fears 4+ ast: Green (Dec 7) and Porter Jr. (Dec 13) had joined NO and Murphy had played for BKN, so the old
    check (arrival = last game elsewhere; departure = last game here) saw nothing."""
    box = _trade_box()
    dates = sorted(box[box.team == "NO"].game_date.unique())
    arr, dep = PF.roster_changes(box, "NO", ["Point Guard", "Late Arrival", "Early Arrival"], dates)
    assert [(a[0], a[1], a[3]) for a in arr] == [("Late Arrival", "PHX", 2)]
    assert [d[0] for d in dep] == ["Gone Wing"]
    # through nba_checks: both lines reach the pick
    pick = pd.DataFrame([dict(source="mine", sport="nba", game="NO @ LAL", player="Point Guard", stat="ast",
                              side="over", line=3.5)])
    priced = pd.DataFrame([dict(player="Point Guard", stat="ast", line=5.5, over=120, under=-158, mu=6.0, season=6.0,
                                model_over=0.45, rule_ok=True, mkt_ok_o=True, mkt_ok_u=True)])
    msgs = [m for _, m in PF.nba_checks(pick, priced, box.drop(columns="_n"), NO_INJ, {"NO": "New Orleans Pelicans"},
                                        {"NO": ["Point Guard", "Late Arrival", "Early Arrival"]})[0][2]]
    assert any("new teammate: Late Arrival joined from PHX and has played 2 NO game(s)" in m for m in msgs)
    assert any("Gone Wing (30 min) is no longer on the roster" in m for m in msgs)
    assert not any("Early Arrival" in m for m in msgs)


def _return_box(missed=(12, 13, 14, 15), star_last=True, without_pts=32):
    """18 UTAH games. Back Star (34 min) misses `missed`; Hot Wing scores 20 with him, `without_pts` without."""
    rows = []
    dates = pd.date_range("2026-11-01", periods=18, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        out = i in missed or (not star_last and i == 17)
        rows.append(dict(game_date=d, team="UTAH", player="Hot Wing", min=34, pts=without_pts if out else 20, reb=5,
                         ast=4, starter=1))
        if not out:
            rows.append(dict(game_date=d, team="UTAH", player="Back Star", min=34, pts=25, reb=6, ast=5, starter=1))
    return pd.DataFrame(rows)


def test_returning_teammate_warns_on_overs():
    """#54, Barnes 30+ pts: his hot last 5 came with Barrett out (38.0 a game, 30+ in 5 of 6); Barrett was back for
    TOR's last 2 games, and with him Barnes averages 24.1 (2 of 12 over 29.5)."""
    pick = pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Hot Wing", stat="pts",
                              side="over", line=24.5)])
    priced = pd.DataFrame([dict(player="Hot Wing", stat="pts", line=24.5, over=-110, under=-110, mu=25.0,
                                season=23.0, model_over=0.55, rule_ok=True, mkt_ok_o=True, mkt_ok_u=True)])
    msgs = [m for _, m in PF.nba_checks(pick, priced, _return_box(), NO_INJ, NAMES)[0][2]]
    hit = [m for m in msgs if m.startswith("returning teammate: Back Star")]
    assert hit and "missed 3 of his last 5" in hit[0] and "With him: 20.0 pts" in hit[0] and "4 of 4" in hit[0]
    # unders, a teammate who missed only 1 of the last 5, one who sat the last game, or no real split: quiet
    for p, box in ((pick.assign(side="under"), _return_box()), (pick, _return_box(missed=(5, 6, 7, 15))),
                   (pick, _return_box(star_last=False)), (pick, _return_box(without_pts=21))):
        assert not any(m.startswith("returning teammate") for _, m in PF.nba_checks(p, priced, box, NO_INJ,
                                                                                   NAMES)[0][2])


def test_returning_teammate_ruled_out_tonight_is_quiet():
    """#55 (Dec 14, 19:20Z run): RJ Barrett was ruled out at 17:51Z, yet the #54 WARN still said "price the over from
    the games with him" on Barnes 30+ and Quickley 9+. A teammate listed Out (or Doubtful) tonight isn't returning."""
    pick = pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Hot Wing", stat="pts",
                              side="over", line=24.5)])
    priced = pd.DataFrame([dict(player="Hot Wing", stat="pts", line=24.5, over=-110, under=-110, mu=25.0,
                                season=23.0, model_over=0.55, rule_ok=True, mkt_ok_o=True, mkt_ok_u=True)])
    for status, warns in (("Out", False), ("Doubtful", False), ("Questionable", True)):
        inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Back Star", status=status)])
        msgs = [m for _, m in PF.nba_checks(pick, priced, _return_box(), inj, NAMES)[0][2]]
        assert any(m.startswith("returning teammate: Back Star") for m in msgs) == warns, status
    # the helper alone: the same split, skipped only for the name passed as out tonight
    box = _return_box().assign(_n=lambda d: d.player.map(PF._norm))
    g, dates = box[box.player == "Hot Wing"], sorted(box.game_date.unique())
    assert PF.returning_teammate(g, box, "pts", 24.5, dates)
    assert not PF.returning_teammate(g, box, "pts", 24.5, dates, {PF._norm("Back Star")})


def _legs(rows):
    cols = ["source", "sport", "game", "player", "stat", "side", "line", "ticket"]
    return pd.DataFrame([dict(zip(cols, r)) for r in rows])


def test_parlay_under_leg_blocks_mistake63():
    """#63 (Dec 16): four user parlays were built only from unders (Garland U6.5 ast, Brooks/Hart/Klay/Goodwin threes
    unders). NBA rule 11 and NFL N5: unders and anytime TDs are singles, never parlay legs. A `ticket` column marks
    parlay legs; the same pick with no ticket is a single and gets no BLOCK."""
    legs = _legs([("extra", "nba", "LAC @ CHA", "Darius Garland", "ast", "under", 6.5, "A;B;D"),
                  ("extra", "nba", "WSH @ BOS", "Jayson Tatum", "ast", "over", 7.5, "A"),
                  ("extra", "nfl", "BUF @ GB", "Some Back", "anytime_td", "over", 0.5, "A"),
                  ("extra", "nba", "NY @ NO", "Josh Hart", "3pm", "under", 1.5, None)])
    out = PF.parlay_leg_checks(legs)
    assert any(lvl == "BLOCK" and "under" in m for lvl, m in out[0])
    assert not any(lvl == "BLOCK" for lvl, _ in out.get(1, []))
    assert any(lvl == "BLOCK" and "anytime TD" in m for lvl, m in out[2])
    assert 3 not in out                              # no ticket: a single, untouched
    # cross_checks carries it into the verdict path
    assert any(lvl == "BLOCK" for lvl, _ in PF.cross_checks(legs)[0])
    # no ticket column at all: nothing changes
    assert PF.parlay_leg_checks(legs.drop(columns="ticket")) == {}


def test_parlay_leg_on_three_tickets_warns_rule7():
    """Rule 7: no leg on more than 2 tickets. Dec 16: Garland on A, B, D and Brooks on A, B, C. Tickets may be listed
    on one row ("A;B;C") or on several rows for the same leg; numeric ticket ids read as floats still count once."""
    legs = _legs([("extra", "nba", "PHX @ DET", "Over Guy", "ast", "over", 4.5, "A;B;C"),
                  ("extra", "nba", "MIA @ MEM", "Two Ticket", "reb", "over", 7.5, "A;C"),
                  ("extra", "nba", "NY @ NO", "Split Rows", "ast", "over", 5.5, 1.0),
                  ("extra", "nba", "NY @ NO", "Split Rows", "ast", "over", 5.5, 2.0),
                  ("extra", "nba", "NY @ NO", "Split Rows", "ast", "over", 5.5, "3")])
    out = PF.parlay_leg_checks(legs)
    assert any(lvl == "WARN" and "on 3 tickets (A, B, C)" in m for lvl, m in out[0])
    assert 1 not in out
    for i in (2, 3, 4):
        assert any(lvl == "WARN" and "on 3 tickets (1, 2, 3)" in m for lvl, m in out[i])
