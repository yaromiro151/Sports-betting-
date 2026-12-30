"""Part D on DK's lines: center each player's range on DK's own line and price, use the measured spread, and check where the
real results land. Also: is volatility a player trait, and is the study projection better than the live one?
PYTHONPATH=.:history/analysis/variability-2026-12-30 python study_ranges.py <dir>"""
import glob
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import nbinom

warnings.filterwarnings("ignore")
D = sys.argv[1]
from study_ab import load  # noqa: E402

from sportsedge.props import DISPERSION, _norm  # noqa: E402

A = pd.read_pickle(f"{D}/dk.pkl")
u = load()
nights = sorted(A.day.unique()); cut = nights[len(nights) // 2]
MU = np.concatenate([np.arange(.1, 12, .02), np.arange(12, 45, .05)])


def center(line, fair, k):
    """The mean whose chance of clearing DK's line equals DK's no-vig price."""
    r = 1 / k
    out = np.empty(len(line))
    for L in np.unique(line):
        m = line == L
        pr = nbinom.sf(np.floor(L), r, r / (r + MU))
        out[m] = np.interp(fair[m], pr, MU)
    return out


print("live DISPERSION:", DISPERSION)
grid = np.geomspace(.003, .5, 28)
KS = {}
for s in ("pts", "reb", "ast", "tpm"):
    m = A[A.S == s]; a, b = m[m.day < cut], m[m.day >= cut]
    ll = []
    for k in grid:
        mu = center(a.line.values, a.fair.values, k)
        ll.append(nbinom.logpmf(a.y, 1 / k, 1 / (1 + k * mu)).mean())
    k = KS[s] = float(grid[int(np.argmax(ll))])
    mu = center(b.line.values, b.fair.values, k); r = 1 / k; pp = r / (r + mu)
    rng = np.random.default_rng(0)
    pit = nbinom.cdf(b.y - 1, r, pp) + rng.random(len(b)) * nbinom.pmf(b.y, r, pp)
    print(f"{s}: k {k:.3f} | results under the 10/25/50/75/90% marks:", [round(100 * (pit < q).mean(), 1) for q in (.1, .25, .5, .75, .9)], "n", len(b))
    # alternate rungs: said against happened
    pr, hit = [], []
    for d in ({"pts": (-10, -8, -6, -4, 4, 6, 8, 10), "reb": (-4, -3, -2, 2, 3, 4), "ast": (-3, -2, 2, 3), "tpm": (-1, 1, 2)}[s]):
        need = np.floor(b.line) + 1 + d
        ok = need >= 1
        pr += list(nbinom.sf(need - 1, r, pp)[ok]); hit += list((b.y >= need)[ok])
    z = pd.DataFrame(dict(p=pr, h=hit)); z["bin"] = pd.cut(z.p, [0, .1, .2, .3, .5, .7, .8, .9, 1])
    print("   alternate lines, said -> happened:", " ".join(f"{100 * x.p.mean():.0f}->{100 * x.h.mean():.0f} ({len(x)})" for _, x in z.groupby("bin") if len(x) > 60))

# volatility: does his own past swing help place the marks? (test season, box scores)
print("\nown volatility, top and bottom third by swing so far: how big the next miss was (1.0 = everyone)")
for s in ("pts", "reb", "ast", "tpm"):
    x = u[(u.season == 2027) & (u.gn >= 15)].copy()
    base = np.maximum(x[f"base_{s}"], .2)
    # against what is normal at his average
    g = pd.qcut(base, 8, labels=False, duplicates="drop")
    e = (x[s] - base) ** 2 / base
    rel_past = x[f"vol_{s}"] / x.groupby(g)[f"vol_{s}"].transform("mean")
    rel_next = e / e.groupby(g).transform("mean")
    t = pd.qcut(rel_past, 3, labels=["steady", "middle", "swingy"])
    y = rel_next.groupby(t).mean()
    print("  ", s, y.round(2).to_dict())

# the live projection against the study projection and DK's line, on the same rows
fr = []
for f in sorted(glob.glob("data/priced_2026-1*.csv")):
    d = pd.read_csv(f)
    if {"player", "stat", "mu"} <= set(d.columns):
        fr.append(d[["player", "stat", "mu"]].assign(day=f.split("priced_")[1][:10]))
M = pd.concat(fr); M["n"] = M.player.map(_norm); M["S"] = M.stat.replace({"3pm": "tpm"})
M = M.drop_duplicates(["day", "n", "S"], keep="last")
J = A.merge(M[["day", "n", "S", "mu"]], on=["day", "n", "S"])
print("\naverage miss on the same rows (live projection, study projection, DK line):")
for s, x in J.groupby("S"):
    x = x.dropna(subset=["proj", "mu"])
    lv, st = (x.y - x.mu) ** 2, (x.y - x.proj) ** 2
    q = pd.DataFrame(dict(g=x.game_id, a=lv, b=st)).groupby("g").sum(); r = np.random.default_rng(1); i = r.integers(0, len(q), (3000, len(q)))
    c = 100 * (1 - q.b.values[i].sum(1) / q.a.values[i].sum(1))
    print(f"  {s}: {np.abs(x.y - x.mu).mean():.3f} {np.abs(x.y - x.proj).mean():.3f} {np.abs(x.y - x.line).mean():.3f} (n {len(x)}) | squared error {100 * (1 - st.sum() / lv.sum()):+.1f}% ({np.percentile(c, 2.5):+.1f} to {np.percentile(c, 97.5):+.1f})")

# when the signals like a player most, does DK's over still miss its price?
A["rel"] = (A.proj - A.p0) / np.sqrt(np.maximum(A.p0, .5))
A["d"] = A.groupby("S").rel.transform(lambda x: pd.qcut(x.rank(method="first"), 10, labels=False))
A["ratio"] = A.y / A.p0.clip(lower=.5)
g = A.groupby("d").agg(n=("won", "size"), over_hit=("won", "mean"), dk=("fair", "mean"), over_ret=("ret_o", "mean"), under_ret=("ret_u", "mean"))
A["line_v_avg"] = A.line / A.p0
g["actual_v_avg"] = A.groupby("d").apply(lambda x: x.y.sum() / x.p0.sum()); g["line_v_avg"] = A.groupby("d").apply(lambda x: x.line.sum() / x.p0.sum())
print("\nby how much the signals raise or cut him (0 = cut most, 9 = raise most):"); print(g.round(3).to_string())

# steadiest and swingiest scorers now: share of games within 20% of his own average so far, 20+ games
x = u[(u.season == 2027) & (u.base_pts >= 15)]
x = x.assign(r=x.pts / x.base_pts, m=x["min"] / x.min_avg)
t = x.groupby("player").agg(n=("r", "size"), avg=("pts", "mean"), close=("r", lambda r: ((r >= .75) & (r <= 1.25)).mean()), sd=("pts", "std"), p10=("pts", lambda v: v.quantile(.1)), p90=("pts", lambda v: v.quantile(.9)), msd=("min", "std"))
t = t[t.n >= 18]; t["cv"] = t.sd / t.avg
print("\n", len(t), "scorers"); print(t.sort_values("cv").head(8).round(2).to_string()); print(t.sort_values("cv").tail(8).round(2).to_string())
