"""Dec 17 review: does a blowout give rotation bench players more minutes? The Dec 16 deep-dive sim multiplied bench
minutes by 1.20 (starters 0.86) when |margin| >= 15, on top of Rotowire / last-5 minutes. Season box scores (2026-27):
minutes / the player's average over his previous 10 games, by role and final margin.
Run from the repo root: python history/analysis/review-2026-12-17/blowout_minutes.py"""
import numpy as np
import pandas as pd
from sportsedge import props

b = props.load_boxscores(2027).sort_values("game_date")
b = b[b["min"] > 0].copy()
b["prev10"] = b.groupby("player")["min"].transform(lambda m: m.shift(1).rolling(10, min_periods=5).mean())
b["start_rate"] = b.groupby("player")["starter"].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
pts = b.groupby(["game_id", "team"]).pts.sum()
b["margin"] = [abs(pts[(g, t)] - pts[(g, o)]) if (g, o) in pts.index else np.nan
               for g, t, o in zip(b.game_id, b.team, b.opp)]
b = b[b.prev10.notna() & b.margin.notna()]
b["role"] = np.where(b.start_rate >= 0.5, "starter",
                     np.where(b.prev10 >= 18, "bench 18+", np.where(b.prev10 >= 10, "bench 10-18", "bench <10")))
b["ratio"] = b["min"] / b.prev10
b["mbin"] = pd.cut(b.margin, [-1, 5, 9, 14, 19, 99], labels=["0-5", "6-9", "10-14", "15-19", "20+"])
t = b.groupby(["role", "mbin"], observed=True).ratio.agg(["mean", "size"]).round(3).unstack("mbin")
print(t.to_string())
for r, x in b.groupby("role"):
    bl = x[x.margin >= 15]
    print(f"{r}: 15+ margin n {len(bl)}, mean ratio {bl.ratio.mean():.3f}; all games {x.ratio.mean():.3f}")
