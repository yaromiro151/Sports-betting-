"""Learning review Dec 5: CLV ignores live prices, a running CLV log, and teammates who left early."""
import numpy as np
import pandas as pd

from sportsedge import review


def _picks():
    return pd.DataFrame([
        dict(date="2026-12-04", player="Early", stat="ast", side="under", line=6.5, price=104, result="W"),
        dict(date="2026-12-04", player="Late", stat="reb", side="under", line=6.5, price=-122, result="L"),
    ])


def _snap():
    # taken 02:41 UTC: the 00:10 game was live (a -540 price is not a closing line), the 02:45 game was not
    return pd.DataFrame([
        dict(player="Early", stat="ast", line=6.5, over=360, under=-540, commence="2026-12-05T00:10:00Z",
             snapshot="2026-12-05T0241"),
        dict(player="Late", stat="reb", line=6.5, over=111, under=-147, commence="2026-12-05T02:45:00Z",
             snapshot="2026-12-05T0241"),
    ])


def test_clv_skips_games_that_had_started():
    out = review.clv(_picks(), _snap()).set_index("player")
    assert "Early" not in out.index                     # live price, not CLV
    assert out.loc["Late", "move"] > 4                  # -122 -> -147 on our under: toward us


def test_clv_uses_taken_at_when_the_file_has_no_snapshot_column():
    snap = _snap().drop(columns="snapshot")
    assert set(review.clv(_picks(), snap).player) == {"Early", "Late"}          # no time: keep everything
    out = review.clv(_picks(), snap, taken_at="2026-12-05 02:41")
    assert set(out.player) == {"Late"}
    out = review.clv(_picks(), snap, taken_at="2026-12-04 23:43")               # pre-tip for both games
    assert set(out.player) == {"Early", "Late"}


def test_log_clv_appends_and_replaces_reruns(tmp_path):
    path = tmp_path / "clv_log.csv"
    out = review.clv(_picks(), _snap())
    review.log_clv(out, "nba_2026-12-05T0241", path)
    review.log_clv(out, "nba_2026-12-05T0241", path)                            # re-run: no duplicates
    review.log_clv(out.assign(move=1.0), "nba_2026-12-04T2343", path)           # another snapshot: kept
    log = pd.read_csv(path)
    assert len(log) == 2 and set(log.snapshot) == {"nba_2026-12-05T0241", "nba_2026-12-04T2343"}


def _box():
    rows = []
    for g in range(6):
        d = f"2026-11-{g + 20:02d}"
        for team, names in (("AAA", ["Guard", "Wing", "Big", "Sixth"]), ("BBB", ["Opp1", "Opp2"])):
            for name in names:
                mins = 30
                if g == 5 and name == "Wing":
                    mins = 4                                # tonight: left in the first quarter
                rows.append(dict(game_id=str(g), game_date=d, team=team, opp="BBB" if team == "AAA" else "AAA",
                                 player=name, min=mins, pts=10, reb=5, ast=3, **{"3pm": 1}))
    return pd.DataFrame(rows)


def test_audit_flags_a_regular_teammate_who_left_early():
    picks = pd.DataFrame([dict(date="2026-11-25", sport="nba", kind="under", game="BBB @ AAA", player="Guard",
                               stat="pts", side="under", line=9.5, price=-110, model_p=0.6, stake=10,
                               result="L", final=10.0, profit=-1.0)])
    a = review.audit(picks, _box())
    assert a.loc[0, "exit_team"] == "Wing"
    assert a.loc[0, "new_absence_team"] == ""           # he played, so the late-scratch check can't see it
    assert a.loc[0, "exit_opp"] == "" and not a.loc[0, "exit"]
    why = review.summary(a)["why"]
    assert why["a regular teammate left early (under half his minutes)"] == 1
    assert why["none of these (model or role error)"] == 0


def test_market_test_grades_sides_and_flags_the_check(tmp_path, monkeypatch):
    # pin the model weight: the Challenge flag depends on it, and the weekly learn run moves it (0.40 -> 0.30 on
    # Dec 7 turned Castle's shrunk edge from 1.9% into 1.45% and broke this test). The test is about the market check.
    from sportsedge import learn
    monkeypatch.setattr(learn, "load", lambda: {"model_weight": 0.4, "disabled": [], "stake_mult": 1.0})
    board = pd.DataFrame([
        # DK -146 on an over the market makes 55%: 4 points worse than fair -> blocked (Castle, Dec 4)
        dict(matchup="SA @ DAL", player="Castle", stat="ast", line=5.5, over=-146, under=111, model_over=0.73,
             edge_over=0.137, edge_under=-0.2, rule_ok=True, hit_l10=1.0, cons_over=0.555, sharp_over=0.552),
        # DK +104 on an under the market makes 46%: 2.7 points worse than fair -> passes (JJ, Dec 4)
        dict(matchup="PHI @ ATL", player="JJ", stat="ast", line=6.5, over=-137, under=104, model_over=0.33,
             edge_over=-0.24, edge_under=0.176, rule_ok=True, hit_l10=0.4, cons_over=0.551, sharp_over=0.537),
    ])
    f = tmp_path / "priced_2026-12-04.csv"
    board.to_csv(f, index=False)
    box = pd.DataFrame([dict(game_date="2026-12-04", player="Castle", ast=4.0),
                        dict(game_date="2026-12-04", player="JJ", ast=6.0)])
    t = review.market_test([f], box).set_index(["player", "side"])
    assert len(t) == 4 and set(t.date) == {"2026-12-04"}
    assert t.loc[("Castle", "over"), "blocked"] and t.loc[("Castle", "over"), "challenge"]
    assert not t.loc[("Castle", "over"), "won"] and t.loc[("Castle", "over"), "units"] == -1.0
    assert abs(t.loc[("Castle", "over"), "nv_gap"]) < 0.01          # DK agrees with the market: it's margin
    assert not t.loc[("JJ", "under"), "blocked"] and t.loc[("JJ", "under"), "won"]
    assert not t.loc[("JJ", "under"), "challenge"]                  # unders are never Challenge NBA bets
