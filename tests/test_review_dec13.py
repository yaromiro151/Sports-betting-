"""Dec 13 learning review (night of Dec 12): MISTAKES #39 (a halftime parlay sent without the live gate), #40 (the
ATL @ POR halftime audit said no one had left the game; Jalen Johnson had, 9 minutes in) and the foul WARN's text
(the blend reads an early 3rd foul but not a late one or a 4th)."""
import pandas as pd
import pytest

from sportsedge import preflight as PF
from sportsedge import tracker

NAMES = {"ATL": "Atlanta Hawks", "POR": "Portland Trail Blazers"}


# ---- #39: live picks must have a live gate record ----

def _live_pick(player, stat, line, **kw):
    r = dict(date="2026-12-12", sport="nba", kind="live", game="DEN @ UTAH", player=player, stat=stat, side="over",
             line=line, price=-340, model_p=0.937, stake=5, placed=False)
    r.update(kw)
    return r


def _gate_record(pre_dir, rows, name="2026-12-12-live-nba_live_2026-12-12_denutah.csv"):
    pre_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([dict(source="extra", sport="nba", game="DEN @ UTAH", team="UTAH", verdict="BLOCK", reasons="x",
                       **r) for r in rows]).to_csv(pre_dir / name, index=False)


def test_ungated_live_lists_the_den_utah_legs(tmp_path):
    picks = pd.DataFrame([_live_pick("Brice Sensabaugh", "pts", 24.5), _live_pick("Ace Bailey", "reb", 3.5),
                          _live_pick("Scoot Henderson", "pts", 19.5, game="ATL @ POR"),
                          dict(_live_pick("Joel Embiid", "pts", 22.5), kind="pregame", side="under")])
    # only Scoot went through the gate (his row is in a live record); the pregame pick isn't a live pick
    _gate_record(tmp_path, [dict(player="Scoot Henderson", stat="pts", side="over", line=19.5)],
                 "2026-12-12-live-nba_live_2026-12-12_atlpor.csv")
    ug = PF.ungated_live("2026-12-12", picks, tmp_path)
    assert set(ug.player) == {"Brice Sensabaugh", "Ace Bailey"}
    # the gate's record of a BLOCK still counts as gated (a user override is his call, and it is on the record)
    _gate_record(tmp_path, [dict(player="Brice Sensabaugh", stat="pts", side="over", line=24.5),
                            dict(player="Ace Bailey", stat="reb", side="over", line=3.5)])
    assert PF.ungated_live("2026-12-12", picks, tmp_path).empty


def test_ungated_live_matches_the_line_not_just_the_player(tmp_path):
    # the snapshot's main line (4.5) was gated, the alt line sent (3.5) was not
    _gate_record(tmp_path, [dict(player="Ace Bailey", stat="reb", side="over", line=4.5)])
    picks = pd.DataFrame([_live_pick("Ace Bailey", "reb", 3.5)])
    assert len(PF.ungated_live("2026-12-12", picks, tmp_path)) == 1


