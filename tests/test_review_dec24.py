"""Dec 24 review: the official report's "Available" rows that didn't play on Dec 23 (13 of 21 played).

Seven of the eight were two-way or assigned players that the report itself prints as "Available GLeague-Two-Way" /
"Available GLeague-OnAssignment" (the parser reads them as printed; not a name-match or parse error). The eighth was
an end-of-bench player (2 minutes a game). The morning grade now shows the G League rows apart."""
import pandas as pd

from sportsedge import newsfeed as N


def test_parser_reads_gleague_available_rows_as_printed():
    text = "\n".join([
        "12/23/2026 07:10(ET) CHI@MIA ChicagoBulls Williams,Patrick Out Injury/Illness-LeftFoot;Soreness",
        "MiamiHeat Donaldson,Tre Available GLeague-Two-Way",
        "Wiggins,Andrew Available Injury/Illness-LowBackSpasms",
        "BostonCeltics CenacJr.,Christopher Available GLeague-OnAssignment",
    ])
    d = N.parse_report(text).set_index("player")
    assert d.loc["Tre Donaldson", "status"] == "Available"
    assert d.loc["Tre Donaldson", "reason"] == "GLeague-Two-Way"
    assert d.loc["Christopher Cenac Jr.", "reason"] == "GLeague-OnAssignment"
    assert all(N.GLEAGUE.search(r) for r in ["GLeague-Two-Way", "G League - On Assignment"])
    assert not N.GLEAGUE.search("Injury/Illness-LowBackSpasms")


def _row(player, team, status, reason):
    return dict(ts_utc="2026-12-23T23:41Z", day="2026-12-23", source="official", team=team, player=player,
                key=N.name_key(player), status=status, reason=reason, proj_min=None, starter=None)


def test_grade_shows_gleague_available_apart():
    day = "2026-12-23"
    log = pd.DataFrame([
        _row("Tre Donaldson", "MIA", "Available", "GLeague-Two-Way"),          # two-way, didn't play
        _row("Keshad Johnson", "MIA", "Available", "GLeague-Two-Way"),         # two-way, didn't play
        _row("Andrew Wiggins", "MIA", "Available", "Injury/Illness-LowBackSpasms"),   # played
        _row("Patrick Williams", "CHI", "Out", "Injury/Illness-LeftFoot"),     # sat
    ])
    box = pd.DataFrame([
        dict(game_date=day, team="MIA", player="Andrew Wiggins", min=14, starter=False),
        dict(game_date=day, team="CHI", player="Nic Claxton", min=20, starter=True),
    ])
    r = N.grade(day, box=box, log=log, save=False)
    assert r["official"]["Available"] == "1/3 played"          # unchanged: the raw count stays comparable
    assert r["official_gleague"] == {"Available": "0/2 played"}
    assert r["official_ex_gleague"]["Available"] == "1/1 played"
    assert r["official_ex_gleague"]["Out"] == "0/1 played"


def test_grade_without_reason_column_has_no_gleague_keys():
    day = "2026-12-23"
    log = pd.DataFrame([dict(ts_utc="2026-12-23T23:41Z", day=day, source="official", team="MIA",
                             player="Andrew Wiggins", key=N.name_key("Andrew Wiggins"), status="Available",
                             proj_min=None, starter=None)])
    box = pd.DataFrame([dict(game_date=day, team="MIA", player="Andrew Wiggins", min=14, starter=False)])
    r = N.grade(day, box=box, log=log, save=False)
    assert r["official"]["Available"] == "1/1 played"
    assert "official_gleague" not in r
