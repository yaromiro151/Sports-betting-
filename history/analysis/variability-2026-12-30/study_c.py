"""Part C of PLAN.md: does any signal beat DK's no-vig price? Run from the repo root:
PYTHONPATH=.:history/analysis/variability-2026-12-30 python study_c.py <dir>"""
import glob
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
D = sys.argv[1]
sys.argv = [sys.argv[0], D]
from study_ab import groups, load  # noqa: E402

from sportsedge.pricing import decimal, implied_prob  # noqa: E402
from sportsedge.props import _norm  # noqa: E402

S4 = ["pts", "reb", "ast", "tpm"]
# ---- DK lines: last saved pregame price per player, stat and day
fr = []
for f in sorted(glob.glob("history/consensus/nba_*.csv")):
    d = pd.read_csv(f)
    t = f.split("nba_")[1][:-4].replace("_", "T")
    d["ts"] = pd.to_datetime(t, format="%Y-%m-%dT%H%M", utc=True)
    fr.append(d[["commence", "player", "stat", "line", "over", "under", "ts"]])
for f in sorted(glob.glob("data/props_2026-1*.csv")):
    d = pd.read_csv(f)
    if not {"commence", "line", "over", "under", "stat"} <= set(d.columns):
        continue
    day = f.split("props_")[1][:10]
    d["ts"] = pd.to_datetime(day + "T1500", format="%Y-%m-%dT%H%M", utc=True)          # a morning board unless a snapshot is newer
    fr.append(d[["commence", "player", "stat", "line", "over", "under", "ts"]])
L = pd.concat(fr, ignore_index=True)
L["start"] = pd.to_datetime(L.commence, utc=True)
L = L[(L.ts < L.start) & L.over.notna() & L.under.notna() & L.line.notna()]
L["day"] = L.start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
L["n"] = L.player.map(_norm)
L["stat"] = L.stat.replace({"3pm": "tpm"})
po, pu = L.over.map(implied_prob), L.under.map(implied_prob)
L["fair"] = po / (po + pu)
L["bal"] = (L.fair - 0.5).abs()
L = L.sort_values(["ts", "bal"], ascending=[True, False]).drop_duplicates(["day", "n", "stat"], keep="last")
u = load()
u["n"] = u.player.map(_norm)
cuts = u[u.season < 2027]
t = u[u.season == 2027]
rows = []
SIG = {"recent form": "f5_{s}", "streak": "streak_{s}", "shooting luck": None, "volume and minutes trend": None, "opponent": "opp_{s}",
       "opponent by position": "opos_{s}", "rest": "b2b", "home": "home", "game line": "tt", "teammates out": "dvac_{s}",
       "starting or not": "start_chg", "past games v this team": "vs_{s}", "own volatility": "vol_{s}"}
for x in (u,):
    x["tt"] = x.total / 2 - x.spread / 2
u.loc[u.spread.isna(), "tt"] = np.nan
cuts, t = u[u.season < 2027], u[u.season == 2027]
allr = []
for s in S4:
    m = L[L.stat == s].merge(t, left_on=["day", "n"], right_on=["game_date", "n"], suffixes=("_dk", ""))
    m["y"] = m[s]
    m = m[m.y != m.line]
    m["won"] = (m.y > m.line).astype(int)
    m["S"] = s
    for k, c in SIG.items():
        c = {"shooting luck": "luck_tpa" if s == "tpm" else "luck_fga",
             "volume and minutes trend": {"pts": "fga_tr", "tpm": "tpa_tr"}.get(s, "min_tr")}.get(k) or c.format(s=s)
        ref = cuts[c].dropna()
        m[f"z|{k}"] = ((m[c] - ref.mean()) / ref.std()).clip(-4, 4).fillna(0)
        if k in ("rest", "home"):
            m[f"q|{k}"] = np.where(m[c] > 0, 5, 1)
        else:
            m[f"q|{k}"] = np.searchsorted(np.quantile(ref, [.2, .4, .6, .8]), m[c].fillna(ref.median())) + 1
    pr = pd.read_pickle(f"{D}/pred_{s}.pkl").rename(columns={"pf": "proj"})      # `pf` is fouls in the box
    m = m.merge(pr[["game_id", "pid", "proj", "p0"]], on=["game_id", "pid"], how="left")
    allr.append(m)
A = pd.concat(allr, ignore_index=True)
A["lo"] = np.log(A.fair / (1 - A.fair))
A["ret_o"] = np.where(A.won == 1, A.over.map(decimal) - 1, -1.0)
A["ret_u"] = np.where(A.won == 0, A.under.map(decimal) - 1, -1.0)
A.to_pickle(f"{D}/dk.pkl")
print("DK lines graded:", len(A), A.S.value_counts().to_dict(), "nights", A.day.nunique(), "games", A.game_id.nunique())
print(A.groupby("S").agg(n=("won", "size"), over_hit=("won", "mean"), dk_fair=("fair", "mean"), over_ret=("ret_o", "mean"), under_ret=("ret_u", "mean")).round(3).to_string())


def test(m, z):
    """Slope of the signal with DK's no-vig price as the offset; standard error clustered by game."""
    p = m.fair.values
    x = np.column_stack([np.ones(len(m)), m[z].values])
    b = np.zeros(2)
    for _ in range(8):
        q = 1 / (1 + np.exp(-(m.lo.values + x @ b)))
        H = np.linalg.inv((x * (q * (1 - q))[:, None]).T @ x)
        b = b + H @ (x.T @ (m.won.values - q))
    sc = pd.DataFrame(x * (m.won.values - q)[:, None]).groupby(m.game_id.values).sum().values
    V = H @ (sc.T @ sc) @ H
    zz = b[1] / np.sqrt(V[1, 1])
    return b[1] / 4, 2 * norm.sf(abs(zz))


