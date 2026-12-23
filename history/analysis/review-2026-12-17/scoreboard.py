"""Dec 17 review: scoreboard for Wed Dec 16 (13 NBA games) and all time, from history/prop_picks.csv
(1 unit a pick; $ at the logged stake). Dec 16 rows split into the gate-passing halftime playbook picks and the user's
overrides (a) props anyway 21:00Z, (b) MIL@HOU live deep dive, (c) LAL@MIN pregame deep dive.
Run from the repo root: python history/analysis/review-2026-12-17/scoreboard.py"""
import pandas as pd

P = pd.read_csv("history/prop_picks.csv")
p = P[P.result.isin(["W", "L"])].copy()
p["placed"] = p.placed.astype(str) != "False"     # blank (before Dec 4) counts as placed, as in earlier reviews
p["usd"] = p.profit * p.stake
GATE = {"Max Strus", "Stephon Castle", "Immanuel Quickley", "Ja'Kobe Walter"}


def rec(g):
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    return pd.Series({"rec": f"{w}-{l}", "units": round(g.profit.sum(), 2), "usd_at_stake": round(g.usd.sum(), 2)})


def group(r):
    if r.kind == "live" and r.player in GATE:
        return "gate-passing halftime"
    if r.logged_at.startswith("2026-12-16T21"):
        return "(a) props anyway, pregame"
    if r.kind == "live":
        return "(b) MIL@HOU live deep dive"
    return "(c) LAL@MIN deep dive"


n = p[p.date == "2026-12-16"].copy()
n["grp"] = n.apply(group, axis=1)
print("== Night of Dec 16, by group"); print(n.groupby("grp").apply(rec, include_groups=False))
c = n[(n.grp == "(c) LAL@MIN deep dive") | ((n.player == "Jaden McDaniels") & (n.stat == "ast"))]
print("(c) with McDaniels ast (shared with (a)):", rec(c).to_dict())
print(n.groupby(["kind"]).apply(rec, include_groups=False))
print(n.groupby(["stat", "side"]).apply(rec, include_groups=False))
print("night all:", rec(n).to_dict())
ov = n[n.grp != "gate-passing halftime"]
print("overrides all:", rec(ov).to_dict(), " gate-passing:", rec(n[n.grp == "gate-passing halftime"]).to_dict())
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
print(C.tail(3).to_string())