def test_tracker_refuses_an_ungated_live_pick(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    monkeypatch.setattr(PF, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="not gated.*Ace Bailey"):
        tracker.log([_live_pick("Ace Bailey", "reb", 3.5)])
    assert tracker.load().empty
    # pregame picks are not affected
    tracker.log([dict(_live_pick("Joel Embiid", "pts", 22.5), kind="pregame", side="under")])
    assert len(tracker.load()) == 1


def test_tracker_logs_a_gated_live_pick_and_an_explicit_exception(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    monkeypatch.setattr(PF, "ROOT", tmp_path)
    _gate_record(tmp_path / "history/preflight", [dict(player="Ace Bailey", stat="reb", side="over", line=3.5)])
    tracker.log([_live_pick("Ace Bailey", "reb", 3.5)])
    # Dec 14 (MISTAKES #48): the exception needs its reason as a string
    tracker.log([_live_pick("Brice Sensabaugh", "pts", 24.5)], ungated_ok="no live snapshot saved")
    assert set(tracker.load().player) == {"Ace Bailey", "Brice Sensabaugh"}


# ---- #40: a player who left tonight ----

def _inj(date, comment="Johnson (ankle) will not return to Saturday's game against the Trail Blazers."):
    return pd.DataFrame([dict(team_name="Atlanta Hawks", player="Jalen Johnson", status="Day-To-Day",
                              comment=comment, date=date)])


def test_in_game_exits_reads_recent_wont_return_comments_only():
    assert len(PF.in_game_exits(_inj("2026-12-13T04:08Z"), now="2026-12-13T04:09Z")) == 1
    assert len(PF.in_game_exits(_inj("2026-12-13T04:08Z", "Wagner won't return to Saturday's game"),
                                now="2026-12-13T04:09Z")) == 1
    # an old comment (a game two days ago) doesn't flag tonight
    assert PF.in_game_exits(_inj("2026-12-11T04:08Z"), now="2026-12-13T04:09Z").empty
    # a pregame "ruled out" isn't an in-game exit
    assert PF.in_game_exits(_inj("2026-12-13T02:00Z", "Johnson (ankle) won't play Saturday"),
                            now="2026-12-13T04:09Z").empty


def _snap_row(**kw):
    r = dict(stale=False, game="ATL @ POR (2:53 - 2nd, 56-56)", player="Donovan Clingan", team="POR", stat="pts",
             line=11.5, over=-110, under=-120, now=6.0, mins=15.0, mins_left=18.3, need=6.0, exp_left=7.5,
             model_over=0.685, edge_over=0.161, edge_under=-0.231, rule10=False, role=False, heat=1.0, hot=False,
             pf=0.0, period=2, starter=1, team_lead=0.0)
    r.update(kw)
    return r


def test_live_gate_warns_on_an_in_game_exit_in_the_game():
    snap = pd.DataFrame([_snap_row()])
    box = pd.DataFrame([dict(player="Donovan Clingan", team="POR", game_date=f"2026-11-{d:02d}", min=29.0, pts=12.0,
                             reb=11.0, ast=2.0, starter=1, **{"3pm": 0}) for d in range(1, 11)])
    pick = pd.DataFrame([dict(source="extra", sport="nba", game="ATL @ POR", player="Donovan Clingan", stat="pts",
                              side="over", line=11.5)])
    pre = pd.DataFrame(columns=["player", "stat", "line"])
    msgs = [m for _, m in PF.nba_checks(pick, pre, box, _inj("2026-12-13T04:08Z"), NAMES, live=snap,
                                        now="2026-12-13T04:09Z")[0][2]]
    assert any(m.startswith("in-game exit: Jalen Johnson (ATL)") for m in msgs), msgs
    # a pregame run (no live snapshot) doesn't read in-game exits
    pick_pre = pick.assign(source="mine")
    msgs = [m for _, m in PF.nba_checks(pick_pre, pre, box, _inj("2026-12-13T04:08Z"), NAMES,
                                        now="2026-12-13T04:09Z")[0][2]]
    assert not any("in-game exit" in m for m in msgs)


# ---- the foul WARN under the halftime minutes blend ----

def test_foul_note_says_the_blend_misses_four_fouls_and_a_late_third():
    # Dec 13 user OK: the model now cuts 4 first-half fouls (0.84x) and a late 3rd (0.93x), so the note says so
    four = PF.foul_note(dict(pf=4.0, period=2, mins_left=16.2, starter=1))       # Ace Bailey at 2:57 of the 2nd
    assert "0.84x cut for 4 first-half fouls" in four and "don't cut them again" in four
    three = PF.foul_note(dict(pf=3.0, period=2, mins_left=16.3, starter=0))      # Scoot Henderson at 2:53 of the 2nd
    assert "halftime minutes blend" in three and "0.93x" in three and "1.15x" in three and "cut by hand" in three
    assert "foul effect was gone" not in three


# ---- Dec 13 user OK: the four approved changes ----
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sportsedge import live as LV  # noqa: E402


def _season13():
    return pd.DataFrame([dict(player="A", _n="a", game_date=f"2026-11-{d:02d}", min=30.0, pts=18.0, reb=6.0,
                              ast=3.0, starter=0, **{"3pm": 2.0}) for d in range(1, 11)])


def _row13(fouls, late=False):
    return pd.Series({"player": "A", "_n": "a", "team": "X", "min": 14.0, "pts": 14.0, "reb": 3.0, "ast": 1.0,
                      "3pm": 1.0, "starter": 0, "fouls": fouls, "foul3_late": late})


def test_halftime_blend_cuts_four_fouls_and_a_late_third_only():
    g = {"played": 24.0, "lead": 2}
    _, m0 = LV.project(_row13(0), _season13(), g, "pts")
    _, m3e = LV.project(_row13(3, late=False), _season13(), g, "pts")
    _, m3l = LV.project(_row13(3, late=True), _season13(), g, "pts")
    _, m4 = LV.project(_row13(4), _season13(), g, "pts")
    _, m5 = LV.project(_row13(5), _season13(), g, "pts")
    assert m3e == m0                                            # early 3rd: no change (the 1.15x boost isn't applied)
    assert abs(m3l - LV.HT_FOUL_LATE3_CUT * m0) < 1e-9
    assert abs(m4 - LV.HT_FOUL_FOUR_CUT * m0) < 1e-9
    assert abs(m5 - LV.FOUL_FIVE_CUT * m0) < 1e-9               # 5 fouls: the old cut, not both


def test_late_third_foul_from_play_by_play():
    def foul(pid, per, clock, ty="Personal Foul"):
        return {"type": {"text": ty}, "participants": [{"athlete": {"id": pid}}], "period": {"number": per},
                "clock": {"displayValue": clock}}
    plays = [foul("1", 1, "9:00"), foul("1", 2, "10:00"), foul("1", 2, "3:19"),           # Scoot: 3rd at 3:19 of Q2
             foul("2", 1, "9:00"), foul("2", 1, "2:00"), foul("2", 2, "8:00"),            # early 3rd
             foul("3", 1, "5:00"), foul("3", 2, "5:00", ty="Technical Foul"), foul("3", 2, "1:00")]
    ft = LV.foul_times(plays)
    assert LV.late_third_foul(ft["1"]) and not LV.late_third_foul(ft["2"])
    assert len(ft["3"]) == 2 and not LV.late_third_foul(ft["3"])                         # technicals don't count


def test_props_anyway_keeps_only_lines_failing_the_score_filter():
    base = dict(stat="pts", need=8, exp_left=10.0, over=-130, edge_over=0.15, stale=False, team_lead=12.0)
    rows = pd.DataFrame([dict(base, player="lead only"),
                         dict(base, player="lead and edge", edge_over=0.05),
                         dict(base, player="assists", stat="ast"),
                         dict(base, player="close game", team_lead=2.0)])
    rows = rows.assign(team_lead=rows.team_lead)
    out = LV.props_anyway(rows)
    assert list(out.player) == ["lead only"]
    assert LV.HT_PARLAYS is False


def test_nba_pregame_under_with_20pct_raw_edge_blocks_nfl_warns():
    r = dict(model_over=0.20, under=-110, over=-110, mkt_ok_u=True)
    nba, nfl = [], []
    PF._market_edge(r, "under", nba, block_under_at=PF.RAW_UNDER_BLOCK)
    PF._market_edge(r, "under", nfl)
    assert any(v == "BLOCK" and "20%+ raw edge" in m for v, m in nba)
    assert any(v == "WARN" and "too big" in m for v, m in nfl) and not any(v == "BLOCK" for v, _ in nfl)
    mid = []
    PF._market_edge(dict(r, model_over=0.35), "under", mid, block_under_at=PF.RAW_UNDER_BLOCK)   # 13% raw: no BLOCK
    assert not any(v == "BLOCK" for v, _ in mid)
