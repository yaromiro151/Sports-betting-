"""Jan 1 learning review (Thu Dec 31: 9 NBA games). MISTAKES #90: names again. The morning grade printed "Michael PorterJr."
with no space. That row matched; two other name checks didn't:
- the minutes-limit BLOCK (#86) took "III" for Trey Murphy III's last name, so a note that says "Murphy (ankle)" was skipped;
- the official-report check looked up DraftKings' "Herb Jones" under a key the report doesn't have (#88 fixed the other lookup)."""
import pandas as pd
import pytest

from sportsedge import newsfeed as N, preflight as PF, props


def test_suffixes_match_with_or_without_the_space_mistake90():
    for report, box in (("PorterJr.,Michael", "Michael Porter Jr."), ("HardawayJr.,Tim", "Tim Hardaway Jr."),
                        ("ShannonJr,Terrence", "Terrence Shannon Jr."), ("MurphyIII,Trey", "Trey Murphy III")):
        assert N.name_key(report) == N.name_key(box)


def test_the_report_prints_readable_names_mistake90():
    d = N.parse_report("12/31/2026 08:00(ET) LAL@NOP LosAngelesLakers Kessler,Walker Questionable Injury/Illness-Illness\n"
                       "NewOrleansPelicans PorterJr.,Michael Questionable Injury/Illness-Illness\nMurphyIII,Trey Out Rest")
    assert list(d.player) == ["Walker Kessler", "Michael Porter Jr.", "Trey Murphy III"]
    assert [props._norm(p) for p in d.player[1:]] == ["michael porter", "trey murphy"]


def test_every_known_spelling_has_one_key_mistake90():
    for dk, box in (("Carlton Carrington", "Bub Carrington"), ("Herb Jones", "Herbert Jones"), ("Ron Holland", "Ronald Holland II"),
                    ("CenacJr.,Christopher", "Chris Cenac Jr."), ("Niederhauser,YanicKonan", "Yanic Konan Niederhauser")):
        assert N.name_key(dk) == N.name_key(box)
    for dk, box in props.NICKNAMES.items():       # a new DraftKings spelling reaches both lookups
        assert N.name_key(dk) == N.name_key(box)


def test_the_official_report_is_read_for_draftkings_spelling_mistake90():
    official = {N.name_key("Jones,Herbert"): ("Questionable", 1.0)}
    out = PF.official_notes("Herb Jones", "NO", pd.DataFrame(), {}, official)
    assert out and out[0][0] == "WARN" and "Questionable" in out[0][1]


@pytest.mark.parametrize("player,last", [("Trey Murphy III", "Murphy"), ("Ronald Holland II", "Holland"), ("Gary Payton II", "Payton"),
                                         ("Michael Porter Jr.", "Porter"), ("Yang Hansen", "Yang"), ("Tristan da Silva", "da Silva")])
def test_a_minutes_limit_is_read_for_names_with_a_suffix_mistake90(player, last):
    for who in (last, player):
        assert PF.minutes_limit(player, f"{who} (ankle) is available but will be under a minutes restriction Friday.")[0] == "limit"
    other = f"{last} (ankle) is available. Robert Williams III (knee) will be under a minutes restriction Friday."
    assert PF.minutes_limit(player, other) is None
    assert PF.minutes_limit("Robert Williams III", other)[0] == "limit"


def test_a_new_spelling_is_called_out_mistake90():
    box = pd.DataFrame([dict(game_date="2026-12-30", player=p, team=t) for p, t in
                        (("Bub Carrington", "WSH"), ("Will Riley", "WSH"), ("Baba Miller", "LAC"), ("Jaren Jackson Jr.", "MEM"))])
    def listed(*rows):
        return pd.DataFrame([dict(player=p, team=t, key="".join(sorted(p.lower().split())) if raw else N.name_key(p)) for p, t, raw in rows])
    assert N.same_man(listed(("Carl Carrington", "WSH", False)), box) == ["Carl Carrington (WSH) is probably Bub Carrington"]
    assert N.same_man(listed(("Jaren JacksonJr.", "MEM", False), ("Jordan Miller", "LAC", False), ("B. Carrington", "WSH", False),
                             ("Out Allseason", "WSH", False)), box) == []
    both = listed(("Carl Carrington", "WSH", False), ("Bub Carrington", "WSH", False))      # both listed: two men
    assert N.same_man(both, box) == []
