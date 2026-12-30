"""After the fact: how the live pregame model does on the same DK lines, with its own spread and with the measured one, and
against a study projection that leaves out who sat and who started.
PYTHONPATH=.:history/analysis/variability-2026-12-30 python study_live_model.py <dir>"""
import glob
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV

warnings.filterwarnings("ignore")
D = sys.argv[1]
from study_ab import groups, load  # noqa: E402

from sportsedge.props import DISPERSION, _norm, prob_at_least  # noqa: E402

A = pd.read_pickle(f"{D}/dk.pkl")
u = load()
P = []
for s in ("pts", "reb", "ast", "tpm"):
    y, base = u[s], u[f"base_{s}"]; q = np.sqrt(np.maximum(base, .2)); tr = (u.season < 2027).values
    B1 = np.column_stack([base, u.min_avg, base * 0 + 1])
    co = np.linalg.lstsq(B1[tr] / q[tr].values[:, None], (y / q)[tr], rcond=None)[0]; p0 = B1 @ co
    X = u[[c for k, v in groups(s).items() if k not in ("teammates out", "starting or not") for c in v]].astype(float)
    X = ((X - X[tr].mean()) / X[tr].std().replace(0, 1)).clip(-5, 5).fillna(0)
    m = RidgeCV(alphas=[10, 100, 1000, 5000]).fit(X[tr], ((y - p0) / q)[tr])
    P.append(u.loc[~tr, ["game_id", "pid"]].assign(S=s, nn=(p0 + m.predict(X) * q)[~tr]))
fr = [pd.read_csv(f).assign(day=f.split("priced_")[1][:10]) for f in sorted(glob.glob("data/priced_2026-1*.csv"))]
M = pd.concat([d[["day", "player", "stat", "mu", "model_over", "line"]].rename(columns={"line": "pl"}) for d in fr if "mu" in d])
M["n"], M["S"] = M.player.map(_norm), M.stat.replace({"3pm": "tpm"})
M = M.drop_duplicates(["day", "n", "S"], keep="last")
J = A.merge(M[["day", "n", "S", "mu", "model_over", "pl"]], on=["day", "n", "S"]).merge(pd.concat(P), on=["game_id", "pid", "S"])
NEWK = {"pts": .133, "reb": .051, "ast": .043, "tpm": .062}
ll = lambda p, w: -(w * np.log(np.clip(p, .01, .99)) + (1 - w) * np.log(np.clip(1 - p, .01, .99)))
for since in ("2026-11-25", "2026-12-15"):
    print("since", since)
    for s, x in J[J.day >= since].groupby("S"):
        k0 = DISPERSION["3pm" if s == "tpm" else s]
        rung = np.floor(x.line).astype(int) + 1
        p_old = np.array([prob_at_least(m, k0, r) for m, r in zip(x.mu, rung)])
        p_new = np.array([prob_at_least(m, NEWK[s], r) for m, r in zip(x.mu, rung)])
        p_st = np.array([prob_at_least(m, NEWK[s], r) for m, r in zip(x.nn, rung)])
        hi = np.maximum(p_old, 1 - p_old) >= .65
        side = p_old >= .5
        said = np.where(side, p_old, 1 - p_old)[hi].mean(); saidn = np.where(side, p_new, 1 - p_new)[hi].mean()
        hit = np.where(side, x.won, 1 - x.won)[hi].mean()
        e0, e1 = ((x.y - x.mu) ** 2).mean(), ((x.y - x.nn) ** 2).mean()
        print(f"  {s} n {len(x)} | log loss live {ll(p_old, x.won).mean():.4f}, live with measured spread {ll(p_new, x.won).mean():.4f}, study no-news {ll(p_st, x.won).mean():.4f}, DK {ll(x.fair, x.won).mean():.4f}"
              f" | live 65%+ sure: said {100 * said:.0f}%, measured spread says {100 * saidn:.0f}%, hit {100 * hit:.0f}% (n {hi.sum()}) | squared error {100 * (1 - e1 / e0):+.1f}%")
