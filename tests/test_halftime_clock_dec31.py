"""MISTAKES #89: ESPN can reset the clock to 12:00 (NFL 15:00) during a break, before the period changes."""
import pandas as pd

from sportsedge import live as L, nfllive


def comp(name, period, clock):
    return {"status": {"period": period, "clock": clock, "type": {"name": name, "state": "in"}}}


def test_halftime_is_24_minutes_whatever_the_clock_says():
    assert L.game_clock(comp("STATUS_HALFTIME", 2, 720.0)) == (2, 24.0)
    assert L.game_clock(comp("STATUS_HALFTIME", 2, 0.0)) == (2, 24.0)


def test_end_of_a_quarter_is_the_whole_quarter():
    assert L.game_clock(comp("STATUS_END_PERIOD", 3, 720.0)) == (3, 36.0)
    assert L.game_clock(comp("STATUS_END_PERIOD", 1, 0.0)) == (1, 12.0)


def test_a_running_clock_is_unchanged():
    assert L.game_clock(comp("STATUS_IN_PROGRESS", 2, 211.0)) == (2, 12 + (12 - 211 / 60))
    assert L.game_clock(comp("STATUS_IN_PROGRESS", 3, 720.0)) == (3, 24.0)


def test_a_clock_behind_the_box_score_is_caught():
    box = pd.DataFrame({"player": ["A", "B"], "min": [21.0, 8.0]})
    assert L.clock_wrong(box, {"played": 12.0})
    assert not L.clock_wrong(box, {"played": 24.0})
    assert not L.clock_wrong(box, {"played": 20.0})          # the box may run a minute or so ahead
    assert not L.clock_wrong(box.head(0), {"played": 12.0})


def test_check_skips_a_game_with_a_wrong_clock(monkeypatch, capsys):
    g = dict(espn_id="1", home="CHA", away="SA", home_score=58.0, away_score=55.0, period=2, played=12.0, lead=3.0,
             leader="CHA", detail="Halftime")
    monkeypatch.setattr(L, "live_games", lambda: [g])
    monkeypatch.setattr(L.P, "load_boxscores", lambda *_: pd.DataFrame())
    from sportsedge.sources import oddsapi
    monkeypatch.setattr(oddsapi, "props", lambda ids: (pd.DataFrame([{"player": "A", "line": 1.5}]), 100))
    monkeypatch.setattr(L, "live_box", lambda *_: pd.DataFrame({"player": ["A"], "min": [21.0]}))
    monkeypatch.setattr(L, "price_live", lambda *_: (_ for _ in ()).throw(AssertionError("priced on a wrong clock")))
    _, priced, _ = L.check(event_map={"1": "x"}, force=["SA", "CHA"])
    assert priced.empty and "CLOCK WRONG SA @ CHA" in capsys.readouterr().out


def test_nfl_halftime_is_30_minutes(monkeypatch):
    side = lambda ha, ab: {"homeAway": ha, "team": {"abbreviation": ab}, "score": "7"}
    st = {"period": 2, "displayClock": "15:00", "type": {"name": "STATUS_HALFTIME", "state": "in", "shortDetail": "Halftime"}}
    monkeypatch.setattr(nfllive, "get_json", lambda *a, **k: {
        "header": {"competitions": [{"competitors": [side("home", "CIN"), side("away", "BAL")], "status": st}]}})
    assert nfllive.live_state("1")[0]["played"] == 30.0
