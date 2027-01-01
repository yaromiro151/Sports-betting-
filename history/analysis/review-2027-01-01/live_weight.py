"""Jan 1 review: pooled live-model weight against DK no-vig, Dec 16-31 halftime snapshots (no NBA Dec 24; the reviews'
halftime_graded.csv, not stale), on a 0.01 grid, by night, and a by-night bootstrap of the best weight.
Run from the repo root: python history/analysis/review-2027-01-01/live_weight.py"""
import numpy as np
import pandas as pd

P = pd.concat([pd.read_csv(f"history/analysis/review-2026-12-{d}/halftime_graded.csv").assign(night=f"Dec {d - 1}")
               for d in list(range(17, 25)) + [26, 27, 28, 29, 30, 31]]
              + [pd.read_csv("history/analysis/review-2027-01-01/halftime_graded.csv").assign(night="Dec 31")], ignore_index=True)
P = P[~P.stale.astype(bool)].copy()
ks = np.round(np.arange(0, 0.51, 0.01), 2)


def curve(x):
    return np.array([((k * x.model_over + (1 - k) * x.dk_over - x.over_won) ** 2).mean() for k in ks])


c = curve(P)
print(f"pooled Dec 16-31: {len(P)} lines, best {ks[c.argmin()]:.2f} ({c.min():.5f}); "
      + ", ".join(f"{k:.2f}: {c[list(ks).index(k)]:.5f}" for k in (0, .05, .1, .15, .2, .25, .3)))
for n, x in P.groupby("night", sort=False):
    cc = curve(x)
    print(f"  {n}: n {len(x)}, best {ks[cc.argmin()]:.2f}, model {((x.model_over - x.over_won) ** 2).mean():.4f} "
          f"DK {((x.dk_over - x.over_won) ** 2).mean():.4f}")
rng = np.random.default_rng(26)
nights = P.night.unique()
best = []
for _ in range(2000):
    s = pd.concat([P[P.night == n] for n in rng.choice(nights, len(nights))])
    best.append(ks[curve(s).argmin()])
print(f"by-night bootstrap of the best weight (2,000): median {np.median(best):.2f}, 80% {np.percentile(best, 10):.2f}-"
      f"{np.percentile(best, 90):.2f}, 95% {np.percentile(best, 2.5):.2f}-{np.percentile(best, 97.5):.2f}")
