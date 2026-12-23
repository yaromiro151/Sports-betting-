"""Dec 19 learning review (Fri Dec 18: 12 NBA games, 28 user overrides logged not placed).
MISTAKES #69: at the pre-tip review the held unders' lines weren't read against RULES Dec 7. Bitadze U8.5 (DK 8.5 ->
10.5) and Rollins U14.5 (14.5 -> 15.5) were kept, and three unders whose line had fallen were dropped. Preflight now
compares each unplaced logged pick with DK's line on the pre-tip board.
MISTAKES #70: the overrides were labelled "warning" / "cleanest" by hand. Sensabaugh (model 5.3 vs line 3.5) and
Rollins (a WAIT on a questionable Herro) were called "cleanest". Preflight now prints which kind each non-PASS row is.
MISTAKES #71: LAC @ MIA had no halftime snapshot (ATL @ DEN on Dec 17). `halftime.waves` lists each tip wave with all
its teams, and `halftime.snapshot_gaps` lists the board's games with no snapshot."""
import pandas as pd

from sportsedge import halftime as H
from sportsedge import preflight as PF


def test_late_line_move_blocks_a_held_under_whose_line_rose():
    lvl, msg = PF.late_line_move("under", 8.5, 10.5)          # Bitadze, Wendell Carter Jr. ruled out
    assert lvl == "BLOCK" and "rose 8.5 -> 10.5" in msg and "RULES Dec 7" in msg and "289 props" in msg
    lvl, _ = PF.late_line_move("under", 14.5, 15.5)           # Rollins, Herro questionable
    assert lvl == "BLOCK"


def test_late_line_move_warns_on_the_other_moves_and_ignores_small_ones():
    lvl, msg = PF.late_line_move("under", 22.5, 20.5)         # LaMelo: toward the under, the number left is worse
    assert lvl == "WARN" and "toward it" in msg and "fell 22.5 -> 20.5" in msg
    lvl, msg = PF.late_line_move("over", 5.5, 6.5)            # Hauser: toward the over
    assert lvl == "WARN" and "toward it" in msg
    lvl, msg = PF.late_line_move("over", 7.5, 6.5)            # against an over: RULES covers unders only, so a WARN
    assert lvl == "WARN" and "against it" in msg and "37%" in msg
    assert PF.late_line_move("under", 8.5, 8.5) is None
    assert PF.late_line_move("under", 8.5, float("nan")) is None
    assert PF.late_line_move("under", 8.5, None) is None


def test_line_move_checks_reads_only_unplaced_logged_picks():
    picks = pd.DataFrame([
        dict(source="mine", sport="nba", game="ORL @ BKN", player="Goga Bitadze", stat="pts", side="under", line=8.5),
        dict(source="mine", sport="nba", game="PHX @ MIL", player="Ryan Rollins", stat="pts", side="under", line=14.5),
        dict(source="extra", sport="nba", game="LAL @ MIN", player="LaMelo Ball", stat="pts", side="under", line=22.5),
        dict(source="mine", sport="nba", game="PHX @ MIL", player="Kel'el Ware", stat="pts", side="under", line=14.5),
    ], index=[10, 11, 12, 13])
    priced = pd.DataFrame(dict(player=["Goga Bitadze", "Ryan Rollins", "LaMelo Ball", "Kel'el Ware"],
                               stat=["pts"] * 4, line=[10.5, 15.5, 20.5, 14.5]))
    pp = pd.DataFrame([
        dict(date="2026-12-18", kind="pregame", player="Goga Bitadze", stat="pts", side="under", line=8.5, placed=False),
        dict(date="2026-12-18", kind="pregame", player="Ryan Rollins", stat="pts", side="under", line=14.5, placed=True),
        dict(date="2026-12-18", kind="pregame", player="Kel'el Ware", stat="pts", side="under", line=14.5, placed=False),
    ])
    out = PF.line_move_checks(picks, priced, "2026-12-18", pp=pp)
    assert set(out) == {10}                       # Rollins is placed (keeps his line), LaMelo is an extra row, Ware flat
    assert out[10][0][0] == "BLOCK"
    assert PF.line_move_checks(picks, pd.DataFrame(), "2026-12-18", pp=pp) == {}


