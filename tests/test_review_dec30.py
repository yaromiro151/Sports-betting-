"""Dec 30 learning review (Tue Dec 29: 9 NBA games).
MISTAKES #85: at the HOU @ LAL half (03:53 left in the 2nd) the live gate WARNed on Grimes O10.5 points that the official
injury report, saved five hours earlier, had teammate Luka Doncic Questionable. He had been cleared before the tip and had
played 14 minutes; the snapshot the gate was reading had his lines. A pregame status now drops out once he has minutes in the
live snapshot. Someone who isn't in it still gets the WARN, and so does every pregame pick."""
import pandas as pd

from sportsedge import halftime as H
from sportsedge import preflight as PF
from sportsedge.newsfeed import name_key

BOX = pd.DataFrame([dict(player=p, _n=PF._norm(p), team="LAL", game_date=f"2026-12-{d:02d}", min=m)
                    for p, m in (("Quentin Grimes", 28.0), ("Luka Doncic", 36.0), ("Austin Reaves", 35.0))
                    for d in range(10, 20)])
OFFICIAL = {name_key(p): ("Questionable", 5.0) for p in ("Luka Doncic", "Austin Reaves", "Quentin Grimes")}
SNAP = pd.DataFrame([dict(player="Luka Doncic", stat="pts", line=38.5, mins=14.0),
                     dict(player="Quentin Grimes", stat="pts", line=10.5, mins=10.0),
                     dict(player="Austin Reaves", stat="pts", line=20.5, mins=0.0)])


def notes(live):
    return [m for _, m in PF.official_notes("Quentin Grimes", "LAL", BOX, {}, OFFICIAL, PF.on_court(live))]


def test_a_man_on_the_floor_is_not_questionable_mistake85():
    got = notes(SNAP)
    assert len(got) == 1 and "teammate Austin Reaves Questionable" in got[0]      # no minutes yet: still flagged


def test_a_pregame_pick_keeps_every_official_note_mistake85():
    assert PF.on_court(None) == set() and PF.on_court(pd.DataFrame()) == set()
    got = notes(None)
    assert len(got) == 3 and any("Luka Doncic Questionable" in m for m in got)


def test_the_plan_says_a_wait_in_front_of_a_watcher_uses_up_its_two_hours():
    b = pd.DataFrame([dict(away="HOU", home="LAL", commence="2026-12-30T03:40:00Z")])
    assert "Don't put a wait in front of it" in H.plan_text(b, "2026-12-29")
