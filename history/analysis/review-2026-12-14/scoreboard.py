"""Dec 14 review: scoreboard for Sun Dec 13 (NBA + NFL week 14) and all time, from history/prop_picks.csv
(1 unit a pick; $ at the logged stake). Run from the repo root: python history/analysis/review-2026-12-14/scoreboard.py"""
import pandas as pd

P = pd.read_csv("history/prop_picks.csv")
p = P[P.result.isin(["W", "L"])].copy()
p["placed"] = p.placed.astype(str) != "False"     # blank (before Dec 4) counts as placed, as in earlier reviews
p["usd"] = p.profit * p.stake


def rec(g):
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    return pd.Series({"rec": f"{w}-{l}", "units": round(g.profit.sum(), 2), "usd_at_stake": round(g.usd.sum(), 2)})


n = p[p.date == "2026-12-13"].copy()
# windows: NFL logged_at tells the window apart
def window(r):
    if r.sport == "nba":
        return "nba"
    t = str(r.logged_at)
    if r.kind == "pregame":
        return "nfl card (Milton)" if t < "2026-12-13T16" else "nfl 4pm bold alt overs"
    if t < "2026-12-13T20":
        return "nfl 1pm halftime"
    if t < "2026-12-14":
        return "nfl 4pm halftime"
    return "nfl SNF halftime"
n["window"] = n.apply(window, axis=1)
print("== Night of Dec 13 by window"); print(n.groupby("window").apply(rec, include_groups=False))
print(n.groupby(["sport", "kind"]).apply(rec, include_groups=False))
print(n.groupby(["sport", "stat", "side"]).apply(rec, include_groups=False))
print("night all:", rec(n).to_dict())
v = P[(P.date == "2026-12-13") & (P.result == "VOID")]
print("voids:", v[["player", "stat", "side", "line"]].values.tolist())
print("\n== All time")
for sp in ["nba", "nfl"]:
    s = p[p.sport == sp]
    print(sp, rec(s).to_dict(), "placed", rec(s[s.placed]).to_dict())
for sp in ["nba", "nfl"]:
    a = p[p.sport == sp]
    print(f"\n{sp} by kind"); print(a.groupby("kind").apply(rec, include_groups=False))
    print(f"{sp} by stat/side"); print(a.groupby(["stat", "side"]).apply(rec, include_groups=False))
