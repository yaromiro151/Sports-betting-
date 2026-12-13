"""Dec 13 review: scoreboard for the night of Dec 12 and all time, from history/prop_picks.csv (1 unit a pick).
Run from the repo root: python history/analysis/review-2026-12-13/scoreboard.py"""
import pandas as pd

p = pd.read_csv("history/prop_picks.csv")
p = p[p.result.isin(["W", "L"])].copy()
p["placed"] = p.placed.astype(str).str.lower().eq("true")
p["usd"] = p.profit * p.stake


def rec(g):
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    return pd.Series({"rec": f"{w}-{l}", "units": round(g.profit.sum(), 2), "usd_at_stake": round(g.usd.sum(), 2)})


n = p[p.date == "2026-12-12"]
print("== Night of Dec 12, by kind and placed"); print(n.groupby(["kind", "placed"]).apply(rec, include_groups=False))
print(n.groupby(["stat", "side"]).apply(rec, include_groups=False))
print("night placed:", rec(n[n.placed]).to_dict(), "night all:", rec(n).to_dict())
print("\n== All time")
for sp in ["nba", "nfl"]:
    s = p[p.sport == sp]
    print(sp, rec(s).to_dict(), "placed", rec(s[s.placed]).to_dict())
a = p[p.sport == "nba"]
print(a.groupby("kind").apply(rec, include_groups=False))
print(a.groupby(["stat", "side"]).apply(rec, include_groups=False))
print("\n== Dropped pregame picks (placed False, pregame/under/single), all time")
d = a[(~a.placed) & a.kind.isin(["pregame", "under", "single"])]
print(rec(d).to_dict()); print(d.groupby("date").apply(rec, include_groups=False))
print("\n== Live picks, all time, placed vs not"); print(a[a.kind == "live"].groupby("placed").apply(rec, include_groups=False))
print("live since Dec 10:", rec(a[(a.kind == "live") & (a.date >= "2026-12-10")]).to_dict())
