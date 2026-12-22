"""Dec 22: `newsfeed grade 2026-12-21` crashed when a Rotowire short name ('X. Player') belonged to a team with no
rows in the box scores; the empty candidate list was read as a column selection and dropped `key`."""
import pandas as pd

from sportsedge import newsfeed


def test_initial_name_for_team_missing_from_box_does_not_crash():
    box = pd.DataFrame({"team": ["SA"], "player": ["Victor Wembanyama"]})
    box = box.assign(key=box.player.map(newsfeed.name_key))
    log = pd.DataFrame({"player": ["D. Melton"], "team": ["GS"], "key": ["dmelton"]})
    out = newsfeed._resolve_initials(log, box)
    assert out.key.tolist() == ["dmelton"]


def test_initial_name_still_resolves_when_team_is_present():
    box = pd.DataFrame({"team": ["SA"], "player": ["Victor Wembanyama"]})
    box = box.assign(key=box.player.map(newsfeed.name_key))
    log = pd.DataFrame({"player": ["V. Wembanyama"], "team": ["SA"], "key": ["vwembanyama"]})
    out = newsfeed._resolve_initials(log, box)
    assert out.key.tolist() == [newsfeed.name_key("Victor Wembanyama")]
