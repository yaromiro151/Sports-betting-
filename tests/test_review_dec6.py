"""Learning review Dec 6: the market test follows the approved check, line vs season average, Jr names."""
import numpy as np
import pandas as pd

from sportsedge import review, tracker
from sportsedge.props import _norm


def _board(n_books, sharp_over=np.nan):
    # DK -103 on an under the market makes 47% (over 52.9%): 3.6 points worse than fair (Kyrie, Dec 4)
    return pd.DataFrame([dict(matchup="SA @ DAL", player="Kyrie", stat="pts", line=22.5, over=-124, under=-103,
                              model_over=0.35, edge_over=-0.2, edge_under=0.14, rule_ok=False, hit_l10=0.4,
                              cons_over=0.529, sharp_over=sharp_over, n_books=n_books)])


def _box():
    return pd.DataFrame([dict(game_date="2026-12-04", player="Kyrie", pts=16.0)])


def test_market_test_needs_a_solid_read_to_block(tmp_path):
    f = tmp_path / "priced_2026-12-04.csv"
    _board(n_books=1).to_csv(f, index=False)
    u = review.market_test([f], _box()).set_index("side").loc["under"]
    assert u.mkt < -0.03 and u.blocked_any            # the old check blocked it on one book
    assert not u.solid and not u.blocked              # the approved check does not
    _board(n_books=4).to_csv(f, index=False)
    u = review.market_test([f], _box()).set_index("side").loc["under"]
    assert u.solid and u.blocked


def test_market_test_board_without_n_books_relies_on_pinnacle(tmp_path):
    f = tmp_path / "priced_2026-12-04.csv"
    _board(n_books=1).drop(columns="n_books").to_csv(f, index=False)
    assert not review.market_test([f], _box()).set_index("side").loc["under", "solid"]
    _board(n_books=1, sharp_over=0.53).drop(columns="n_books").to_csv(f, index=False)
    u = review.market_test([f], _box()).set_index("side").loc["under"]
    assert u.solid and u.blocked


def _role_box():
    rows = []
    for g in range(6):
        d = f"2026-11-{g + 20:02d}"
        for team, names in (("MEM", ["Murray", "Mate"]), ("POR", ["Opp1", "Opp2"])):
            for name in names:
                pts = 4.0 if name == "Murray" else 12.0
                rows.append(dict(game_id=str(g), game_date=d, team=team, opp="POR" if team == "MEM" else "MEM",
                                 player=name, min=28.0, pts=pts, reb=5.0, ast=2.0, **{"3pm": 1.0}))
    return pd.DataFrame(rows)


def test_audit_records_line_vs_season_average():
    picks = pd.DataFrame([dict(date="2026-11-25", sport="nba", kind="under", game="MEM @ POR", player="Murray",
                               stat="pts", side="under", line=7.5, price=-126, model_p=0.82, stake=10,
                               result="L", final=9.0, profit=-1.0),
                          dict(date="2026-11-25", sport="nba", kind="under", game="MEM @ POR", player="Mate",
                               stat="pts", side="under", line=12.5, price=-110, model_p=0.6, stake=10,
                               result="W", final=11.0, profit=0.9)])
    a = review.audit(picks, _role_box()).set_index("player")
    assert a.loc["Murray", "line_vs_avg"] == round(7.5 / 4.0, 2)          # 1.88x his average
    assert a.loc["Mate", "line_vs_avg"] == round(12.5 / 12.0, 2)
    t = review.summary(a.reset_index())["high_line_unders"]
    assert t.loc[True, "n"] == 1 and t.loc[True, "hit"] == 0.0
    assert t.loc[False, "n"] == 1 and t.loc[False, "hit"] == 1.0


def test_jr_suffix_matches_the_espn_name(monkeypatch):
    # Dec 5: DraftKings logged "Paul Reed Jr"; ESPN's box score says "Paul Reed" (2 points)
    assert _norm("Paul Reed Jr") == _norm("Paul Reed") == "paul reed"
    box = pd.DataFrame([dict(game_date="2026-12-05", player="Paul Reed", pts=2.0, reb=1.0, ast=2.0,
                             **{"3pm": 0.0})])
    monkeypatch.setattr("sportsedge.props.load_boxscores", lambda season: box)
    finals = tracker._nba_finals("2026-12-05")
    assert finals[(_norm("Paul Reed Jr"), "pts")] == 2.0
