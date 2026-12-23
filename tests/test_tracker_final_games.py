"""Dec 7 review: Brunson 3pm U2.5 (WSH @ NY, Dec 6) stayed ungraded because final_games turned ESPN's
NBA "WSH" into the NFL's "WAS", so the NBA pick's game never matched a finished game."""
from sportsedge import tracker
from sportsedge.sources import espn


def _scoreboard(away, home):
    return {"events": [{"status": {"type": {"completed": True}}, "competitions": [{"competitors": [
        {"homeAway": "away", "team": {"abbreviation": away}},
        {"homeAway": "home", "team": {"abbreviation": home}}]}]}]}


def test_nba_keeps_espn_wsh(monkeypatch):
    monkeypatch.setattr(espn, "get_json", lambda url, *a, **k: _scoreboard("WSH", "NY"))
    assert tracker.final_games("nba", "2026-12-06") == {"WSH @ NY"}


def test_nfl_still_maps_to_nflverse(monkeypatch):
    monkeypatch.setattr(espn, "get_json", lambda url, *a, **k: _scoreboard("WSH", "LAR"))
    assert tracker.final_games("nfl", "2026-12-06") == {"WAS @ LA"}
