"""Dec 17 review: the Dec 15 (b) fresh-absence live-under BLOCK on Dec 16's halftime lines, at the study's definition
(10%+ live under edge; team missing a regular who averaged 30+ minutes over its last 10 games (4+ games) and played
one of its last 2; review-2026-12-15/unders_fresh_absence.py). Run grade_halftime.py first. Run from the repo root."""
import numpy as np
import pandas as pd
from sportsedge import props as P
from sportsedge.pricing import decimal

g = pd.read_csv("history/analysis/review-2026-12-17/halftime_graded.csv")
g = g[(g.stale != True) & g.final.notna()].copy()
g["under_win"] = (g.final < g.line).astype(int)
g["ret_under"] = np.where(g.under_win == 1, [decimal(x) - 1 for x in g.under], -1.0)
box = P.load_boxscores(2027); box["_n"] = box.player.map(P._norm); box["game_date"] = box.game_date.astype(str)
night = "2026-12-16"


def fresh(team):
    prior = box[(box.team == team) & (box.game_date < night)]
    dates = sorted(prior.game_date.unique())
    tonight = set(box[(box.team == team) & (box.game_date == night)]._n)
    r10 = prior[prior.game_date.isin(dates[-10:])]
    avg = r10.groupby("_n")["min"].agg(["mean", "size"])
    regs = set(avg[(avg["mean"] >= 30) & (avg["size"] >= 4)].index)
    last2 = set(prior[prior.game_date.isin(dates[-2:])]._n)
    return sorted((regs & last2) - tonight)


F = {t: fresh(t) for t in g.team.unique()}
print({k: v for k, v in F.items() if v})
g["has_fresh"] = g.team.map(lambda t: bool(F.get(t)))
e = g[g.edge_under >= 0.10]
for k, x in e.groupby("has_fresh"):
    print(f"10%+ under edge, fresh={k}: n {len(x)}, won {x.under_win.sum()}, hit {x.under_win.mean():.3f}, "
          f"roi {x.ret_under.mean():+.3f}")
print(e[e.has_fresh][["gname", "player", "team", "stat", "line", "under", "final", "edge_under", "under_win"]].to_string(index=False))
