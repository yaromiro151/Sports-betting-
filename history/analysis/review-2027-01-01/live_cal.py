"""Jan 1 review: are the live projection's per-stat cuts (live.LIVE_CAL: rebounds 0.95, assists 0.90, threes 0.93; set
Dec 3 on three nights) still right? Halftime lines Dec 16-31, not stale. Each line's rest-of-game projection is scaled by a
factor, the over is re-priced the way live.price_live does (negative binomial), and the misses (Brier) are compared: on all
nights, and with the factor fitted on the other nights only (leave one night out).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/live_cal.py"""
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from sportsedge import live

R = []
for d in (17, 18, 19, 20, 21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32):
    r_ = f"2026-12-{d}" if d < 32 else "2027-01-01"
    x = pd.read_csv(f"history/analysis/review-{r_}/halftime_graded.csv")
    R.append(x[~x.stale.astype(bool)].assign(night=f"2026-12-{d - 1:02d}"))
P = pd.concat(R, ignore_index=True)
P = P[(P.need > 0) & (P.exp_left > 0)]
y = P.over_won.astype(float).to_numpy()


def price(x, c):
    k = np.array([live.DISP[s] * 2 for s in x.stat])
    r = 1 / k
    return nbinom.sf(x.need - 1, r, r / (r + c * x.exp_left))


print("re-pricing check at 1.00: mean |difference| from the saved number", round(np.abs(price(P, 1) - P.model_over).mean(), 4))
grid = np.round(np.arange(0.80, 1.41, 0.05), 2)
rng = np.random.default_rng(30)
for st, x in P.groupby("stat"):
    won = x.over_won.astype(float).to_numpy()
    E = {c: (price(x, c) - won) ** 2 for c in grid}
    best = min(grid, key=lambda c: E[c].mean())
    loo = np.zeros(len(x))
    for n in x.night.unique():
        i = (x.night == n).to_numpy()
        c = min(grid, key=lambda c: E[c][~i].mean())
        loo[i] = E[c][i]
    diff = pd.Series(loo - E[1.0], index=x.night.values)
    g = diff.groupby(level=0).agg(["sum", "size"]).to_numpy()
    j = rng.integers(0, len(g), (4000, len(g)))
    a, b = np.percentile(g[j, 0].sum(1) / g[j, 1].sum(1), [2.5, 97.5])
    dk = ((x.dk_over - won) ** 2).mean()
    print(f"{st}: n {len(x)}, now {E[1.0].mean():.4f}, best factor {best:.2f} ({E[best].mean():.4f}), leave-one-night-out {loo.mean():.4f} "
          f"(change {diff.mean():+.4f}, 95% by night {a:+.4f} to {b:+.4f}), DK {dk:.4f} | said {x.model_over.mean():.3f}, hit {won.mean():.3f}, DK {x.dk_over.mean():.3f}")
