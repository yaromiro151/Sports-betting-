"""Dec 17 review: the gap-overs shadow (history/shadow_gap_overs.csv) at 99 graded of 100. Why the return swung from
-11.7% (36 rows, Dec 14-15) to -21.6%: by night, stat and clean, with the break-even and a 95% interval on the hit rate.
Run from the repo root: python history/analysis/review-2026-12-17/gap_overs.py"""
import numpy as np
import pandas as pd
from sportsedge.pricing import implied_prob

s = pd.read_csv("history/shadow_gap_overs.csv")
g = s[s.result.isin(["W", "L"])].copy()
g["hit"] = (g.result == "W").astype(int)
g["be"] = g.over.map(implied_prob)


def agg(x):
    n, h = len(x), x.hit.mean()
    se = np.sqrt(h * (1 - h) / n) if n else np.nan
    return pd.Series({"n": n, "hit": round(h, 3), "ci95": f"{h - 1.96 * se:.2f}-{h + 1.96 * se:.2f}",
                      "break_even": round(x.be.mean(), 3), "roi": round(x.profit.mean(), 3),
                      "model": round(x.model_over.mean(), 3), "books": round(x.cons_over.mean(), 3)})


print("rows by date:", s.groupby("date").size().to_dict(), "| ungraded:", s.result.isna().sum(),
      s[s.result.isna()].player.tolist())
print(g.groupby(g.date == "2026-12-16").apply(agg, include_groups=False).rename(index={False: "Dec 14-15", True: "Dec 16"}))
print(g.groupby(["stat", "clean"]).apply(agg, include_groups=False))
print(g.groupby(["date", "stat", "clean"]).apply(agg, include_groups=False))
print("all", agg(g).to_dict())
print("Dec 16 by game:", g[g.date == "2026-12-16"].groupby("game").hit.agg(["sum", "size"]).to_dict("index"))
