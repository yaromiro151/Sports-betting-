"""Dec 24 review: the halftime score filter, teams up 6+ against down 6+, at 30+ gate lines.
(1) The gate's score-filter BLOCKs, Dec 20-23 (props_anyway_graded.csv from the Dec 21-24 reviews; each is the coded
    live.props_anyway list, which is what the gate BLOCKed), graded at DK's live over price: hit, break-even, return,
    95% intervals (Wilson for the hit rate; bootstrap for the return, by line and by team-game, since two lines on one
    team in one game move together).
(2) The original sample the filter was built on: history/analysis/halftime-2026-12-10/halftime_lines.csv (1,505
    halftime / late-2nd lines, Nov 25 - Dec 8), the same props-anyway definition (fails only the score filter, 10%+
    live edge) and all overs by team lead.
(3) Dec 10-19 props-anyway lines from the reviews' files where they exist (Dec 18-19).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-24/score_filter.py"""
import numpy as np
import pandas as pd
from sportsedge import live
from sportsedge.pricing import implied_prob

rng = np.random.default_rng(1224)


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
for d, night in [(21, "2026-12-20"), (22, "2026-12-21"), (23, "2026-12-22"), (24, "2026-12-23")]:
    x = pd.read_csv(f"history/analysis/review-2026-12-{d}/props_anyway_graded.csv")
    frames.append(x.assign(night=night))
G = pd.concat(frames, ignore_index=True)
G["filt"] = np.where(G.team_lead > 0, "up 6+", "down 6+")
G["cluster"] = G.night + " " + G.game.str.split(" \\(").str[0] + " " + G.team
print("gate score-filter BLOCKs by night and side:")
print(G.groupby(["night", "filt"]).agg(n=("over_won", "size"), W=("over_won", "sum"),
                                       units=("over_profit", "sum")).round(2).to_string())
for f, x in G.groupby("filt"):
    summary(f"Dec 20-23 {f}", x, x.over_won, x.over_profit, x.over, x.cluster)
    y = x[x.night < "2026-12-23"]
    summary(f"  Dec 20-22 {f}", y, y.over_won, y.over_profit, y.over)
up = G[G.filt == "up 6+"].copy()
up["lead_b"] = pd.cut(up.team_lead, [5, 9, 14, 100], labels=["6-9", "10-14", "15+"])
print("\nup 6+ by lead:")
print(up.groupby("lead_b", observed=True).agg(n=("over_won", "size"), W=("over_won", "sum"),
                                              units=("over_profit", "sum")).round(2).to_string())
print("up 6+ by stat:")
print(up.groupby("stat").agg(n=("over_won", "size"), W=("over_won", "sum"), units=("over_profit", "sum")).round(2).to_string())
print("up 6+ model said", round(up.model_over.mean(), 3), "DK no-vig", round(up.dk_over.mean(), 3), "hit", round(up.over_won.mean(), 3))
print("up 6+ coded stake at 0.10 (sum of $):", int(up.get("stake_010", pd.Series(dtype=float)).fillna(0).sum()))

# (2) the original Nov 25 - Dec 8 sample
H = pd.read_csv("history/analysis/halftime-2026-12-10/halftime_lines.csv")
H = H[~H.stale.astype(bool)].copy()
H["team_lead"] = H.lead
H["over_won"] = H.over_win.astype(bool)
H["over_profit"] = H.ret_over
whys = [live.halftime_why(r) for _, r in H.iterrows()]
H["pa"] = [bool(w) and all(s.startswith(("team up", "team down")) for s in w) for w in whys]
H["passes"] = [not w for w in whys]
H["cluster"] = H.date + " " + H.matchup + " " + H.team
print(f"\noriginal sample: {len(H)} lines, dates {H.date.min()} to {H.date.max()}")
for lab, m in [("up 6+", H.team_lead > 5), ("down 6+", H.team_lead < -5), ("within 5", H.team_lead.abs() <= 5)]:
    x = H[m]
    summary(f"  all overs {lab}", x, x.over_won, x.over_profit, x.over)
    y = H[m & H.pa] if lab != "within 5" else H[m & H.passes]
    if len(y):
        summary(f"  {'props-anyway def' if lab != 'within 5' else 'playbook passes'} {lab}", y, y.over_won, y.over_profit,
                y.over, y.cluster)
H["lead_b"] = pd.cut(H.team_lead, [-100, -15, -6, 5, 9, 14, 100], labels=["down 15+", "down 6-14", "within 5", "up 6-9",
                                                                            "up 10-14", "up 15+"])
print(H[H.pa | H.passes].groupby("lead_b", observed=True).agg(n=("over_won", "size"), hit=("over_won", "mean"),
                                                              ret=("over_profit", "mean")).round(3).to_string())
by_era = H[H.pa & (H.team_lead > 5)].groupby("era").agg(n=("over_won", "size"), hit=("over_won", "mean"),
                                                         ret=("over_profit", "mean")).round(3)
print("original props-anyway up 6+ by month:"); print(by_era.to_string())

# (3) all lines combined: original + Dec 18/19 + gate Dec 20-23, up 6+
extra = []
for d, night in [(19, "2026-12-18"), (20, "2026-12-19")]:
    x = pd.read_csv(f"history/analysis/review-2026-12-{d}/props_anyway_graded.csv")
    if len(x):
        extra.append(x.assign(night=night))
E = pd.concat(extra, ignore_index=True)
E = E[E.team_lead > 5]
summary("Dec 18-19 props-anyway up 6+", E, E.over_won.astype(bool), E.over_profit, E.over)
allup = pd.concat([E[["over_won", "over_profit", "over"]], up[["over_won", "over_profit", "over"]]])
summary("Dec 18-23 props-anyway up 6+", allup, allup.over_won.astype(bool), allup.over_profit, allup.over)

# (4) after the watch list was set (the Dec 21 review, after Dec 20's 4-0): Dec 21-23 only
w = up[up.night >= "2026-12-21"]
summary("\nup 6+ after the watch list was set (Dec 21-23)", w, w.over_won, w.over_profit, w.over, w.cluster)
# (5) pooled with the original props-anyway-definition lines (pre-blend model edge)
o = H[H.pa & (H.team_lead > 5)]
pool = pd.concat([o[["over_won", "over_profit", "over", "cluster"]], up[["over_won", "over_profit", "over", "cluster"]]])
summary("up 6+ original (Nov 25 - Dec 8) + gate (Dec 20-23)", pool, pool.over_won.astype(bool), pool.over_profit, pool.over,
        pool.cluster)
d = G[G.filt == "down 6+"]
od = H[H.pa & (H.team_lead < -5)]
pd_ = pd.concat([od[["over_won", "over_profit", "over", "cluster"]], d[["over_won", "over_profit", "over", "cluster"]]])
summary("down 6+ original + gate", pd_, pd_.over_won.astype(bool), pd_.over_profit, pd_.over, pd_.cluster)
