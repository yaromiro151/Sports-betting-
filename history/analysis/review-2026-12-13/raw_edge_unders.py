"""All graded NBA pregame unders (every kind but live; one row per pick), by the model's raw edge over DK's
implied price at the logged price. Does a bigger raw edge win more, or is a huge under edge a warning?
Run from the repo root: python history/analysis/review-2026-12-13/raw_edge_unders.py"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from sportsedge.pricing import implied_prob

P = pd.read_csv("history/prop_picks.csv")
u = P[(P.sport == "nba") & (P.kind != "live") & (P.side == "under") & P.result.isin(["W", "L"]) & P.price.notna()
      & P.model_p.notna()].drop_duplicates(["date", "player", "stat", "line"]).copy()
u["imp"] = [implied_prob(p) for p in u.price]
u["raw"] = u.model_p - u.imp
u["b"] = pd.cut(u.raw, [-1, 0.05, 0.10, 0.15, 0.20, 1], labels=["<5%", "5-10%", "10-15%", "15-20%", "20%+"])
u["placed"] = u.placed.astype(str) != "False"
f = lambda g: pd.Series({"n": len(g), "W": int((g.result == "W").sum()), "hit": (g.result == "W").mean(),
                         "model": g.model_p.mean(), "implied": g.imp.mean(), "units": g.profit.sum()})
print("n =", len(u), u.date.min(), "-", u.date.max())
print(u.groupby("b", observed=True).apply(f, include_groups=False).round(3).to_string())
print("\nsince Dec 6 (preflight era)")
print(u[u.date >= "2026-12-06"].groupby("b", observed=True).apply(f, include_groups=False).round(3).to_string())
print("\n15%+ by placed")
print(u[u.raw >= 0.15].groupby("placed").apply(f, include_groups=False).round(3).to_string())
