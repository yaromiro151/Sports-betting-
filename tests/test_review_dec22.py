"""Dec 22 learning review (Mon Dec 21: 10 NBA games, NE @ KC; first day at the learned weight 0.10).

MISTAKES #74: since Dec 20 the pre-tip re-price is saved as data/priced_<date>-pretip.csv, and `preflight.run` read
data/priced_<date>.csv (the 11:47 board) only. On Dec 21, 8 of 15 NBA pre-tip sides came out "not on today's priced
board: can't re-check model or market" although all 8 were on the pre-tip board, and Jordan Poole U2.5 ast (+129 on the
pre-tip board, model 0.779 for the under: a 34% raw edge) got a WAIT instead of the raw-edge BLOCK. Now the gate reads
the pre-tip board when it exists, says which board it read, and `--board` overrides.

Halftime trigger (MISTAKES #73 follow-up): on Dec 21 the `due` trigger fired when the first game of each multi-game row
reached the last 4 minutes of the 2nd (PHI @ CHA 3:45, CHI @ MIA 3:53, MIL @ SA 3:52) with the other games of the same
tip 0.4-1.3 game minutes short of the window (NY @ CLE 5:06, SAC @ ORL 4:51, POR @ BKN 5:17, PHX @ MIN 4:21, MEM @ NO
5:11), and printed "a separate wave, keep a watcher on it" for games that tipped at the same time. Now a row fires when
every listed game is due, or as soon as one reaches halftime (so a slow game can't make the watcher miss the fast one),
and only a game well short of its half (more than `WAVE_GAP_MIN` game minutes) is called a separate wave."""
import pandas as pd

from sportsedge import halftime as H
from sportsedge import preflight as PF

DATE = "2026-12-21"
COLS = ["matchup", "player", "team", "opp", "stat", "line", "over", "under", "mu", "season", "l5", "model_over",
        "edge_over", "edge_under", "rule_ok", "rule_note", "usage", "mkt_ok_o", "mkt_ok_u"]
# the real rows (data/priced_2026-12-21.csv at 11:47; data/priced_2026-12-21-pretip.csv at 23:40Z)
KOLEK_1147 = ["NY @ CLE", "Tyler Kolek", "NY", "CLE", "ast", 7.5, -107, -123, 3.9, 3.7, 3.6, 0.073, -0.444, 0.376,
              False, "role player", 1.0, False, True]
KOLEK_PRETIP = ["NY @ CLE", "Tyler Kolek", "NY", "CLE", "ast", 7.5, 100, -132, 3.9, 3.7, 3.6, 0.073, -0.427, 0.358,
                False, "role player", 1.0, True, False]
POOLE_PRETIP = ["POR @ BKN", "Jordan Poole", "BKN", "POR", "ast", 2.5, -171, 129, 1.6, 2.5, 1.0, 0.221, -0.410, 0.342,
                False, "role player", 1.0, False, True]


def _boards(tmp_path, pretip=True):
    d = tmp_path / "data"
    d.mkdir(exist_ok=True)
    pd.DataFrame([KOLEK_1147], columns=COLS).to_csv(d / f"priced_{DATE}.csv", index=False)
    if pretip:
        pd.DataFrame([KOLEK_PRETIP, POOLE_PRETIP], columns=COLS).to_csv(d / f"priced_{DATE}-pretip.csv", index=False)
    return d


def test_board_path_prefers_the_pretip_board_mistake74(tmp_path):
    d = _boards(tmp_path, pretip=False)
    assert PF.board_path(DATE, "nba", data_dir=d).name == f"priced_{DATE}.csv"
    _boards(tmp_path, pretip=True)
    assert PF.board_path(DATE, "nba", data_dir=d).name == f"priced_{DATE}-pretip.csv"
    # NFL: same rule on its own file names
    assert PF.board_path(DATE, "nfl", data_dir=d).name == f"nfl_priced_{DATE}.csv"
    (d / f"nfl_priced_{DATE}-pretip.csv").write_text("player,stat,line\n")
    assert PF.board_path(DATE, "nfl", data_dir=d).name == f"nfl_priced_{DATE}-pretip.csv"
    # --board wins
    assert PF.board_path(DATE, "nba", data_dir=d, board=str(d / f"priced_{DATE}.csv")).name == f"priced_{DATE}.csv"


