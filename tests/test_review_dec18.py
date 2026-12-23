"""Dec 18 learning review (Thu Dec 17: POR @ IND, DAL @ PHI, ATL @ DEN; TNF SF @ LAC).
MISTAKES #68: a halftime KEEP note said "PHI is not on a back-to-back (it played MEM Tuesday)"; PHI's last game was
Mon Dec 14 @ ORL. The live gate now prints each pick's team rest from the box (PASS-level: a fact, not a verdict).
Also: the official report writes "PhilonJr.,Labaron" with no space before the suffix. That is not a parsing bug
(he was a DNP-Coach's Decision on Dec 17); these tests keep the key and the grading right for that form."""
import pandas as pd

from sportsedge import newsfeed as N
from sportsedge import preflight as PF


def _box():
    rows = [
        # PHI: Fri Dec 12 vs ORL, Mon Dec 14 @ ORL; DAL: Mon Dec 14 vs MIL, Wed Dec 16 @ BKN
        dict(game_date="2026-12-12", team="PHI", opp="ORL", home=1, player="LeBron James", min=33),
        dict(game_date="2026-12-14", team="PHI", opp="ORL", home=0, player="LeBron James", min=29),
        dict(game_date="2026-12-14", team="DAL", opp="MIL", home=1, player="Santi Aldama", min=15),
        dict(game_date="2026-12-16", team="DAL", opp="BKN", home=0, player="Santi Aldama", min=15),
        dict(game_date="2026-12-17", team="DAL", opp="PHI", home=0, player="Santi Aldama", min=39),  # the game itself
    ]
    return pd.DataFrame(rows)


def test_rest_note_reads_the_last_game_from_the_box():
    msg = PF.rest_note(_box(), "PHI", "2026-12-17")
    assert "PHI last played Mon Dec 14 @ ORL" in msg and "3 days" in msg and "not a back-to-back" in msg
    assert "MEM" not in msg


def test_rest_note_flags_the_second_night_of_a_back_to_back():
    msg = PF.rest_note(_box(), "DAL", "2026-12-17")
    assert "2nd night of a back-to-back" in msg and "Wed Dec 16 @ BKN" in msg
    assert "12-23 (35 lines" in msg


def test_rest_note_ignores_the_game_day_and_unknown_teams():
    assert PF.rest_note(_box(), "DAL", "2026-12-16").startswith("rest: DAL last played Mon Dec 14 vs MIL")
    assert PF.rest_note(_box(), "?", "2026-12-17") is None
    assert PF.rest_note(_box(), "BOS", "2026-12-17") is None


def test_rest_checks_are_pass_level_and_keyed_by_pick_row():
    picks = pd.DataFrame([dict(sport="nba", game="DAL @ PHI", player="Santi Aldama", stat="pts", side="over", line=16.5),
                          dict(sport="nba", game="DAL @ PHI", player="LeBron James", stat="pts", side="over", line=20.5)],
                         index=[7, 9])
    out = PF.rest_checks(picks, _box()[_box().game_date < "2026-12-17"], "2026-12-17")
    assert set(out) == {7, 9}
    assert all(lvl == "PASS" for msgs in out.values() for lvl, _ in msgs)   # never changes a verdict
    assert "back-to-back (played Wed Dec 16" in out[7][0][1]
    assert "PHI last played" in out[9][0][1]


def test_name_key_handles_a_suffix_with_no_space():
    k = N.name_key("Labaron Philon Jr.")
    assert N.name_key("PhilonJr.,Labaron") == k == N.name_key("Labaron PhilonJr.") == N.name_key("Labaron Philon")


def test_grade_official_available_but_dnp_is_not_played_and_keys_match_the_box():
    """Dec 17: Philon was official Available ('PhilonJr.,Labaron' -> 'Labaron PhilonJr.'), ESPN Day-To-Day, and a
    DNP-Coach's Decision. On a night he plays, the same key must find his box minutes."""
    day = "2026-12-17"
    log = pd.DataFrame([
        dict(ts_utc="2026-12-17T23:31Z", day=day, source="official", team="PHI", player="Labaron PhilonJr.",
             key=N.name_key("PhilonJr.,Labaron"), status="Available"),
        dict(ts_utc="2026-12-17T23:31Z", day=day, source="espn", team="PHI", player="Labaron Philon Jr.",
             key=N.name_key("Labaron Philon Jr."), status="Day-To-Day"),
    ]).assign(proj_min=float("nan"), starter=False)
    hist = [dict(game_date=f"2026-12-{d:02d}", team="PHI", player="Labaron Philon Jr.", min=10, starter=False)
            for d in range(1, 11)]
    dnp = pd.DataFrame(hist + [dict(game_date=day, team="PHI", player="Tyrese Maxey", min=33, starter=True)])
    r = N.grade(day, box=dnp, log=log, save=False)
    assert r["official"]["Available"] == "0/1 played"
    assert r["disagree"] == [dict(player="Labaron PhilonJr.", status="Available", status_espn="Day-To-Day",
                                  played=False)]
    played = pd.DataFrame(hist + [dict(game_date=day, team="PHI", player="Labaron Philon Jr.", min=12, starter=False)])
    assert N.grade(day, box=played, log=log, save=False)["official"]["Available"] == "1/1 played"
