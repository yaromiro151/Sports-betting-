"""Dec 21 review: every logged NBA live pick that went through the live gate (history/preflight/<date>-live-*.csv),
by the gate's verdict and by WARN reason, graded from history/prop_picks.csv (1 unit at the logged price).
For the daily "lost while flagged WARN" note (agent instructions, Dec 6). Run from the repo root:
PYTHONPATH=. python history/analysis/review-2026-12-21/live_warns.py"""
import re
from pathlib import Path
import pandas as pd
from sportsedge import props

key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
P = pd.read_csv("history/prop_picks.csv")
P = P[(P.kind == "live") & (P.sport == "nba") & P.result.isin(["W", "L"])].copy()
P["k"] = P.player.map(key)
recs = []
for f in sorted(Path("history/preflight").glob("*-live-*.csv")):
    x = pd.read_csv(f)
    if "verdict" in x and len(x):
        recs.append(x.assign(date=f.name[:10], file=f.name))
G = pd.concat(recs, ignore_index=True)
G = G[G.sport == "nba"]
G["k"] = G.player.map(key)
G = G.drop_duplicates(["date", "k", "stat", "side", "line"], keep="last")
J = P.merge(G[["date", "k", "stat", "side", "line", "verdict", "reasons"]], on=["date", "k", "stat", "side", "line"],
            how="inner")
print(f"gated live NBA picks: {len(J)} of {len(P)} graded live picks (dates {J.date.min()} to {J.date.max()})")


def rec(x):
    return f"{int((x.result == 'W').sum())}-{int((x.result == 'L').sum())}, {x.profit.sum():+.2f}u (n {len(x)})"


for v, x in J.groupby("verdict"):
    print(f"  verdict {v}: {rec(x)}")
W = J[J.reasons.str.contains("WARN:", regex=False)]
labs = {}
for r in W.itertuples():
    for m in re.findall(r"WARN: ([^|]+)", r.reasons):
        lab = re.sub(r"[\d.+%$-]+", "#", m.split(":")[0].split("(")[0]).strip()[:60]
        labs.setdefault(lab, []).append(r.Index)
for lab, ix in sorted(labs.items(), key=lambda t: -len(t[1])):
    print(f"  WARN '{lab}': {rec(J.loc[sorted(set(ix))])}")
print(J[J.date >= "2026-12-17"][["date", "player", "stat", "side", "line", "price", "verdict", "result", "final"]].to_string(index=False))
