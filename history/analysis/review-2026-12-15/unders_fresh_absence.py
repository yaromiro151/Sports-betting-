"""Proposal (b) test: halftime live unders when the player's team has a fresh absence of a 30+ minute regular (avg 30+
min over the team's last 10, played one of the team's last 2 games, not in tonight's box). Unders at DK's live price,
one row per line, all saved halftime snapshots Nov 25 - Dec 14. Run grade_dec14.py first. Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from sportsedge import props as P  # noqa: E402
from sportsedge.pricing import decimal  # noqa: E402
src = open(Path(__file__).resolve().parent / "anyway_reprice.py").read()
exec(src.split("from grade_dec14 import reprice")[1].split("L = pd.concat")[0])
cols = ["night", "player", "team", "stat", "line", "under", "edge_under", "stale", "team_lead", "final"]
for X in (A, B, C, D, E):
    for c in cols:
        if c not in X:
            X[c] = np.nan
L = pd.concat([X[cols] for X in (A, B, C, D, E)], ignore_index=True)
L = L[(L.stale != True) & L.final.notna() & L.under.notna() & L.team.notna()].copy()
L["under_win"] = (L.final < L.line).astype(int)
L["ret_under"] = np.where(L.under_win == 1, [decimal(x) - 1 for x in L.under], -1.0)
box = P.load_boxscores(2027); box["_n"] = box.player.map(P._norm)
cache = {}


def fresh(team, night):
    k = (team, night)
    if k in cache:
        return cache[k]
    prior = box[(box.team == team) & (box.game_date < night)]
    dates = sorted(prior.game_date.unique())
    tonight = set(box[(box.team == team) & (box.game_date == night)]._n)
    out = []
    if dates and tonight:
        r10 = prior[prior.game_date.isin(dates[-10:])]
        avg = r10.groupby("_n")["min"].agg(["mean", "size"])
        regs = set(avg[(avg["mean"] >= 30) & (avg["size"] >= 4)].index)
        last2 = set(prior[prior.game_date.isin(dates[-2:])]._n)
        out = sorted((regs & last2) - tonight)
    cache[k] = out
    return out


L["fresh30"] = [fresh(t, n) for t, n in zip(L.team, L.night)]
L["has_fresh"] = L.fresh30.str.len() > 0
s = lambda g: pd.Series({"n": len(g), "won": int(g.under_win.sum()), "hit": round(g.under_win.mean(), 3),
                         "roi": round(g.ret_under.mean(), 3), "games": g.team.astype(str).add(g.night).nunique()})
print("all halftime unders:"); print(L.groupby("has_fresh").apply(s, include_groups=False).to_string())
e = L[L.edge_under >= 0.10]
print("\nunders at a 10%+ live under edge:"); print(e.groupby("has_fresh").apply(s, include_groups=False).to_string())
print("\nby stat, 10%+ edge, fresh absence:"); print(e[e.has_fresh].groupby("stat").apply(s, include_groups=False).to_string())
print("\nteams/nights with a fresh 30+ absence:")
print(L[L.has_fresh].drop_duplicates(["team", "night"])[["night", "team", "fresh30"]].to_string())
print("\nby night, 10%+ edge unders: fresh / not")
for n, g in e.groupby("night"):
    f, o = g[g.has_fresh], g[~g.has_fresh]
    print(f"  {n} fresh {len(f):3d} hit {f.under_win.mean() if len(f) else float('nan'):.0%} roi "
          f"{f.ret_under.mean() if len(f) else float('nan'):+.1%} | other {len(o):3d} roi {o.ret_under.mean():+.1%}")
print("\nany edge, fresh absence, by stat:"); print(L[L.has_fresh].groupby("stat").apply(s, include_groups=False).to_string())
print("\n0-10% edge unders:"); m = L[(L.edge_under >= 0) & (L.edge_under < 0.10)]
print(m.groupby("has_fresh").apply(s, include_groups=False).to_string())


def first_game(team, night):
    """True when every fresh 30+ absentee played the team's previous game (his first game out)."""
    prior = box[(box.team == team) & (box.game_date < night)]
    dates = sorted(prior.game_date.unique())
    last = set(prior[prior.game_date == dates[-1]]._n) if dates else set()
    return any(n in last for n in fresh(team, night))


e = e.assign(first=[first_game(t, n) if h else False for t, n, h in zip(e.team, e.night, e.has_fresh)])
print("\n10%+ edge unders with a fresh 30+ absence: first game out vs 2nd straight")
print(e[e.has_fresh].groupby("first").apply(s, include_groups=False).to_string())
