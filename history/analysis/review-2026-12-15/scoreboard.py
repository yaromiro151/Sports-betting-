"""Dec 15 review: scoreboard for Mon Dec 14 (11 NBA games + MNF PIT @ JAX) and all time, from history/prop_picks.csv
(1 unit a pick; $ at the logged stake). Run from the repo root: python history/analysis/review-2026-12-15/scoreboard.py"""
import pandas as pd

P = pd.read_csv("history/prop_picks.csv")
p = P[P.result.isin(["W", "L"])].copy()
p["placed"] = p.placed.astype(str) != "False"     # blank (before Dec 4) counts as placed, as in earlier reviews
p["usd"] = p.profit * p.stake


def rec(g):
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    return pd.Series({"rec": f"{w}-{l}", "units": round(g.profit.sum(), 2), "usd_at_stake": round(g.usd.sum(), 2)})


n = p[p.date == "2026-12-14"].copy()
print("== Night of Dec 14"); print(n.groupby(["sport", "kind"]).apply(rec, include_groups=False))
print(n.groupby(["sport", "stat", "side"]).apply(rec, include_groups=False))
print("night all:", rec(n).to_dict())
print("\n== All time")
for sp in ["nba", "nfl"]:
    s = p[p.sport == sp]
    print(sp, rec(s).to_dict(), "placed", rec(s[s.placed]).to_dict())
for sp in ["nba", "nfl"]:
    a = p[p.sport == sp]
    print(f"\n{sp} by kind"); print(a.groupby("kind").apply(rec, include_groups=False))
    print(f"{sp} by stat/side"); print(a.groupby(["stat", "side"]).apply(rec, include_groups=False))
lv = p[(p.sport == "nba") & (p.kind == "live")]
print("\nNBA live since Dec 10 (halftime era):", rec(lv[lv.date >= "2026-12-10"]).to_dict())
C = pd.read_csv("history/challenge_bets.csv")
g = C[C.status.isin(["won", "lost"])]
print("\nChallenge:", len(C), "bets,", (g.status == "won").sum(), "-", (g.status == "lost").sum(), "profit",
      round(g.profit.sum(), 2), "bank", round(500 + g.profit.sum(), 2))
