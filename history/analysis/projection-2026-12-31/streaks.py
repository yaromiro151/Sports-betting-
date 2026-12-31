"""Do the cold-run and hot-run warnings (MISTAKES #17, #32, #34, #36) still apply? Next game over the projection after a cold or hot last 5.
PYTHONPATH=. python history/analysis/projection-2026-12-31/streaks.py <dir with feat_new.pkl, replay.pkl>"""
import sys

import numpy as np
import pandas as pd

from sportsedge import projection as J

D = sys.argv[1]
F = pd.read_pickle(f"{D}/feat_new.pkl")
gp = F.groupby(["season", "pid"], sort=False)
FLOOR = {"pts": 5, "reb": 2, "ast": 2, "3pm": 1}
BANDS = [(0, .6), (.6, .7), (.7, .8), (.8, 1.2), (1.2, 1.35), (1.35, 9)]
for lab, m in (("2026-27 (not used in the fit)", F.season == 2027), ("2024-26 (fit)", F.season < 2027)):
    print(lab, "actual / projection, by last 5 over season: old formula -> new (player-games)")
    for s in J.STATS:
        sea = (gp[s].cumsum() - F[s]) / F.gn.replace(0, np.nan)
        l5 = gp[s].transform(lambda x: x.shift().rolling(5).mean())
        ok = m & (F.gn >= 10) & (sea >= FLOOR[s]) & (F.min_avg >= 18)
        mu, _ = J.predict(F[ok], s)
        old = 0.6 * sea[ok] + 0.4 * l5[ok]
        r, y = (l5 / sea)[ok], F.loc[ok, s]
        print(f"  {s:3s}", " | ".join(f"{a}-{z if z < 9 else ''}: {y[k].sum() / old[k].sum():.2f} -> {y[k].sum() / mu[k].sum():.2f} ({k.sum()})"
                                     for a, z in BANDS for k in [(r > a) & (r <= z)]))
T = pd.read_pickle(f"{D}/replay.pkl")
import glob
fr = [pd.read_csv(f).assign(day=f.split("priced_")[1][:10]) for f in sorted(glob.glob("data/priced_2026-1*.csv"))]
from sportsedge.props import _norm
M = pd.concat([d[["day", "player", "stat", "season", "l5", "usage_raw"]] for d in fr if "usage_raw" in d])
M["n"] = M.player.map(_norm)
x = T.merge(M.drop_duplicates(["day", "n", "stat"], keep="last").drop(columns="player"), on=["day", "n", "stat"])
h = x[(x.usage_raw >= 1.05) & (x.l5 >= 1.25 * x.season)]
print(f"\nhot run plus injury boost (the Dec 14 BLOCK), {len(h)} lines: actual/projection old {h.y.sum() / h.mu.sum():.2f} new {h.y.sum() / h.new.sum():.2f}; over hit {h.won.mean():.1%}, DK {h.fair.mean():.1%}, new says {h.p_new.mean():.1%}")
big = np.abs(T.mu / T.line - 1) > .35; bign = np.abs(T.new / T.line - 1) > .35
c = T.stat.isin(["pts", "reb", "ast"]) & (T.line >= 3)
print("more than 35% from DK's line (preflight BLOCK), lines of 3+:", f"old {big[c].mean():.1%} new {bign[c].mean():.1%}")
