"""Dec 26 review: the gap-overs shadow (history/shadow_gap_overs.csv), Dec 14-25: same code as the Dec 24 review's.
Run from the repo root: python history/analysis/review-2026-12-26/gap_overs.py"""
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
    return pd.Series({"n": n, "W": int(x.hit.sum()), "hit": round(h, 3), "ci95": f"{h - 1.96 * se:.2f}-{h + 1.96 * se:.2f}",
                      "break_even": round(x.be.mean(), 3), "roi": round(x.profit.mean(), 3), "units": round(x.profit.sum(), 2),
                      "model": round(x.model_over.mean(), 3), "books": round(x.cons_over.mean(), 3)})


print("rows by date:", s.groupby("date").size().to_dict(), "| ungraded:", int(s.result.isna().sum()),
      s[s.result.isna()].player.tolist())
print(g.groupby("date").apply(agg, include_groups=False).to_string())
print(g.groupby(["stat", "clean"]).apply(agg, include_groups=False).to_string())
print(g.groupby("stat").apply(agg, include_groups=False).to_string())
print("all", agg(g).to_dict())
print(g[g.date == "2026-12-25"][["game", "player", "stat", "line", "over", "mu", "model_over", "cons_over", "clean", "actual", "result", "profit"]].to_string(index=False))
# Dec 24 additions: nights lost, and the running total before Dec 25
by = g.groupby("date").profit.agg(["size", "sum", "mean"])
print("nights:", len(by), "lost:", int((by["sum"] < 0).sum()))
print("before Dec 25:", agg(g[g.date < "2026-12-25"]).to_dict()); print("Dec 25:", agg(g[g.date == "2026-12-25"]).to_dict())