out = []
for s in S4 + ["all"]:
    m = A if s == "all" else A[A.S == s]
    for k in SIG:
        sl, pv = test(m, f"z|{k}")
        lo, hi = m[m[f"q|{k}"] == 1], m[m[f"q|{k}"] == 5]
        out.append(dict(stat=s, signal=k, pts_per_sd=100 * sl, p=pv, n_low=len(lo), low_gap=100 * (lo.won - lo.fair).mean(), low_over=lo.ret_o.mean() * 100,
                        low_under=lo.ret_u.mean() * 100, n_high=len(hi), high_gap=100 * (hi.won - hi.fair).mean(), high_over=hi.ret_o.mean() * 100,
                        high_under=hi.ret_u.mean() * 100))
o = pd.DataFrame(out)
o.to_csv(f"{D}/C.csv", index=False)
pd.set_option("display.width", 250)
print(o[o.stat != "all"].sort_values("p").head(16).round(3).to_string(index=False))
print("tests under p 0.05:", int((o[o.stat != "all"].p < .05).sum()), "of 52 (2.6 expected by chance); under 0.001:", int((o[o.stat != "all"].p < .001).sum()))
print("\nall four stats together:"); print(o[o.stat == "all"].round(3).to_string(index=False))

# ---- one combined model: fit on the first half of the nights, bet the second half
nights = sorted(A.day.unique())
cut = nights[len(nights) // 2]
zs = [f"z|{k}" for k in SIG]
A["gap"] = (A.proj - A.line) / np.sqrt(np.maximum(A.line, .5))
res = []
for name, cols in (("13 signals", zs), ("study projection v line", ["gap"]), ("both", zs + ["gap"])):
    bets = []
    for s in S4:
        m = A[A.S == s]
        a, b = m[m.day < cut], m[m.day >= cut]
        X = lambda d: np.column_stack([d.lo.values] + [d[c].fillna(0).values for c in cols])
        lr = LogisticRegression(C=0.02, max_iter=500).fit(X(a), a.won)
        p = lr.predict_proba(X(b))[:, 1]
        eo, eu = p - b.over.map(implied_prob), (1 - p) - b.under.map(implied_prob)
        side = np.where(eo >= eu, "o", "u")
        e = np.maximum(eo, eu)
        bets.append(b.assign(e=e, side=side, ret=np.where(side == "o", b.ret_o, b.ret_u), ll=-(b.won * np.log(p) + (1 - b.won) * np.log(1 - p)),
                             ll0=-(b.won * np.log(b.fair) + (1 - b.won) * np.log(1 - b.fair))))
    B = pd.concat(bets)
    for th in (0.0, 0.03, 0.06):
        x = B[B.e >= th]
        gsum = x.groupby("game_id").ret.agg(["sum", "size"])
        r = np.random.default_rng(3); i = r.integers(0, len(gsum), (4000, len(gsum)))
        bs = gsum["sum"].values[i].sum(1) / gsum["size"].values[i].sum(1)
        res.append((name, th, len(x), f"{(x.ret > 0).sum()}-{(x.ret < 0).sum()}", 100 * x.ret.mean(), *np.percentile(100 * bs, [2.5, 97.5]), B.ll.mean(), B.ll0.mean()))
print(f"\nfit on nights before {cut}, bet from {cut}:")
print(pd.DataFrame(res, columns=["model", "edge>=", "bets", "record", "return%", "lo", "hi", "logloss", "DK logloss"]).round(4).to_string(index=False))
# which carries the information: the line or the projection
for s in S4:
    m = A[A.S == s].dropna(subset=["proj"])
    X = np.column_stack([m.line, m.proj, m[f"base_{s}"], np.ones(len(m))])
    c = np.linalg.lstsq(X, m.y, rcond=None)[0]
    print(s, "actual ~ line %.2f + study projection %.2f + his average %.2f" % tuple(c[:3]), "| MAE line %.3f projection %.3f average %.3f" % tuple((m.y - m[k]).abs().mean() for k in ("line", "proj", f"base_{s}")),
          "| corr %.3f %.3f %.3f" % tuple(np.corrcoef(m.y, m[k])[0, 1] for k in ("line", "proj", f"base_{s}")))

# after the fact, not in the plan: which stats DK shades, by game
for s in S4:
    m = A[A.S == s]
    q = m.assign(d=m.won - m.fair).groupby("game_id").agg(d=("d", "sum"), n=("d", "size"), u=("ret_u", "sum"), o=("ret_o", "sum"))
    r = np.random.default_rng(4); i = r.integers(0, len(q), (4000, len(q)))
    f = lambda c: np.percentile(100 * q[c].values[i].sum(1) / q.n.values[i].sum(1), [2.5, 97.5]).round(1)
    print(s, "over hit minus DK fair %.1f" % (100 * q.d.sum() / q.n.sum()), f("d"), "under return %.1f" % (100 * q.u.sum() / q.n.sum()), f("u"), "by half", [round(100 * x.ret_u.mean(), 1) for x in (m[m.day < cut], m[m.day >= cut])])
