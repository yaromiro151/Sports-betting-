"""Jan 1 review: the halftime score filter (pending decision 9 in the Dec 25 review), teams up 6+ against down 6+.
The coded live.props_anyway lists, Dec 20-23 (props_anyway_graded.csv from the Dec 21-24 reviews) plus Dec 25 (this
review's grade_halftime.py). Dec 20-23 lines all went through the live gate as score-filter BLOCKs; on Dec 25 the seven
lines were printed on the snapshots but not run through the gate (no -live- file for r1, r2, r4), so they are the same
coded list, graded the same way. At DK's live over price: hit, break-even, return, 95% intervals (Wilson for the hit
rate; bootstrap for the return by line and by team-game). Also pooled with the Nov 25 - Dec 8 sample the filter was
built on (props-anyway definition), as in the Dec 24 review.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/score_filter.py"""
import numpy as np
import pandas as pd
from sportsedge import live
from sportsedge.pricing import implied_prob

rng = np.random.default_rng(1226)


def wilson(w, n, z=1.96):
    p = w / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def boot(x, groups=None, B=20000):
    x = np.asarray(x, float)
    if groups is None:
        idx = rng.integers(0, len(x), (B, len(x)))
        return np.percentile(x[idx].mean(1), [2.5, 97.5])
    g = pd.Series(x).groupby(np.asarray(groups))
    sums, cnts = g.sum().values, g.size().values
    idx = rng.integers(0, len(sums), (B, len(sums)))
    return np.percentile(sums[idx].sum(1) / cnts[idx].sum(1), [2.5, 97.5])


def summary(lab, x, won, profit, price, groups=None):
    n, w = len(x), int(won.sum())
    lo, hi = wilson(w, n)
    be = price.map(implied_prob).mean()
    rb = boot(profit)
    line = (f"{lab}: n {n}, {w}-{n - w}, hit {w / n:.3f} (95% {lo:.3f}-{hi:.3f}), break-even {be:.3f}, "
            f"units {profit.sum():+.2f}, return {profit.mean():+.3f} (95% by line {rb[0]:+.3f} to {rb[1]:+.3f}")
    if groups is not None:
        rg = boot(profit, groups)
        line += f"; by team-game, {pd.Series(groups).nunique()} clusters: {rg[0]:+.3f} to {rg[1]:+.3f}"
    print(line + ")")


frames = []
for d, night in [(21, "2026-12-20"), (22, "2026-12-21"), (23, "2026-12-22"), (24, "2026-12-23"), (26, "2026-12-25"), (27, "2026-12-26"), (28, "2026-12-27"),
                 (29, "2026-12-28"), (30, "2026-12-29"), (31, "2026-12-30"), ("01", "2026-12-31")]:
    x = pd.read_csv(f"history/analysis/review-{'2027-01' if d == '01' else '2026-12'}-{d}/props_anyway_graded.csv")
    frames.append(x.assign(night=night))
G = pd.concat(frames, ignore_index=True)
G["over_won"] = G.over_won.astype(bool)
G["filt"] = np.where(G.team_lead > 0, "up 6+", "down 6+")
G["cluster"] = G.night + " " + G.game.str.split(" \\(").str[0] + " " + G.team
print("score-filter lines by night and side:")
print(G.groupby(["night", "filt"]).agg(n=("over_won", "size"), W=("over_won", "sum"),
                                       units=("over_profit", "sum")).round(2).to_string())
for f, x in G.groupby("filt"):
    summary(f"Dec 20-31 {f}", x, x.over_won, x.over_profit, x.over, x.cluster)
    y = x[x.night < "2026-12-31"]
    summary(f"  Dec 20-30 {f} (the Dec 31 review's sample)", y, y.over_won, y.over_profit, y.over, y.cluster)
    z = x[x.night == "2026-12-31"]
    summary(f"  Dec 31 {f}", z, z.over_won, z.over_profit, z.over)
up = G[G.filt == "up 6+"].copy()
up["lead_b"] = pd.cut(up.team_lead, [5, 9, 14, 100], labels=["6-9", "10-14", "15+"])
print("\nup 6+ by lead:")
print(up.groupby("lead_b", observed=True).agg(n=("over_won", "size"), W=("over_won", "sum"),
                                              units=("over_profit", "sum")).round(2).to_string())
print("up 6+ by stat:")
print(up.groupby("stat").agg(n=("over_won", "size"), W=("over_won", "sum"), units=("over_profit", "sum")).round(2).to_string())
print("up 6+ model said", round(up.model_over.mean(), 3), "DK no-vig", round(up.dk_over.mean(), 3), "hit",
      round(up.over_won.mean(), 3))
print("up 6+ coded stake at 0.10 (sum of $):", int(up.stake_010.fillna(0).sum()),
      "; at 0.20:", int(up.stake_020.fillna(0).sum()))
lost_by_one = up[(~up.over_won) & (up.line - up.final <= 1)]
print("up 6+ losses by one (final within 1 of the line):", len(lost_by_one), "of", int((~up.over_won).sum()))

# pooled with the original Nov 25 - Dec 8 sample (props-anyway definition: fails only the score filter, 10%+ edge)
H = pd.read_csv("history/analysis/halftime-2026-12-10/halftime_lines.csv")
H = H[~H.stale.astype(bool)].copy()
H["team_lead"] = H.lead
H["over_won"] = H.over_win.astype(bool)
H["over_profit"] = H.ret_over
whys = [live.halftime_why(r) for _, r in H.iterrows()]
H["pa"] = [bool(w) and all(s.startswith(("team up", "team down")) for s in w) for w in whys]
H["cluster"] = H.date + " " + H.matchup + " " + H.team
o = H[H.pa & (H.team_lead > 5)]
pool = pd.concat([o[["over_won", "over_profit", "over", "cluster"]], up[["over_won", "over_profit", "over", "cluster"]]])
summary("\nup 6+ original (Nov 25 - Dec 8) + Dec 20-31", pool, pool.over_won, pool.over_profit, pool.over, pool.cluster)
d = G[G.filt == "down 6+"]
od = H[H.pa & (H.team_lead < -5)]
pd_ = pd.concat([od[["over_won", "over_profit", "over", "cluster"]], d[["over_won", "over_profit", "over", "cluster"]]])
summary("down 6+ original + Dec 20-31", pd_, pd_.over_won, pd_.over_profit, pd_.over, pd_.cluster)
