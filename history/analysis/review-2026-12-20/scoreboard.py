"""Dec 20 review: scoreboard for Sat Dec 19 and all time, from history/prop_picks.csv (1 unit a pick at the logged DK
price; $ at the logged stake), plus the Challenge ledger. Run from the repo root:
PYTHONPATH=. python history/analysis/review-2026-12-20/scoreboard.py"""
import pandas as pd

P = pd.read_csv("history/prop_picks.csv")
p = P[P.result.isin(["W", "L"])].copy()
p["placed"] = p.placed.astype(str) != "False"     # blank (before Dec 4) counts as placed, as in earlier reviews
p["usd"] = p.profit * p.stake


def rec(g):
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    return pd.Series({"rec": f"{w}-{l}", "units": round(g.profit.sum(), 2), "usd_at_stake": round(g.usd.sum(), 2)})


n = p[p.date == "2026-12-19"]
print("== Dec 19:", rec(n).to_dict())
print(n[["kind", "player", "stat", "side", "line", "price", "stake", "result", "final", "profit"]].to_string(index=False))
print("\n== All time")
for sp in ["nba", "nfl"]:
    s = p[p.sport == sp]
    print(sp, rec(s).to_dict(), "placed", rec(s[s.placed]).to_dict())
a = p[p.sport == "nba"]
print("\nnba by kind"); print(a.groupby("kind").apply(rec, include_groups=False))
print("nba by stat/side"); print(a.groupby(["stat", "side"]).apply(rec, include_groups=False))
lv = a[a.kind == "live"]
print("\nNBA live:", rec(lv).to_dict(), " since Dec 10:", rec(lv[lv.date >= "2026-12-10"]).to_dict())
for sp in ["nfl"]:
    s = p[p.sport == sp]
    print("nfl by kind"); print(s.groupby("kind").apply(rec, include_groups=False))
C = pd.read_csv("history/challenge_bets.csv")
print("\nchallenge columns:", C.columns.tolist())
g = C[C.status.isin(["won", "lost"])]
print("Challenge:", len(g), "bets", int((g.status == "won").sum()), "-", int((g.status == "lost").sum()),
      "net", round(g.pnl.sum() if "pnl" in g else g.profit.sum(), 2))
print(C.tail(3).to_string())
ht = a[(a.kind == "live") & (a.date >= "2026-12-10")]
print("\nNBA live Dec 10 on (incl. MIL @ HOU early-Q1 overrides):", rec(ht).to_dict())
# the Dec 19 review's halftime era excluded the MIL @ HOU early-Q1 overrides; list Dec 10-11 live picks to find them
print(a[(a.kind == "live") & (a.date.isin(["2026-12-10", "2026-12-11"]))][["date", "game", "player", "stat", "side", "line", "result", "logged_at"]].to_string())
