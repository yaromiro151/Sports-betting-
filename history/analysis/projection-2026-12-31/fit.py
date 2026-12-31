"""Fit the projection's weights on 2024-25 and 2025-26 and write history/projection/. See PLAN.md.
PYTHONPATH=. python history/analysis/projection-2026-12-31/fit.py <dir with box3.csv.gz, games3.csv.gz>  (from pull_box.py, Dec 30 study)"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom
from sklearn.linear_model import RidgeCV

from sportsedge import projection as J

D = sys.argv[1]
b = pd.read_csv(f"{D}/box3.csv.gz", dtype={"pid": str, "game_id": str}).rename(columns={"tpm": "3pm"})
g = pd.read_csv(f"{D}/games3.csv.gz", dtype={"game_id": str})
b = b[b.game_id.isin(g[g.stype.isin([2, 5])].game_id) & (b["min"] > 0)]
ly = b.groupby(["season", "pid"]).agg(player=("player", "last"), n=("min", "size"), min=("min", "mean"),
                                      **{s: (s, "mean") for s in J.STATS}).reset_index()


def one(sea):
    return J.features(b[b.season == sea], ly[ly.season == sea - 1])


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        F = pd.concat(ex.map(one, (2025, 2026, 2027)), ignore_index=True)
    F.to_pickle(f"{D}/feat_new.pkl")
    u = F[(F.gn >= 8) & (F.min_avg >= 18)].reset_index(drop=True)
    tr = (u.season < 2027).to_numpy()
    W = {}
    for s in J.STATS:
        y, base = u[s].to_numpy(float), u[f"base_{s}"].to_numpy(float)
        q = np.sqrt(np.maximum(base, .2))
        B = np.column_stack([base, u.min_avg, np.ones(len(u))])
        co = np.linalg.lstsq(B[tr] / q[tr, None], (y / q)[tr], rcond=None)[0]
        p0 = B @ co
        X = J.matrix(u, s)
        mean, sd = X[tr].mean(), X[tr].std().replace(0, 1)
        Z = ((X - mean) / sd).clip(-5, 5).fillna(0)
        m = RidgeCV(alphas=[10, 100, 1000, 5000]).fit(Z[tr], ((y - p0) / q)[tr])
        w = dict(avg=[float(x) for x in co], intercept=float(m.intercept_), alpha=float(m.alpha_), mean=mean.round(6).to_dict(),
                 sd=sd.round(6).to_dict(), coef={c: float(v) for c, v in zip(X.columns, m.coef_)}, k=.1)
        W[s] = w
        mu, _ = J.predict(u, s, W)
        nll = lambda k: -nbinom.logpmf(y[tr].astype(int), 1 / k, 1 / (1 + k * mu[tr])).mean()
        w["k"] = round(float(minimize_scalar(nll, bounds=(.002, .6), method="bounded").x), 3)
        e0, e1 = (y - p0)[~tr] ** 2 / q[~tr] ** 2, (y - mu)[~tr] ** 2 / q[~tr] ** 2
        print(f"{s}: 2026-27 error cut on top of his average {100 * (1 - e1.sum() / e0.sum()):.1f}% | spread k {w['k']} | alpha {m.alpha_}"
              f" | mean actual/projected 2026-27 {y[~tr].sum() / mu[~tr].sum():.3f}")
        print("   ", {c: round(v, 3) for c, v in w["coef"].items()})
    J.DIR.mkdir(parents=True, exist_ok=True)
    W["fitted"] = "2024-25 and 2025-26 regular seasons, players at 18+ minutes with 8+ earlier games"
    (J.DIR / "weights.json").write_text(json.dumps(W, indent=1))
    ly[ly.season == 2026].drop(columns="season").round(4).to_csv(J.DIR / "last_season_2026.csv", index=False)