def _run_poole(monkeypatch, tmp_path, pretip):
    """`preflight.run` on Poole U2.5 ast with ROOT in a temp folder: the boards above, an empty pick log, no box,
    no injuries, no rosters (nothing touches the network)."""
    from sportsedge import props as P
    _boards(tmp_path, pretip=pretip)
    h = tmp_path / "history"
    h.mkdir(exist_ok=True)
    pd.DataFrame(columns=["date", "sport", "kind", "game", "player", "stat", "side", "line", "placed"]).to_csv(
        h / "prop_picks.csv", index=False)
    pd.DataFrame(columns=["date", "sport", "game", "player", "stat", "side", "line"]).to_csv(
        h / "challenge_bets.csv", index=False)
    picks = tmp_path / "pretip.csv"
    pd.DataFrame([dict(sport="nba", game="POR @ BKN", player="Jordan Poole", stat="ast", side="under",
                       line=2.5)]).to_csv(picks, index=False)
    monkeypatch.setattr(PF, "ROOT", tmp_path)
    monkeypatch.setattr(P, "load_boxscores", lambda season: pd.DataFrame(
        columns=["player", "team", "game_date", "min", "starter", "pts", "reb", "ast", "3pm"]))
    monkeypatch.setattr(P, "load_injuries", lambda: pd.DataFrame(columns=["player", "status", "team_name", "comment"]))
    monkeypatch.setattr(PF, "nba_rosters", lambda teams: {})
    monkeypatch.setattr("sportsedge.staking._ENV_WEIGHT", None)
    monkeypatch.setattr("sportsedge.learn.load", lambda: {"model_weight": 0.10, "disabled": [], "stake_mult": 1.0})
    return PF.run(DATE, extra_csv=str(picks)).iloc[0]


def test_pretip_gate_judges_the_pretip_board_mistake74(monkeypatch, tmp_path):
    r = _run_poole(monkeypatch, tmp_path, pretip=True)
    assert r.board == f"priced_{DATE}-pretip.csv"
    assert "not on today's priced board" not in r.reasons
    assert r.verdict == "BLOCK" and "raw edge" in r.reasons          # 34% raw edge on a pregame under (>= 20%)


def test_without_a_pretip_board_the_gate_says_so_and_records_the_1147_board(monkeypatch, tmp_path):
    r = _run_poole(monkeypatch, tmp_path, pretip=False)
    assert r.board == f"priced_{DATE}.csv"
    assert "not on today's priced board" in r.reasons                 # Dec 21 as it happened


def _g(away, home, period, played, detail):
    return dict(espn_id="1", away=away, home=home, away_score=50.0, home_score=48.0, period=period, played=played,
                lead=2.0, leader=away, detail=detail)


# Dec 21 row 1 as the trigger saw it (7:10 PM tips): PHI @ CHA due, the other two just short of the window
PHI_CHA = _g("PHI", "CHA", 2, 20.25, "3:45 - 2nd")
NY_CLE = _g("NY", "CLE", 2, 18.9, "5:06 - 2nd")
SAC_ORL = _g("SAC", "ORL", 2, 19.15, "4:51 - 2nd")
ROW1 = ["PHI", "CHA", "NY", "CLE", "SAC", "ORL"]


def test_a_row_waits_for_its_slower_games_instead_of_calling_them_a_separate_wave():
    code, lines = H.due_report([PHI_CHA, NY_CLE, SAC_ORL], ROW1)
    assert code == 1                                                   # wait: NY @ CLE and SAC @ ORL are almost there
    assert not any("separate wave" in ln for ln in lines)
    assert any("waiting for" in ln and "NY @ CLE" in ln for ln in lines)
    # every game due: fire, no wave warning
    code, lines = H.due_report([PHI_CHA, _g("NY", "CLE", 2, 20.1, "3:54 - 2nd"), _g("SAC", "ORL", 2, 20.4, "3:36 - 2nd")],
                               ROW1)
    assert code == 0 and not any("separate wave" in ln for ln in lines)


def test_the_first_game_at_halftime_fires_the_row_so_a_slow_game_cannot_cost_it_its_half():
    code, lines = H.due_report([_g("PHI", "CHA", 2, 24.0, "Halftime"), NY_CLE, SAC_ORL], ROW1)
    assert code == 0
    assert not any("separate wave" in ln for ln in lines)             # 0.9-1.1 game minutes short: same row
    # a game well short of its half when the row fires is another tip wave (Dec 20: WSH @ BKN and HOU @ TOR)
    code, lines = H.due_report([_g("WSH", "BKN", 2, 24.0, "Halftime"), _g("HOU", "TOR", 2, 13.0, "11:00 - 2nd")],
                               ["WSH", "BKN", "HOU", "TOR"])
    assert code == 0 and any("HOU @ TOR" in ln and "separate wave" in ln for ln in lines)


def test_board_path_takes_the_newest_pretip_board_mistake76(tmp_path):
    """Dec 26: -pretip2 (the later-games re-price) must beat -pretip and the 11:47 board, for NBA and NFL."""
    d = tmp_path
    for n in (f"priced_{DATE}.csv", f"priced_{DATE}-pretip.csv", f"priced_{DATE}-pretip2.csv", f"nfl_priced_{DATE}.csv",
              f"nfl_priced_{DATE}-pretip2.csv", f"priced_{DATE}-pretip-old.csv"):
        (d / n).write_text("x\n")
    assert PF.board_path(DATE, "nba", data_dir=d).name == f"priced_{DATE}-pretip2.csv"
    assert PF.board_path(DATE, "nfl", data_dir=d).name == f"nfl_priced_{DATE}-pretip2.csv"
    (d / f"priced_{DATE}-pretip10.csv").write_text("x\n")
    assert PF.board_path(DATE, "nba", data_dir=d).name == f"priced_{DATE}-pretip10.csv"
