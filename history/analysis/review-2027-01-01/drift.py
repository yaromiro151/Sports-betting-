"""Jan 1 review: live calibration drift. For each halftime night (Dec 16-31, the reviews' halftime_graded.csv, not stale):
rest of game / projection by stat (one row per player and stat), minutes left, and the 10%+ edge overs and unders.
Also the fun-mode odds from today's balance (25% a day, -110, -3% a bet, to Feb 27).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/drift.py"""
import numpy as np
import pandas as pd
from sportsedge import live, props

box = props.load_boxscores(2027)
FM = {(str(d), props._norm(p)): m for d, p, m in zip(box.game_date.astype(str), box.player, box["min"])}
R = []
for d in (17, 18, 19, 20, 21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32):
    r_ = f"2026-12-{d}" if d < 32 else "2027-01-01"
    x = pd.read_csv(f"history/analysis/review-{r_}/halftime_graded.csv")
    R.append(x[~x.stale.astype(bool)].assign(night=f"2026-12-{d - 1:02d}"))
P = pd.concat(R, ignore_index=True)
P["fm"] = [FM.get((n, props._norm(p)), np.nan) for n, p in zip(P.night, P.player)]
U = P.drop_duplicates(["night", "player", "stat"]).assign(rest=lambda x: x.final - x.now)
t = U.groupby(["night", "stat"])[["rest", "exp_left"]].sum()
t = (t.rest / t.exp_left).unstack().round(2)
print("actual / projected rest of game by night:"); print(t.to_string())
rng = np.random.default_rng(30)
for st, x in U.groupby("stat"):
    g = x.groupby(["night", "gname"])[["rest", "exp_left"]].sum().to_numpy()
    i = rng.integers(0, len(g), (4000, len(g)))
    a, b = np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])
    late = x[x.night >= "2026-12-26"]
    print(f"{st}: pooled {x.rest.sum() / x.exp_left.sum():.3f} (95% by game {a:.3f}-{b:.3f}), n {len(x)}; Dec 26-31 {late.rest.sum() / late.exp_left.sum():.3f} ({len(late)})")
M = P.drop_duplicates(["night", "player"]).assign(err=lambda x: x.fm - x.mins - x.mins_left)
print("\nminutes left, actual minus projected:"); print(M.groupby(["night", "starter"]).err.mean().unstack().round(1).to_string())
for lab, x in [("Dec 31", P[P.night == "2026-12-31"]), ("pooled", P)]:
    o, u = x[x.edge_over >= .10], x[x.edge_under >= .10]
    print(f"{lab}: 10%+ overs {int(o.over_won.sum())}-{int((~o.over_won.astype(bool)).sum())} {o.over_profit.sum():+.2f}u | unders "
          f"{int((~u.over_won.astype(bool)).sum())}-{int(u.over_won.sum())} {u.under_profit.sum():+.2f}u | under 40%: said {x[x.model_over < .4].model_over.mean():.3f} "
          f"DK {x[x.model_over < .4].dk_over.mean():.3f} hit {x[x.model_over < .4].over_won.mean():.3f} ({(x.model_over < .4).sum()}) | "
          f"Brier model {((x.model_over - x.over_won) ** 2).mean():.4f} DK {((x.dk_over - x.over_won) ** 2).mean():.4f}")
g = P.groupby(["night", "gname"]).apply(lambda x: ((x.model_over - x.over_won) ** 2).mean() < ((x.dk_over - x.over_won) ** 2).mean(), include_groups=False)
print("model better in", int(g.sum()), "of", len(g), "games")
x = P[P.night == "2026-12-31"]
x = x.assign(ok=[not live.halftime_why(r) for _, r in x.iterrows()])
print(x[x.ok][["player", "stat", "mins", "mins_left", "fm", "now", "need", "exp_left", "final"]].to_string(index=False))

from sportsedge.funmode import stake
days, n = (pd.Timestamp("2027-02-27") - pd.Timestamp("2027-01-01")).days + 1, 20000
for start in (819.27, 632.83):
    win = goal = bust = 0
    b = np.full(n, start); p = 0.97 / (1 + 100 / 110)
    alive = np.ones(n, bool)
    for _ in range(days):
        s = np.where(alive, np.minimum(np.maximum(1, np.round(.25 * b)), np.ceil((1500 - b) / (100 / 110))), 0)
        w = rng.random(n) < p
        b = b + np.where(w, s * 100 / 110, -s)
        alive = alive & (b < 1500) & (b >= 10)
    print(f"from ${start}: {days} days, reach $1,500 {np.mean(b >= 1500):.0%}, end under $50 {np.mean(b < 50):.0%}, median ${np.median(b):.0f}")
