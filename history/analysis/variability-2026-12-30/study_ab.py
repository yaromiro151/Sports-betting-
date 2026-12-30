"""Parts A and B of PLAN.md. Usage: python -I study_ab.py <dir with feat.pkl>   (stats run in parallel, about a minute)"""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV

warnings.filterwarnings("ignore")
D = sys.argv[1]
STATS = ["pts", "reb", "ast", "tpm", "stl", "blk", "tov", "pra"]


def groups(s):
    return {"recent form": [f"f3_{s}", f"f5_{s}", f"f1_{s}"], "streak": [f"streak_{s}"], "shooting luck": ["luck_fga", "luck_tpa"],
            "volume and minutes trend": ["min_tr", "fga_tr", "tpa_tr"], "opponent": [f"opp_{s}"], "opponent by position": [f"opos_{s}"],
            "rest": ["b2b", "ob2b", "rust"], "home": ["home"], "game line": ["spread", "absspread", "total"],
            "teammates out": [f"dvac_{s}", "nout"], "starting or not": ["start_chg", "starter"], "past games v this team": [f"vs_{s}"],
            "own volatility": [f"vol_{s}"]}


def load():
    b = pd.read_pickle(f"{D}/feat.pkl")
    u = b[(b.gn >= 8) & (b.min_avg >= 18)].copy()
    u["min_tr"] = u.min_l5 / u.min_avg - 1
    u["fga_tr"] = (u.fga_l5 - u.fga_avg) / np.sqrt(u.fga_avg + 1)
    u["tpa_tr"] = (u.tpa_l5 - u.tpa_avg) / np.sqrt(u.tpa_avg + 1)
    u["absspread"] = u.spread.abs()
    for s in STATS:
        q = np.sqrt(np.maximum(u[f"base_{s}"], 0.2))
        for w in (1, 3, 5):
            u[f"f{w}_{s}"] = (u[f"l{w}_{s}"] - u[f"base_{s}"]) / q
        u[f"dvac_{s}"] = u[f"dvac_{s}"] * u[f"base_{s}"] / u.groupby("season")[f"base_{s}"].transform("mean") / q
    return u


def boot(err0, err1, date, B=2000, seed=1):
    """% cut in squared error, with a 95% range that resamples whole nights."""
    a = pd.DataFrame(dict(d=date.values, a=err0, b=err1)).groupby("d").sum()
    r = np.random.default_rng(seed)
    i = r.integers(0, len(a), (B, len(a)))
    A, C = a.a.values[i].sum(1), a.b.values[i].sum(1)
    return 100 * (1 - a.b.sum() / a.a.sum()), *np.percentile(100 * (1 - C / A), [2.5, 97.5])


