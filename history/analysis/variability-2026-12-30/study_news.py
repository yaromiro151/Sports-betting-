"""After the fact (not in PLAN.md): is the study projection's return against DK real, or news DK's saved price didn't have yet?
Same bet rule as study_c.py, with and without the two things only known near the tip (who sits, who starts), and by how old
DK's saved price was. PYTHONPATH=.:history/analysis/variability-2026-12-30 python study_news.py <dir>"""
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, RidgeCV

warnings.filterwarnings("ignore")
D = sys.argv[1]
from study_ab import groups, load  # noqa: E402

from sportsedge.pricing import implied_prob  # noqa: E402

A = pd.read_pickle(f"{D}/dk.pkl")
A["age"] = (A.start - A.ts).dt.total_seconds() / 3600
u = load()
NEWS = ("teammates out", "starting or not")
P = []
for s in ("pts", "reb", "ast", "tpm"):
    y, base = u[s], u[f"base_{s}"]
    q = np.sqrt(np.maximum(base, .2))
    tr = (u.season < 2027).values
    B1 = np.column_stack([base, u.min_avg, base * 0 + 1])
    co = np.linalg.lstsq(B1[tr] / q[tr].values[:, None], (y / q)[tr], rcond=None)[0]
    p0 = B1 @ co
    G = groups(s)
    d = u.loc[~tr, ["game_id", "pid"]].assign(S=s, only_avg=p0[~tr])
    for lab, drop in (("full", ()), ("no_news", NEWS)):
        X = u[[c for k, v in G.items() if k not in drop for c in v]].astype(float)
        X = ((X - X[tr].mean()) / X[tr].std().replace(0, 1)).clip(-5, 5).fillna(0)
        m = RidgeCV(alphas=[10, 100, 1000, 5000]).fit(X[tr], ((y - p0) / q)[tr])
        d[lab] = (p0 + m.predict(X) * q)[~tr]
    P.append(d)
A = A.merge(pd.concat(P), on=["game_id", "pid", "S"], how="left")
nights = sorted(A.day.unique())


def bets(A, col, folds):
    out = []
    for a_end, b_end in folds:
        for s in ("pts", "reb", "ast", "tpm"):
            m = A[A.S == s]
            a, b = m[m.day < a_end], m[(m.day >= a_end) & (m.day <= b_end)]
            if not len(b):
                continue
            X = lambda d: np.column_stack([d.lo, (d[col] - d.line) / np.sqrt(np.maximum(d.line, .5))])
            p = LogisticRegression(C=.02, max_iter=500).fit(X(a), a.won).predict_proba(X(b))[:, 1]
            eo, eu = p - b.over.map(implied_prob), 1 - p - b.under.map(implied_prob)
            out.append(b.assign(e=np.maximum(eo, eu), side=np.where(eo >= eu, "over", "under"), ret=np.where(eo >= eu, b.ret_o, b.ret_u)))
    return pd.concat(out)


def line(x):
    if len(x) < 5:
        return f"{len(x)} bets"
    g = x.groupby("game_id").ret.agg(["sum", "size"])
    r = np.random.default_rng(3); i = r.integers(0, len(g), (4000, len(g)))
    lo, hi = np.percentile(100 * g["sum"].values[i].sum(1) / g["size"].values[i].sum(1), [2.5, 97.5])
    return f"{len(x)} bets, {(x.ret > 0).sum()}-{(x.ret < 0).sum()}, {100 * x.ret.mean():+.1f}% ({lo:+.1f} to {hi:+.1f})"


half = [(nights[len(nights) // 2], nights[-1])]
c = [nights[i] for i in (8, 14, 20, 26)]
walk = [(c[i], nights[nights.index(c[i + 1]) - 1] if i < 3 else nights[-1]) for i in range(4)]
print("hours before tip of DK's saved price: median %.1f, under 2h %.0f%%" % (A.age.median(), 100 * (A.age < 2).mean()))
for nm, f in (("second half of the nights (the planned split)", half), ("walk-forward, 4 blocks", walk)):
    print("\n" + nm)
    for col in ("full", "no_news", "only_avg"):
        B = bets(A, col, f)
        x = B[B.e >= .03]
        print(f"  {col:9s} 3%+: {line(x)} | 6%+: {line(B[B.e >= .06])}")
        if col != "only_avg":
            for lab, m in (("price saved under 2h before", x.age < 2), ("2-8h", (x.age >= 2) & (x.age < 8)), ("8h+", x.age >= 8)):
                print(f"      {lab}: {line(x[m])}")
            for s in ("pts", "reb", "ast", "tpm"):
                print(f"      {s}: over {line(x[(x.S == s) & (x.side == 'over')])} | under {line(x[(x.S == s) & (x.side == 'under')])}")
