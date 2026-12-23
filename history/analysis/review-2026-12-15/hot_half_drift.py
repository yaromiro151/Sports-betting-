"""Is a hot first half real? All non-stale halftime lines Nov 25 - Dec 14, one row per player-stat-night: the rest of
the game against the live projection (exp_left, tonight's rate at weight mins/(mins+60|40)) and against the same
projection at his season rate (weight 0), by how hot his first half was (tonight's rate / season rate).
Run from the repo root: python history/analysis/review-2026-12-15/hot_half_drift.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from grade_dec14 import reprice  # noqa: E402
exec(open(Path(__file__).resolve().parent / "anyway_reprice.py").read().split("L = pd.concat")[0].split("from grade_dec14")[1].split("\n", 1)[1])
cols = ["night", "player", "stat", "line", "over", "now", "mins", "mins_left", "need", "exp_left", "stale", "final"]
for X in (A, B, C, D, E):
    if "final" not in X:
        X["final"] = np.nan
L = pd.concat([X[cols] for X in (A, B, C, D, E)], ignore_index=True)
L = L[(L.stale != True) & L.final.notna()].drop_duplicates(["night", "player", "stat"], keep="last")
L = reprice(L)
L["actual_left"] = L.final - L.now
L["heat"] = (L.now / L.mins) / L.season_rate
L["hb"] = pd.cut(L.heat, [-0.01, 0.5, 0.8, 1.2, 1.5, 2.0, 99], labels=["<0.5", "0.5-0.8", "0.8-1.2", "1.2-1.5",
                                                                        "1.5-2.0", "2.0+"])
t = L.groupby(["stat", "hb"], observed=True).apply(lambda g: pd.Series({
    "n": len(g), "actual/exp_live": g.actual_left.sum() / g.exp_left.sum(),
    "actual/exp_season": g.actual_left.sum() / g.exp_season.sum(),
    "actual/exp_l10": g.actual_left.sum() / g.exp_l10.sum()}), include_groups=False)
print(t.round(3).to_string())
print("\nall stats by heat:")
print(L.groupby("hb", observed=True).apply(lambda g: pd.Series({"n": len(g), "live": g.actual_left.sum() / g.exp_left.sum(),
      "season": g.actual_left.sum() / g.exp_season.sum()}), include_groups=False).round(3).to_string())
