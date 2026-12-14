"""NFL live yardage overs that need only a few more yards: the live model (a normal curve with a 3-yard SD floor)
has no "no more touches" outcome, so it reads 1-5 yards as near-certain. Halftime and late-2nd snapshots, one per
window, both DK prices, not stale. Run after nfl_live_grade.py."""
import numpy as np, pandas as pd

G = pd.read_csv("history/analysis/review-2026-12-14/nfl_live_graded.csv")
SUP = {"half4", "halfsnf", "halfsnf2"}
H = G[(G.phase == "half") & ~G.tag.isin(SUP) & G.stat.isin(["rush_yds", "rec_yds"]) & G.dk_over.notna() & ~G.stale
      & (G.need > 0)].copy()
H["b"] = pd.cut(H.need, [0, 5, 10, 20, 500], labels=["1-5", "6-10", "11-20", "21+"])
f = lambda g: pd.Series({"n": len(g), "W": int(g.y.sum()), "model": g.model_over.mean(), "dk_novig": g.dk_over.mean(),
                         "hit": g.y.mean(), "brier_model": ((g.model_over - g.y) ** 2).mean(),
                         "brier_dk": ((g.dk_over - g.y) ** 2).mean()})
print(H.groupby("b", observed=True).apply(f, include_groups=False).round(3).to_string())
print("\nneed 1-5 by stat"); print(H[H.need <= 5].groupby("stat").apply(f, include_groups=False).round(3).to_string())
print("\nneed 1-5 by date"); print(H[H.need <= 5].groupby("date").apply(f, include_groups=False).round(3).to_string())
t = H[H.need <= 5]
print("\nneed 1-5 with the final unchanged from the snapshot (no gain after it):", int((t.final <= t.now).sum()), "of", len(t))
