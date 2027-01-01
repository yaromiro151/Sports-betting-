"""Jan 1 review: the new pregame projection (`mu`, sportsedge/projection.py, on the board since Dec 31) against the old
formula (`mu_old`) and DraftKings, on the Dec 31 boards. New lines only, the count towards the 2,000 of RULES Dec 31.
Boards: 11:48 AM (data/priced_2026-12-31.csv) and, for games not started at 2:30 PM, the pre-tip board. One line per player
and stat; a player who didn't play is left out. The old formula is priced with its own spread (props.DISPERSION).
DK's own mean: the mean that makes the new model's distribution give DK's no-vig price at its line.
Intervals: bootstrap over games (4,000); 9 games, so they are wide.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/projection_day1.py"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from sportsedge import props
from sportsedge.pricing import implied_prob

D = "2026-12-31"
pd.set_option("display.width", 220)
rng = np.random.default_rng(1)
box = props.load_boxscores(2027)
T = box[(box.game_date == D) & (box["min"] > 0)].assign(k=lambda x: x.player.map(props._norm)).set_index("k")


def load(f, drop=()):
    b = pd.read_csv(f)
    b = b[~b.matchup.isin(drop) & b.over.notna() & b.under.notna() & b.mu.notna()].drop_duplicates(["player", "stat"]).copy()
    b["n"] = b.player.map(props._norm)
    b = b[b.n.isin(T.index)].copy()
    b["x"] = [float(T.loc[n][s]) for n, s in zip(b.n, b.stat)]
    b["won"] = (b.x > b.line).astype(float)
    b["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(b.over, b.under)]
    r = [int(np.floor(l)) + 1 for l in b.line]
    b["p_new"] = [props.prob_at_least(m, k, i) for m, k, i in zip(b.mu, b.k, r)]
    b["p_old"] = [props.prob_at_least(m, props.DISPERSION[s], i) for m, s, i in zip(b.mu_old, b.stat, r)]
    b["dk_mu"] = [brentq(lambda m: props.prob_at_least(m, k, i) - p, 0.01, 80) for k, i, p in zip(b.k, r, b.dk)]
    return b


ll = lambda p, y: -(y * np.log(p.clip(.01, .99)) + (1 - y) * np.log((1 - p).clip(.01, .99)))


def table(b):
    out = []
    for s, x in [*b.groupby("stat"), ("all", b)]:
        r = dict(stat=s, n=len(x))
        for c in ("mu", "mu_old", "dk_mu"):
            r |= {f"miss {c}": (x[c] - x.x).abs().mean(), f"bias {c}": (x[c] - x.x).mean()}
        for c in ("p_new", "p_old", "dk"):
            r[f"ll {c}"] = ll(x[c], x.won).mean()
        e = (x.mu_old - x.x) ** 2 - (x.mu - x.x) ** 2
        r["sq err cut"] = e.sum() / ((x.mu_old - x.x) ** 2).sum()
        out.append(r)
    return pd.DataFrame(out).round(3).to_string(index=False)


A = load(f"data/priced_{D}.csv")
B = load(f"data/priced_{D}-pretip.csv", drop=("SA @ CHA",))
mix = pd.concat([B, A[~A.set_index(["n", "stat"]).index.isin(B.set_index(["n", "stat"]).index)]], ignore_index=True)
for lab, b in (("11:48 AM board", A), ("2:30 PM board (8 games)", B), ("last board before tip", mix)):
    print(f"\n== {lab}: {len(b)} graded lines, {b.matchup.nunique()} games"); print(table(b))
b = mix
b["d"] = ll(b.p_new, b.won) - ll(b.p_old, b.won)
g = b.groupby("matchup").d.agg(["sum", "size"]).to_numpy()
i = rng.integers(0, len(g), (4000, len(g)))
lo, hi = np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])
print(f"\nlog loss, new minus old: {b.d.mean():+.4f} (95% by game {lo:+.4f} to {hi:+.4f}); new better in {(b.groupby('matchup').d.mean() < 0).sum()} of {b.matchup.nunique()} games")
b["d2"] = ll(b.p_new, b.won) - ll(b.dk, b.won)
g = b.groupby("matchup").d2.agg(["sum", "size"]).to_numpy()
lo, hi = np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])
print(f"log loss, new minus DK: {b.d2.mean():+.4f} (95% by game {lo:+.4f} to {hi:+.4f})")
print("mean |mu - mu_old| by stat:", (b.mu - b.mu_old).abs().groupby(b.stat).mean().round(2).to_dict())
for c, p in (("new", "p_new"), ("old", "p_old")):
    sure = b[np.maximum(b[p], 1 - b[p]) >= .65]
    side = np.where(sure[p] >= .5, sure.won, 1 - sure.won)
    print(f"{c}: 65%+ sure {len(sure)}, said {np.maximum(sure[p], 1 - sure[p]).mean():.1%}, hit {side.mean():.1%}; points only", (sure.stat == 'pts').sum())
b.drop(columns=["log"], errors="ignore").to_csv("history/analysis/review-2027-01-01/projection_day1.csv", index=False)
