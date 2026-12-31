"""MISTAKES #86 (Dec 30): a minutes limit on a player's ESPN page note stops an over. The notes are ESPN's own wording."""
import pandas as pd
import pytest

from sportsedge import preflight as PF

DUREN = ("Duren (hamstring) is available for Wednesday's game against the Pelicans, Vincent Goodwill of ESPN.com reports. "
         "Duren initially returned from the right hamstring injury on Dec. 16, but went on to miss the next six games "
         "after experiencing discomfort during his pregame routine on Dec. 18. He'll likely have some strict minutes "
         "restrictions as he's eased back into things, but his return will mean fewer minutes for Paul Reed and Tolu "
         "Smith (knee).")
ESSENGUE = ("Essengue (hip) is available for Saturday's game against the Pistons. Patrick Williams (hamstring) and Jalen "
            "Smith (calf) have both been ruled out, though Caleb Wilson (hand) is returning from a 20-game absence and "
            "will be under a minutes restriction, so Essengue should still earn a decent amount of playing time.")
WILSON = ("Head coach Tiago Splitter expects the rookie forward to eventually reclaim his starting role, though his "
          "minutes will remain closely monitored for now.")
NOW = "2026-12-31T01:15Z"
WHEN = pd.Timestamp("2026-12-30T22:25:50Z")


@pytest.mark.parametrize("player,text,want", [
    ("Jalen Duren", DUREN, "limit"),
    ("Damian Lillard", "The veteran guard finished as Portland's second-leading scorer while operating under a minutes "
                       "restriction, and he'll likely be eased into a more substantial workload.", "limit"),
    ("A Player", "He will be limited to about 20 minutes Wednesday.", "limit"),
    ("A Player", "He came off the bench under a minutes restriction.", "limit"),
    ("Caleb Wilson", WILSON, "monitored"),
    ("Noa Essengue", ESSENGUE, None),                 # about a teammate
    ("Caleb Wilson", ESSENGUE, "limit"),
    ("A Player", "He won't have a minutes restriction in his return.", None),
    ("A Player", "He is available and is no longer on a minutes limit.", None),
    ("A Player", "His minutes restriction has been lifted.", None),
    ("Tyrese Maxey", "Maxey followed up with another efficient outing despite limited minutes due to the lopsided score.",
     None),
    ("Anfernee Simons", "His inconsistent workload limits his fantasy appeal.", None),
    ("Oso Ighodaro", "Limited offensive involvement continue to restrict Ighodaro's fantasy appeal.", None),
])
def test_wording(player, text, want):
    hit = PF.minutes_limit(player, text)
    assert (hit[0] if hit else None) == want


def test_over_blocks_under_warns_and_old_notes_dont_count():
    notes = {PF._norm("Jalen Duren"): (DUREN, WHEN), PF._norm("Caleb Wilson"): (WILSON, WHEN)}
    assert PF.limit_check("Jalen Duren", "over", notes, NOW)[0] == "BLOCK"
    assert PF.limit_check("Jalen Duren", "under", notes, NOW)[0] == "WARN"
    assert PF.limit_check("Caleb Wilson", "over", notes, NOW)[0] == "WARN"
    assert PF.limit_check("Jalen Duren", "over", notes, "2027-01-03T00:00Z") is None
    assert PF.limit_check("Someone Else", "over", notes, NOW) is None
    assert PF.limit_check("Jalen Duren", "over", {PF._norm("Jalen Duren"): (DUREN, pd.NaT)}, NOW) is None


def test_espn_page_time_is_read_as_pacific():
    assert PF._note_time("Wed Dec 30 14:25:50 PST 2026") == WHEN
    assert pd.isna(PF._note_time(None))


def test_it_is_information_not_caution():
    msg = PF.limit_check("Jalen Duren", "over", {PF._norm("Jalen Duren"): (DUREN, WHEN)}, NOW)
    assert "INFORMATION BLOCK" in PF.override_kind([msg])[1] and "minutes limit" in PF.override_kind([msg])[1]


def test_notes_come_from_the_player_page_and_errors_are_skipped(monkeypatch):
    from sportsedge.sources import espn

    def fake(url, params=None, retries=3):
        if url.endswith("/teams"):
            return {"sports": [{"leagues": [{"teams": [{"team": {"abbreviation": "DET", "id": "8"}}]}]}]}
        if url.endswith("/roster"):
            return {"athletes": [{"id": "1", "displayName": "Jalen Duren"}, {"id": "2", "displayName": "Ausar Thompson"}]}
        assert "/athletes/1/" in url                  # only the picked player is read
        return {"rotowire": {"headline": "", "story": DUREN, "published": "Wed Dec 30 14:25:50 PST 2026"}}
    monkeypatch.setattr(espn, "get_json", fake)
    assert PF.nba_player_notes(["Jalen Duren"], {"DET", "NO"}) == {PF._norm("Jalen Duren"): (DUREN, WHEN)}
    monkeypatch.setattr(espn, "get_json", lambda *a, **k: 1 / 0)
    assert PF.nba_player_notes(["Jalen Duren"], {"DET"}) == {}
