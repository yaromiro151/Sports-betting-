import pandas as pd

from sportsedge import tracker


def test_log_sets_placed_and_logged_at(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    tracker.log([dict(date="2026-12-06", sport="nba", kind="under", game="A @ B", player="Joe Smith",
                      stat="pts", side="under", line=10.5, price=-110, model_p=0.6, stake=5)])
    df = tracker.load()
    assert bool(df.placed.iloc[0]) is True
    assert isinstance(df.logged_at.iloc[0], str) and df.logged_at.iloc[0].endswith("Z")
    tracker.set_placed("2026-12-06", "Joe Smith Jr.", "pts", False)
    assert not bool(tracker.load().placed.iloc[0])


def test_old_files_without_new_columns_load(tmp_path, monkeypatch):
    p = tmp_path / "picks.csv"
    pd.DataFrame([dict(date="2026-11-01", sport="nba", kind="card", game="A @ B", player="X", stat="ast",
                       side="over", line=4.5, price=-110, model_p=0.6, stake=5, result="W", final=6,
                       profit=0.9)]).to_csv(p, index=False)
    monkeypatch.setattr(tracker, "PATH", p)
    df = tracker.load()
    assert "placed" in df.columns and "logged_at" in df.columns
