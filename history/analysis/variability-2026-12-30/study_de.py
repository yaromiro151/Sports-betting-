"""Part D of PLAN.md (floors and ceilings) and the big-game test. Usage: python -I study_de.py <dir>. Fit on 2024-26, judged on 2026-27."""
import sys

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

D = sys.argv[1]
b = pd.read_pickle(f"{D}/feat.pkl")
S = ["pts", "reb", "ast", "tpm", "stl", "blk", "tov", "pra"]
Q = [.10, .25, .50, .75, .90]


def cdf_tools(mu, k):
    mu = np.maximum(mu, 0.05)
    if k < 1e-3:
        return (lambda x: poisson.cdf(x, mu)), (lambda q: poisson.ppf(q, mu))
    r = 1 / k
    return (lambda x: nbinom.cdf(x, r, r / (r + mu))), (lambda q: nbinom.ppf(q, r, r / (r + mu)))


rows, big, ks = [], [], {}
for s in S:
    p = pd.read_pickle(f"{D}/pred_{s}.pkl")
    p["pf"] = p.pf.clip(lower=0.05)
    tr, te = p[p.season < 2027], p[p.season == 2027].copy()
    # dispersion: Var = mu + k mu^2, best log-likelihood on the first two seasons
    grid = np.concatenate([[0.0], np.geomspace(0.005, 0.6, 40)])
    ll = [(poisson.logpmf(tr.y, tr.pf) if k == 0 else nbinom.logpmf(tr.y, 1 / k, 1 / (1 + k * tr.pf))).mean() for k in grid]
    k = float(grid[int(np.argmax(ll))]); ks[s] = k
    cdf, ppf = cdf_tools(te.pf.values, k)
    r = dict(stat=s, k=round(k, 3))
    rng = np.random.default_rng(0)
    pit = cdf(te.y.values - 1) + rng.random(len(te)) * (cdf(te.y.values) - cdf(te.y.values - 1))
    for q in Q:
        r[f"below{int(q * 100)}"] = round(100 * (pit < q).mean(), 1)
    lo, hi = ppf(.10), ppf(.90)
    r["in 80% range"] = round(100 * ((te.y >= lo) & (te.y <= hi)).mean(), 1)
    r["typical range"] = f"{np.median(lo):.0f}-{np.median(hi):.0f} at avg {te.base.median():.1f}"
    rows.append(r)
    # a big game: 1.4x his own average or better (points, rebounds, assists, PRA)
    if s in ("pts", "reb", "ast", "pra", "tpm"):
        need = np.ceil(1.4 * te.base.values)
        te["p"] = 1 - cdf(need - 1); te["hit"] = te.y.values >= need
        c0, _ = cdf_tools(te.p0.values, k); te["pb"] = 1 - c0(need - 1)
        te["rel"] = te.p - te.pb                              # what the pregame signals add to his plain chance
        te["d"] = pd.qcut(te.rel.rank(method="first"), 10, labels=False)
        g = te.groupby("d").agg(said=("p", "mean"), hit=("hit", "mean"), n=("hit", "size"))
        big.append(dict(stat=s, base_rate=te.hit.mean(), bottom_said=g.said[0], bottom_hit=g.hit[0], top_said=g.said[9], top_hit=g.hit[9], n=int(g.n[9]),
                        corr=np.corrcoef(te.rel, te.hit)[0, 1]))
        lowneed = np.floor(0.6 * te.base.values)
        te["lo"] = te.y.values <= lowneed
        big[-1].update(dud_rate=te.lo.mean(), dud_top=te[te.d == 9].lo.mean(), dud_bottom=te[te.d == 0].lo.mean())
print(pd.DataFrame(rows).to_string(index=False))
print(pd.DataFrame(big).round(3).to_string(index=False))
pd.Series(ks).to_json(f"{D}/k.json")
# after a hot game / a cold game / three straight, what came next (test season and all seasons)
u = b[(b.gn >= 8) & (b.min_avg >= 18)]
for s in ("pts", "reb", "ast", "tpm"):
    base = u[f"base_{s}"]; r = {}
    for lab, m in (("last 3 at 1.3x+", u[f"l3_{s}"] >= 1.3 * base), ("last 3 at 0.7x-", u[f"l3_{s}"] <= 0.7 * base), ("4+ straight above", u[f"streak_{s}"] >= 4), ("4+ straight below", u[f"streak_{s}"] <= -4)):
        x = u[m]
        r[lab] = f"was {x[f'l3_{s}'].sum() / x[f'base_{s}'].sum():.2f}x, next {x[s].sum() / x[f'base_{s}'].sum():.2f}x (n {len(x)}), minutes {x['min'].sum() / x.min_avg.sum():.2f}x"
    print(s, "everyone %.2fx" % (u[s].sum() / base.sum()), r)
# how often does he land within a couple of his average
for s, w in (("pts", 3), ("reb", 1.5), ("ast", 1.5)):
    x = u[u.season == 2027]; print(s, "within", w, "of his average:", round((abs(x[s] - x[f"base_{s}"]) <= w).mean(), 3), "| 20+ scorers" if s == "pts" else "", round((abs(x[s] - x[f"base_{s}"]) <= 3)[x.base_pts >= 20].mean(), 3) if s == "pts" else "")
x = u[(u.season == 2027)]
for lab, m in (("starter out v usual, dvac_pts>15", x.dvac_pts > 15), ("dvac_pts<-5", x.dvac_pts < -5), ("moved into lineup", (x.starter == 1) & (x.start_l10 <= .3)), ("moved to bench", (x.starter == 0) & (x.start_l10 >= .7))):
    y = x[m]; print(lab, len(y), {s: round(y[s].sum() / y[f"base_{s}"].sum(), 3) for s in ("pts", "reb", "ast", "tpm", "min") if s != "min"}, "min", round(y["min"].sum() / y.min_avg.sum(), 3))
