"""Dec 21 learning review (Sun Dec 20: 10 NBA games, 12 NFL games).
MISTAKES #73: `halftime plan` listed WSH @ BKN (20:10Z tip) and HOU @ TOR (20:40Z) as two waves, both with
first_tip_watcher_covers True. One watcher was run for both. It fired with HOU @ TOR at 2:35 of the 2nd and WSH @ BKN at
9:01 of the 3rd; `run` keeps period <= 2 only, so WSH @ BKN dropped out of the snapshot silently and the commit said
"wave 1 halftime snapshots (WSH@BKN, HOU@TOR)". Now `run` names listed games already past the half, `due` is a coded
watcher trigger that also fires at halftime and says when two waves share a watcher, and `plan` says one watcher per
row."""
import pandas as pd
import pytest

from sportsedge import halftime as H


def _g(away, home, period, played, detail):
    return dict(espn_id="1", away=away, home=home, away_score=50.0, home_score=48.0, period=period, played=played,
                lead=2.0, leader=away, detail=detail)


# Dec 20, about 21:28Z: the moment wave 1 fired
WSH_BKN_Q3 = _g("WSH", "BKN", 3, 26.98, "9:01 - 3rd")
HOU_TOR_LATE_Q2 = _g("HOU", "TOR", 2, 21.42, "2:35 - 2nd")
PHX_MEM_Q1 = _g("PHX", "MEM", 1, 6.0, "6:00 - 1st")


def test_half_state_is_due_from_the_late_2nd_quarter_through_halftime_mistake73():
    assert H.half_state(HOU_TOR_LATE_Q2) == "due"
    assert H.half_state(_g("A", "B", 2, 24.0, "Halftime")) == "due"          # ESPN keeps period 2 at the break
    assert H.half_state(_g("A", "B", 2, 15.0, "9:00 - 2nd")) == "early"
    assert H.half_state(PHX_MEM_Q1) == "early"
    assert H.half_state(WSH_BKN_Q3) == "past"


def test_wave_status_names_the_listed_game_past_the_half_mistake73():
    st = H.wave_status([WSH_BKN_Q3, HOU_TOR_LATE_Q2, PHX_MEM_Q1], ["wsh", "BKN", "HOU", "TOR"])
    assert st["past"] == ["WSH @ BKN (9:01 - 3rd)"]
    assert st["due"] == ["HOU @ TOR (2:35 - 2nd)"]
    assert st["early"] == []                                                  # PHX @ MEM isn't listed
    assert H.wave_status(None, ["WSH"]) == {"early": [], "due": [], "past": []}


def test_run_reports_listed_games_past_the_half_instead_of_dropping_them_silently():
    res = H.run(["WSH", "BKN", "HOU", "TOR"], "t73", "2026-12-20", priced=pd.DataFrame(),
                games=[WSH_BKN_Q3, HOU_TOR_LATE_Q2])
    assert res["missed"] == ["WSH @ BKN (9:01 - 3rd)"]
    assert res["snapshot"] is None                                            # nothing written for an empty board


def test_due_trigger_exit_codes_and_the_shared_watcher_warning(monkeypatch, capsys):
    code, lines = H.due_report([WSH_BKN_Q3], ["WSH", "BKN"])
    assert code == 0 and any("past the half" in ln and "WSH @ BKN" in ln for ln in lines)
    code, lines = H.due_report([PHX_MEM_Q1], ["PHX", "MEM"])
    assert code == 1
    assert H.due_report([], ["PHX", "MEM"]) == (1, ["no listed game is live yet"])
    # two tip waves on one watcher: the earlier game is due, the later one isn't. Since the Dec 22 review the row waits
    # (it fires when every listed game is due or one reaches halftime), then says the later game needs its own watcher
    code, lines = H.due_report([_g("WSH", "BKN", 2, 22.0, "2:00 - 2nd"), _g("HOU", "TOR", 2, 14.0, "10:00 - 2nd")],
                               ["WSH", "BKN", "HOU", "TOR"])
    assert code == 1 and any("waiting for" in ln and "HOU @ TOR" in ln for ln in lines)
    code, lines = H.due_report([_g("WSH", "BKN", 2, 24.0, "Halftime"), _g("HOU", "TOR", 2, 14.0, "10:00 - 2nd")],
                               ["WSH", "BKN", "HOU", "TOR"])
    assert code == 0 and any("HOU @ TOR" in ln and "keep a watcher" in ln for ln in lines)
    monkeypatch.setattr(H.L, "live_games", lambda: [HOU_TOR_LATE_Q2])
    with pytest.raises(SystemExit) as e:
        H.main(["due", "HOU,TOR"])
    assert e.value.code == 0 and "due: HOU @ TOR (2:35 - 2nd)" in capsys.readouterr().out


def test_plan_says_one_watcher_per_row_for_tips_30_minutes_apart():
    board = pd.DataFrame([dict(away=a, home=h, commence=c, player=f"p{i}", stat="pts", line=10.5)
                          for i, (a, h, c) in enumerate([("WSH", "BKN", "2026-12-20T20:10:00Z"),
                                                         ("HOU", "TOR", "2026-12-20T20:40:00Z"),
                                                         ("PHX", "MEM", "2026-12-20T21:10:00Z")])])
    w = H.waves(board)
    assert list(w.games) == ["WSH @ BKN", "HOU @ TOR", "PHX @ MEM"]          # three rows, three watchers
    assert bool(w.iloc[1].first_tip_watcher_covers)                         # the column that was misread
    txt = H.plan_text(board, "2026-12-20")
    assert "One watcher per row" in txt and "MISTAKES #73" in txt and "halftime due" in txt
    assert H.plan_text(pd.DataFrame(), "2026-12-20") == "no props board for 2026-12-20"
