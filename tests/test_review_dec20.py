"""Dec 20 learning review (Sat Dec 19: 4 NBA games, SEA @ PHI and CHI @ BUF; two halftime picks, no pregame picks).
MISTAKES #72: the morning re-run (`python -m sportsedge.preflight <yesterday>`) returned at "No picks to check" before
its ungated-live check (#39), so on a day with live picks and no pregame picks (Dec 17, Dec 19) that check never ran.
Both days' live picks had been gated; the check now runs on such days and says so."""
import pandas as pd

from sportsedge import preflight as PF

COLS = dict(sport="nba", game="ORL @ ATL", side="over", price=-125.0, model_p=0.761, stake=4.0, result="L", final=7.0,
            profit=-1.0, placed=False, logged_at="2026-12-20T01:02Z")


def _root(tmp_path, monkeypatch, picks):
    (tmp_path / "history/preflight").mkdir(parents=True)
    pd.DataFrame(picks, columns=["date", "sport", "kind", "game", "player", "stat", "side", "line", "price", "model_p",
                                 "stake", "result", "final", "profit", "placed", "logged_at"]
                 ).to_csv(tmp_path / "history/prop_picks.csv", index=False)
    pd.DataFrame(columns=["id", "date", "sport", "game", "player", "stat", "side", "line", "price", "stake"]
                 ).to_csv(tmp_path / "history/challenge_bets.csv", index=False)
    monkeypatch.setattr(PF, "ROOT", tmp_path)


def _carter(**kw):
    return {**COLS, "date": "2026-12-19", "kind": "live", "player": "Wendell Carter Jr", "stat": "pts", "line": 9.5, **kw}


def test_morning_rerun_runs_the_ungated_check_on_a_live_only_day(tmp_path, monkeypatch, capsys):
    _root(tmp_path, monkeypatch, [_carter()])
    PF.main(["2026-12-19"])
    out = capsys.readouterr().out
    assert "No picks to check for 2026-12-19." in out
    assert "UNGATED live pick (MISTAKES #39): Wendell Carter Jr over 9.5 pts (ORL @ ATL)" in out


def test_morning_rerun_says_the_live_picks_were_gated(tmp_path, monkeypatch, capsys):
    _root(tmp_path, monkeypatch, [_carter()])
    pd.DataFrame([dict(source="extra", sport="nba", game="ORL @ ATL", team="ORL", player="Wendell Carter Jr",
                       stat="pts", side="over", line=9.5, verdict="WARN", reasons="WARN: pregame rule: not a star")]
                 ).to_csv(tmp_path / "history/preflight/2026-12-19-live-nba_live_2026-12-19_g710.csv", index=False)
    PF.main(["2026-12-19"])
    out = capsys.readouterr().out
    assert "UNGATED" not in out
    assert "Live picks for 2026-12-19: 1 logged, all gated (MISTAKES #39)." in out


def test_ungated_report_is_silent_without_live_picks(tmp_path, monkeypatch, capsys):
    _root(tmp_path, monkeypatch, [_carter(date="2026-12-18")])
    assert PF.ungated_report("2026-12-19") == []
    PF.main(["2026-12-19"])
    assert capsys.readouterr().out.strip() == "No picks to check for 2026-12-19."


def test_ungated_report_quotes_the_logged_reason(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch, [_carter()])
    pd.DataFrame([dict(date="2026-12-19", player="Wendell Carter Jr", stat="pts", line=9.5,
                       reason="no live snapshot saved")]).to_csv(tmp_path / "history/preflight/2026-12-19-ungated.csv",
                                                                 index=False)
    (line,) = PF.ungated_report("2026-12-19")
    assert line.endswith("(logged as: no live snapshot saved)")