def one(s):
    u = load()
    y, base = u[s], u[f"base_{s}"]
    q = np.sqrt(np.maximum(base, 0.2))
    G = groups(s)
    X = u[[c for v in G.values() for c in v]].astype(float)
    tr = (u.season < 2027).values
    te = ~tr
    mu, sd = X[tr].mean(), X[tr].std().replace(0, 1)
    X = ((X - mu) / sd).clip(-5, 5).fillna(0)
    # A
    w = u.groupby(["pid", "season"])
    n = w[s].transform("size")
    dev = (y - w[s].transform("mean")) * np.sqrt(n / (n - 1).clip(lower=1))
    ok = n >= 15
    var = (dev[ok] ** 2).mean()
    if s in ("pts", "pra"):
        luck = (9 * u.tpm + 4 * (u.fgm - u.tpm) + u.ftm)[ok].mean() + (0 if s == "pts" else (u.reb + u.ast)[ok].mean())
    else:
        luck = y[ok].mean()
    dm = u["min"] - w["min"].transform("mean")
    rate = w[s].transform("sum") / w["min"].transform("sum")
    r2m = 1 - ((dev - rate * dm)[ok] ** 2).mean() / var
    A = dict(stat=s, avg=y[ok].mean(), swing=np.sqrt(var), counting_luck=luck / var, minutes=r2m,
             over_avg=(y > base)[ok].mean(), median_ratio=np.nan)
    # volatility as a trait: squared miss over the average, odd games against even, and last season against this one
    e = ((y - base) ** 2 / np.maximum(base, 0.2))
    h = u.groupby(["pid", "season"]).cumcount() % 2
    t = e.groupby([u.pid, u.season, h]).agg(["mean", "size"]).unstack()
    t = t[(t[("size", 0)] >= 12) & (t[("size", 1)] >= 12)]
    A["vol_split_half"] = np.corrcoef(t[("mean", 0)], t[("mean", 1)])[0, 1]
    ps = e.groupby([u.pid, u.season]).agg(["mean", "size"])
    ps = ps[ps["size"] >= 12]["mean"].unstack()
    c = [ps[[a, a + 1]].dropna() for a in (2025, 2026)]
    A["vol_season_to_season"] = np.mean([np.corrcoef(x.iloc[:, 0], x.iloc[:, 1])[0, 1] for x in c])
    # B: the average, calibrated on the first two seasons; every group alone on top of it, then all together
    B1 = np.column_stack([base, u["min_avg"], base * 0 + 1])
    co = np.linalg.lstsq(B1[tr] / q[tr].values[:, None], (y / q)[tr], rcond=None)[0]
    p0 = B1 @ co
    r = ((y - p0) / q).values
    e0 = r[te] ** 2
    out = []

    def fit(cols):
        m = RidgeCV(alphas=[10, 100, 1000, 5000]).fit(X.loc[tr, cols], r[tr])
        return m, (r[te] - m.predict(X.loc[te, cols])) ** 2
    for k, cols in G.items():
        m, e1 = fit(cols)
        ex = X.loc[te, cols].copy()
        out.append((s, k, *boot(e0, e1, u.game_date[te]), " ".join(f"{a}:{v:+.3f}" for a, v in zip(cols, m.coef_))))
    allc = list(X.columns)
    m, e1 = fit(allc)
    out.append((s, "ALL (linear)", *boot(e0, e1, u.game_date[te]), ""))
    nof = [c for k, v in G.items() if k not in ("recent form", "streak", "shooting luck", "volume and minutes trend") for c in v]
    m2, e2 = fit(nof)
    out.append((s, "ALL without his recent games", *boot(e0, e2, u.game_date[te]), ""))
    h = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=10,
                                      random_state=0)
    Xh = X.assign(base=base, m=u.min_avg)
    h.fit(Xh[tr], r[tr])
    e3 = (r[te] - h.predict(Xh[te])) ** 2
    out.append((s, "ALL (boosted trees)", *boot(e0, e3, u.game_date[te]), ""))
    A["r2_pregame_within"] = np.nan
    pf = (p0 + m.predict(X) * q)
    dte = (y - base)[te]
    A["r2_pregame_within"] = 1 - ((y - pf)[te] ** 2).sum() / ((y - p0)[te] ** 2).sum()
    A["mae_avg_only"], A["mae_full"] = (y - p0)[te].abs().mean(), (y - pf)[te].abs().mean()
    pd.DataFrame(dict(game_id=u.game_id, pid=u.pid, game_date=u.game_date, player=u.player, stat=s, y=y, base=base, p0=p0, pf=pf,
                      season=u.season)).to_pickle(f"{D}/pred_{s}.pkl")
    return A, out


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(one, STATS))
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 120)
    a = pd.DataFrame([r[0] for r in res]).drop(columns="median_ratio")
    print(a.round(3).to_string(index=False))
    o = pd.DataFrame([x for r in res for x in r[1]], columns=["stat", "signal", "cut", "lo", "hi", "coef"])
    a.to_csv(f"{D}/A.csv", index=False); o.to_csv(f"{D}/B.csv", index=False)
    print(o.pivot(index="signal", columns="stat", values="cut")[STATS].round(2).to_string())
    print("\nrange above zero:")
    print(o.assign(ok=np.where(o.lo > 0, "yes", ".")).pivot(index="signal", columns="stat", values="ok")[STATS].to_string())
    print(o[o.stat.isin(["pts", "reb", "ast", "tpm"])][["stat", "signal", "cut", "lo", "hi", "coef"]].round(2).to_string(index=False))
