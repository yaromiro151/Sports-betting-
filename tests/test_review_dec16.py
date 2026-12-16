"""Dec 16 learning review (Tue Dec 15: SA @ CLE, DEN @ POR). MISTAKES #64 (a disabled pregame under type, NBA points
unders since the Dec 14 learn, was never BLOCKed by preflight: only challenge.select read the switch) and the live
gate record fix (a second `preflight --live` run on the same snapshot replaced the first; Castle O29.5's halftime
row survived only in git)."""
import pandas as pd

from sportsedge import preflight as PF

NAMES = {"UTAH": "Utah Jazz", "MIL": "Milwaukee Bucks"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])
OFF = {"model_weight": 0.2, "disabled": [["nba", "pts", "over"], ["nba", "3pm", "over"], ["nba", "pts", "under"]],
       "stake_mult": 1.0}


def _box():
    """12 UTAH games for a steady role player: 26 min, 10 pts, 2 threes, 5 reb, 3 ast every night."""
    dates = pd.date_range("2026-11-01", periods=12, freq="2D").strftime("%Y-%m-%d")
    return pd.DataFrame([dict(game_date=d, team="UTAH", player="Julian Wing", min=26, pts=10, fga=9, reb=5, ast=3,
                              starter=1, **{"3pm": 2, "tpa": 6}) for d in dates])


def _pick(stat="pts", side="under", line=11.5, source="extra"):
    return pd.DataFrame([dict(source=source, sport="nba", game="MIL @ UTAH", player="Julian Wing", stat=stat,
                              side=side, line=line)])


def _priced(stat="pts", line=11.5):
    return pd.DataFrame([dict(player="Julian Wing", stat=stat, line=line, over=-110, under=-110, mu=10.0, season=10.0,
                              model_over=0.40, rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)])


def _msgs(res):
    return res[0][2]


# ---- #64: disabled pregame unders BLOCK ----

def test_disabled_under_helper_reads_learned_json():
    """Champagnie U9.5 pts (Dec 16) got a WARN and Flagg U28.5 pts a WAIT: points unders had been off since Dec 14."""
    assert "pregame points under: this bet type is off" in PF.disabled_under("pts", OFF)
    assert PF.disabled_under("pts", dict(OFF, disabled=[])) is None        # turned back on: quiet
    assert PF.disabled_under("reb", OFF) is None                           # other unders aren't switched off
    assert PF.disabled_under("3pm", OFF) is None


def test_pregame_points_under_blocks_when_the_type_is_off(monkeypatch):
    monkeypatch.setattr("sportsedge.learn.load", lambda: OFF)
    res = PF.nba_checks(_pick(), _priced(), _box(), NO_INJ, NAMES)
    assert any(lvl == "BLOCK" and "pregame points under" in m for lvl, m in _msgs(res))
    # a rebound under on the same board is untouched by the switch
    res = PF.nba_checks(_pick(stat="reb", line=5.5), _priced(stat="reb", line=5.5), _box(), NO_INJ, NAMES)
    assert not any("this bet type is off" in m for _, m in _msgs(res))
    # the over side keeps its own rules (#41 for points overs), not this BLOCK
    res = PF.nba_checks(_pick(side="over", line=9.5), _priced(line=9.5), _box(), NO_INJ, NAMES)
    assert not any("pregame points under" in m for _, m in _msgs(res))
    # switched back on: no BLOCK
    monkeypatch.setattr("sportsedge.learn.load", lambda: dict(OFF, disabled=[]))
    res = PF.nba_checks(_pick(), _priced(), _box(), NO_INJ, NAMES)
    assert not any("this bet type is off" in m for _, m in _msgs(res))


def test_live_points_under_is_not_switched_by_the_pregame_learn(monkeypatch):
    """learned.json judges pregame and live apart (LEARNING Nov 30): a live under is gated by the live rules."""
    monkeypatch.setattr("sportsedge.learn.load", lambda: OFF)
    snap = pd.DataFrame([dict(stale=False, game="MIL @ UTAH (2:50 - 2nd, 50-48)", player="Julian Wing", team="UTAH",
                              stat="pts", line=11.5, over=-110, under=-110, now=6.0, mins=13.0, mins_left=13.0,
                              need=6.0, exp_left=5.0, model_over=0.38, edge_over=-0.14, edge_under=0.14, rule10=False,
                              role=False, heat=1.0, hot=False, pf=1.0, foul3_late=False, period=2, starter=1,
                              team_lead=2.0)])
    res = PF.nba_checks(_pick(), _priced(), _box(), NO_INJ, NAMES, live=snap)
    assert not any("this bet type is off" in m for _, m in _msgs(res))


# ---- live gate record: a second run on the same snapshot adds to it ----

def _rec(player, verdict="BLOCK", line=10.5):
    return pd.DataFrame([dict(source="extra", sport="nba", game="SA @ CLE", team="SA", player=player, stat="pts",
                              side="over", line=line, verdict=verdict, reasons=f"{verdict}: test")])


def test_second_live_run_on_a_snapshot_keeps_the_first_runs_rows(tmp_path):
    out = tmp_path / "history/preflight/2026-12-15-live-nba_live_2026-12-15_sacle.csv"
    PF.save_record(_rec("Stephon Castle", "WARN", 29.5), out, merge=True)
    PF.save_record(_rec("Tobias Harris"), out, merge=True)
    rec = pd.read_csv(out)
    assert set(rec.player) == {"Stephon Castle", "Tobias Harris"}
    # the same pick gated again keeps only the latest verdict
    PF.save_record(_rec("Stephon Castle", "BLOCK", 29.5), out, merge=True)
    rec = pd.read_csv(out)
    assert len(rec) == 2 and rec.set_index("player").verdict["Stephon Castle"] == "BLOCK"


def test_pregame_record_is_still_replaced(tmp_path):
    """Only live runs merge: the day's pre-game file and the extra-csv files keep their old behaviour."""
    out = tmp_path / "history/preflight/2026-12-15.csv"
    PF.save_record(_rec("Stephon Castle"), out)
    PF.save_record(_rec("Tobias Harris"), out)
    assert pd.read_csv(out).player.tolist() == ["Tobias Harris"]


def test_merged_record_lets_ungated_live_see_the_first_run(tmp_path):
    pre = tmp_path / "history/preflight"
    out = pre / "2026-12-15-live-nba_live_2026-12-15_sacle.csv"
    PF.save_record(_rec("Stephon Castle", "WARN", 29.5), out, merge=True)
    PF.save_record(_rec("Tobias Harris"), out, merge=True)
    picks = pd.DataFrame([dict(date="2026-12-15", kind="live", sport="nba", game="SA @ CLE", player="Stephon Castle",
                               stat="pts", side="over", line=29.5)])
    assert PF.ungated_live("2026-12-15", picks, pre).empty
