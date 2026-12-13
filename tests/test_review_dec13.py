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
    tracker.log([_live_pick("Brice Sensabaugh", "pts", 24.5)], ungated_ok=True)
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
    four = PF.foul_note(dict(pf=4.0, period=2, mins_left=16.2, starter=1))       # Ace Bailey at 2:57 of the 2nd
    assert "does NOT read 4+ first-half fouls" in four and "0.84x" in four and "don't cut" not in four
    three = PF.foul_note(dict(pf=3.0, period=2, mins_left=16.3, starter=0))      # Scoot Henderson at 2:53 of the 2nd
    assert "halftime minutes blend" in three and "0.93x, 212" in three and "1.15x" in three
    assert "foul effect was gone" not in three