def test_override_kind_names_information_blocks_and_waits():
    sensabaugh = [("BLOCK", "rule: role player"),
                  ("BLOCK", "model 5.3 vs line 3.5: data error or news the model doesn't know (weather, QB, role)"),
                  ("BLOCK", "raw edge 25% vs DK's no-vig price: too big, find the reason before betting")]
    lvl, msg = PF.override_kind(sensabaugh)
    assert lvl == "PASS" and "INFORMATION BLOCK" in msg and "model far from the line" in msg
    rollins = [("BLOCK", "pregame points under: this bet type is off (history/learned.json disables nba pts under)"),
               ("WAIT", "teammate Tyler Herro questionable (34 min, played last game)"),
               ("WARN", "line 14.5 vs season avg 11.7: check role")]
    lvl, msg = PF.override_kind(rollins)
    assert "INFORMATION BLOCK" in msg and "a questionable teammate" in msg and "doesn't waive it" in msg


def test_override_kind_caution_only_and_news_warns():
    diabate = [("BLOCK", "rule: not a star"),
               ("BLOCK", "raw edge 23% vs DK's no-vig price: too big, find the reason before betting"),
               ("WARN", "edge from a hot run: 13.0 pts a game last 5 vs 10.5 season (1.24x)")]
    lvl, msg = PF.override_kind(diabate)
    assert lvl == "PASS" and msg.startswith("if overridden: caution only") and "News WARNs" not in msg
    da_silva = [("WARN", "new starter: started the last game, 14% of his games before; price him as a starter or skip "
                         "the under (likely replacement starter)"),
                ("WARN", "raw edge 18%: too big, find the reason before betting")]
    lvl, msg = PF.override_kind(da_silva)
    assert "caution only" in msg and "News WARNs against it: replacement starter" in msg
    assert PF.override_kind([("PASS", "rest: CHA last played Wed Dec 16 vs LAC")]) is None
    assert PF.override_kind([]) is None


def _board():
    games = [("OKC", "CHA", "2026-12-19T00:10:00Z"), ("UTAH", "BOS", "2026-12-19T00:40:00Z"),
             ("LAC", "MIA", "2026-12-19T01:10:00Z"), ("SAC", "NO", "2026-12-19T01:10:00Z")]
    return pd.DataFrame([dict(away=a, home=h, commence=c, player=f"p{i}{j}", stat="pts", line=10.5)
                         for i, (a, h, c) in enumerate(games) for j in range(2)])


def test_waves_list_every_team_in_each_tip_wave():
    w = H.waves(_board())
    assert list(w.tip_utc) == ["00:10Z", "00:40Z", "01:10Z"]
    late = w.iloc[-1]
    assert set(late.teams.split(",")) == {"LAC", "MIA", "SAC", "NO"} and "LAC @ MIA" in late.games
    assert late.tip_et == "8:10 PM"
    assert bool(w.iloc[0].first_tip_watcher_covers) and not bool(late.first_tip_watcher_covers)
    assert H.waves(pd.DataFrame()).empty


def test_snapshot_gaps_lists_games_with_no_halftime_snapshot(tmp_path):
    _board().to_csv(tmp_path / "props_2026-12-18.csv", index=False)
    pd.DataFrame(dict(game=["OKC @ CHA (Halftime, 57-58)", "UTAH @ BOS (2:48 - 2nd, 44-67)"], player=["a", "b"])) \
        .to_csv(tmp_path / "nba_live_2026-12-18_g7.csv", index=False)
    pd.DataFrame(dict(game=["SAC @ NO (Halftime, 59-57)"], player=["c"])) \
        .to_csv(tmp_path / "nba_live_2026-12-18_g810.csv", index=False)
    assert H.snapshot_gaps("2026-12-18", data_dir=tmp_path) == ["LAC @ MIA"]
    assert H.snapshot_gaps("2026-12-19", data_dir=tmp_path) == []
