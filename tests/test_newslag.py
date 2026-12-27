"""The news-speed test (user OK Dec 27, paper only): what counts as news, and how the paper bets are picked."""
from datetime import datetime, timedelta, timezone
import json

import pandas as pd

from sportsedge import newslag as L


def test_play_class():
    assert [L.play_class(s) for s in ("Out", "Doubtful", "Questionable", "Day-To-Day", "Probable", "Available", None)] == \
        ["out", "out", "q", "q", "in", "in", "in"]


def test_flips_fire_once_per_piece_of_news():
    known = L.merge_known({"a": "q", "b": "out"}, {"b": "q", "c": "out"})
    assert known == {"a": "q", "b": "q", "c": "out"}                              # the official report wins on b
    assert L.flips({"a": "q", "b": "out"}, {"a": "out", "b": "out"}, known, False) == [("a", "q", "out")]
    assert L.flips({"b": "q", "c": "out"}, {"a": "out", "b": "out", "c": "out"}, known, True) == [("b", "q", "out")]
    assert L.flips({"a": "out", "b": "out"}, {"a": "out"}, known, False) == [("b", "out", "in")]     # off ESPN's list
    assert L.flips({}, {"d": "q"}, known, False) == [] and known["d"] == "q"                 # questionable settles nothing


def test_a_player_missing_from_the_official_report_is_not_cleared():
    known = {"a": "out"}
    assert L.flips({"a": "out"}, {}, known, True) == [] and known["a"] == "out"
    assert L.flips({}, {"z": "out"}, known, True) == [("z", "in", "out")]                     # first listing, nobody had it


T0 = "2026-12-28T00:00:00Z"


def _q(ts, book, player, over, under, line=5.5, stat="reb"):
    return dict(ts=ts, tag="", event_id="g", game="A @ B", commence="2026-12-28T01:00:00Z", book=book, upd=ts, player=player,
                stat=stat, line=line, over=over, under=under)


def _event(**kw):
    return pd.DataFrame([{**dict(day="2026-12-27", ts=T0, source="espn", game="A @ B", event_id="g",
                                 commence="2026-12-28T01:00:00Z", team="A", player="Star Out", old="q", new="out",
                                 avg_min=32.0, fresh=True), **kw}])


def _quotes():
    now, p3 = "2026-12-28T00:00:20Z", "2026-12-28T00:03:20Z"
    rows = [_q(now, "draftkings", "Mate One", -110, -110)] + \
           [_q(now, b, "Mate One", -150, 125) for b in ("fanduel", "betmgm", "espnbet")] + \
           [_q(p3, "draftkings", "Mate One", -145, 120)]
    return pd.DataFrame(rows)


def test_t1_takes_the_stale_dk_side_and_checks_it_was_still_there():
    d = L.paper_bets(_event(), _quotes(), {}, baseline=lambda *a: pd.DataFrame())
    assert d[["rule", "player", "side", "price"]].values.tolist() == [["T1", "Mate One", "over", -110]]
    assert d.still_there[0] == 0 and d.clv[0] > 0                   # gone 3 minutes later; it closed our way


def test_t2_needs_a_fresh_big_absence_and_an_unmoved_line():
    regs = {L.name_key("Mate One"): ("Mate One", "A", 30.0, True)}
    base = lambda over: (lambda *a: pd.DataFrame([_q("x", "draftkings", "Mate One", over, -110)]))
    rules = lambda d: set(d.rule) if len(d) else set()
    assert "T2" in rules(L.paper_bets(_event(), _quotes(), regs, baseline=base(-105)))
    assert "T2" not in rules(L.paper_bets(_event(), _quotes(), regs, baseline=base(-135)))             # it moved
    assert "T2" not in rules(L.paper_bets(_event(fresh=False), _quotes(), regs, baseline=base(-105)))
    assert "T2" not in rules(L.paper_bets(_event(old="out", new="in"), _quotes(), regs, baseline=base(-105)))


def test_no_bet_when_the_pull_came_late():
    q = _quotes().assign(ts="2026-12-28T00:20:00Z")
    assert L.paper_bets(_event(), q, {}, baseline=lambda *a: pd.DataFrame()).empty


def test_owed_pulls_and_credits_carry_over(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "STATE", tmp_path / "s.json")
    now = datetime(2026, 12, 27, 23, 0, tzinfo=timezone.utc)
    L.STATE.write_text(json.dumps(dict(day="2026-12-27", ts=(now - timedelta(hours=1)).isoformat(), spent=40, espn={},
                                       official={}, known={}, queue=[(now.isoformat(), "g", "close"), (now.isoformat(), "x", "close")])))
    spent, queue = L._carried("2026-12-27", [dict(id="g")])
    assert spent == 40 and [(q[1]["id"], q[2]) for q in queue] == [("g", "close")]
    assert L._carried("2026-12-28", [dict(id="g")]) == (0, [])
    assert L._load_state(now, "2026-12-27") is None                 # the status picture is too old to diff against
