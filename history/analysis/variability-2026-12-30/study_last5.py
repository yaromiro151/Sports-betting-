"""After the fact: the 'cleared it five straight' bet, the last-5 minimum as a floor, and the floors in sportsedge/ranges.py.
PYTHONPATH=.:history/analysis/variability-2026-12-30 python study_last5.py <dir>"""
import sys

import numpy as np
import pandas as pd

D = sys.argv[1]
from sportsedge import ranges as R  # noqa: E402

A = pd.read_pickle(f"{D}/dk.pkl")
b = pd.read_pickle(f"{D}/feat.pkl")
b = b[b.season == 2027].sort_values(["pid", "date"])
G = {(p): g for p, g in b.groupby("pid")}


def ci(x, col):
    q = x.groupby("game_id")[col].agg(["sum", "size"]); r = np.random.default_rng(5); i = r.integers(0, len(q), (4000, len(q)))
    return np.percentile(100 * q["sum"].values[i].sum(1) / q["size"].values[i].sum(1), [2.5, 97.5]).round(1)


rows = []
for r in A.itertuples():
    g = G[r.pid]; v = g[g.date < r.date][r.S].values
    if len(v) < 10:
        continue
    st = "3pm" if r.S == "tpm" else r.S
    f = R.player_range(r.line, r.over, r.under, st)
    rows.append(dict(game_id=r.game_id, day=r.day, S=r.S, y=r.y, line=r.line, won=r.won, fair=r.fair, ret_o=r.ret_o, ret_u=r.ret_u, c5=(v[-5:] > r.line).sum(),
                     c10=(v[-10:] > r.line).sum(), min5=v[-5:].min(), floor=f["floor"], ceil=f["ceiling"], fp=f["floor_p"], cp=f["ceiling_p"]))
X = pd.DataFrame(rows)
X["gap"] = X.won - X.fair
print("cleared tonight's line in N of his last 5:")
for k in range(6):
    x = X[X.c5 == k]
    print(f"  {k}/5: n {len(x)}, over hit {100 * x.won.mean():.1f}%, DK fair {100 * x.fair.mean():.1f}%, over return {100 * x.ret_o.mean():+.1f}% {ci(x, 'ret_o')}, under return {100 * x.ret_u.mean():+.1f}% {ci(x, 'ret_u')}")
for lab, x in (("9+ of last 10", X[X.c10 >= 9]), ("1 or fewer of last 10", X[X.c10 <= 1])):
    print(f"  {lab}: n {len(x)}, over hit {100 * x.won.mean():.1f}%, DK fair {100 * x.fair.mean():.1f}%, over {100 * x.ret_o.mean():+.1f}%, under {100 * x.ret_u.mean():+.1f}%")
z = X[X.min5 >= 1]
print("\nlast-5 minimum reached again:", {s: f"{100 * (q.y >= q.min5).mean():.0f}% (n {len(q)})" for s, q in z.groupby("S")}, "all %.1f%%" % (100 * (z.y >= z.min5).mean()))
h = X[X.day >= "2026-12-13"]
print("ranges.py floors, Dec 13-29:", {s: f"said {100 * q.fp.mean():.0f}% hit {100 * (q.y >= q.floor).mean():.0f}% (n {len(q)})" for s, q in h[h.floor >= 1].groupby("S")})
print("ranges.py ceilings, Dec 13-29:", {s: f"said {100 * q.cp.mean():.0f}% hit {100 * (q.y >= q.ceil).mean():.0f}% (n {len(q)})" for s, q in h.groupby("S")})
w = h[h.floor >= 1]
print("all floors %.1f said, %.1f hit, n %d | ceilings %.1f said, %.1f hit, n %d" % (100 * w.fp.mean(), 100 * (w.y >= w.floor).mean(), len(w), 100 * h.cp.mean(), 100 * (h.y >= h.ceil).mean(), len(h)))
lo = z[(z.min5 > z.floor)]; print("where the last-5 minimum is above the tool's floor: reached %.1f%% (n %d)" % (100 * (lo.y >= lo.min5).mean(), len(lo)))
