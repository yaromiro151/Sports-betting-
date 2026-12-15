"""Proposal (a) test: halftime "props anyway" lines (overs that fail only the playbook's team-lead filter, at the 10%
live edge) re-priced at the player's season rate and at his last-10 rate, i.e. tonight's first-half rate given weight
0. Does the auditor's Dec 14 drop rule ("the 10% edge doesn't hold at his season/last-10 rate") sort winners from
losers? One row per line as in the Dec 12/13 reviews (the 96 lines), plus Dec 14.

Run from the repo root: python history/analysis/review-2026-12-15/anyway_reprice.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sportsedge import live as LV  # noqa: E402
from grade_dec14 import reprice    # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 40)
OUT = Path(__file__).resolve().parent

A = pd.read_csv(ROOT / "history/analysis/halftime-2026-12-10/halftime_lines.csv")
A = A[A.phase.isin(["half", "q2"])].assign(team_lead=lambda d: d.lead, night=lambda d: d.date)
B = pd.read_csv(ROOT / "history/analysis/minutes-2026-12-11/dec10_graded.csv")
order = {'7pm': 0, '7pm-b': 1, '730pm': 2, '8pm-tormil': 3, '8pm-pordal': 4, '9pm': 5, '10pm-minsac': 6, '10pm-b': 7,
         '1030pm': 8}
B = (B[B.stale != True].assign(o=B.file.map(order)).sort_values("o")
     .drop_duplicates(["matchup", "player", "stat", "line"], keep="last").assign(night="2026-12-10"))
C = pd.read_csv(ROOT / "history/analysis/review-2026-12-12/dec11_graded.csv")
C = (C[C.stale != True].assign(o=C.snap.str.startswith("Half").astype(int)).sort_values("o")
     .drop_duplicates(["player", "stat", "line"], keep="last").assign(night="2026-12-11"))
D = pd.read_csv(ROOT / "history/analysis/review-2026-12-13/dec12_graded.csv")
D = D[D.stale != True].assign(night="2026-12-12")
E = pd.read_csv(OUT / "dec14_graded.csv")
E = E[E.stale != True]
cols = ["night", "player", "team", "stat", "line", "over", "under", "now", "mins", "mins_left", "need", "exp_left",
        "model_over", "edge_over", "stale", "team_lead", "over_win", "ret_over"]
for X in (A, B, C, D, E):
    if "team" not in X:
        X["team"] = np.nan
L = pd.concat([A[cols], B[cols], C[cols], D[cols]], ignore_index=True)
L = L[L.stale != True]
L["anyway"] = [bool(w) and all(x.startswith(("team up", "team down")) for x in w)
               for w in (LV.halftime_why(r, LV.LIVE_MIN_EDGE) for _, r in L.iterrows())]
L = reprice(L[L.anyway])
E = E[E.anyway]
E = E[[c for c in L.columns if c in E.columns]]
ALL = pd.concat([L.assign(src="Nov 25-Dec 12"), E.assign(src="Dec 14")], ignore_index=True)
ALL["dup_key"] = ALL.night + ALL.player + ALL.stat + ALL.line.astype(str)
ALL.to_csv(OUT / "anyway_repriced.csv", index=False)


def s(g):
    return pd.Series({"n": len(g), "won": int(g.over_win.sum()), "hit": round(g.over_win.mean(), 3),
                      "roi": round(g.ret_over.mean(), 3), "units": round(g.ret_over.sum(), 2),
                      "model": round(g.model_over.mean(), 3), "p_season": round(g.p_season.mean(), 3)})


print("rows", len(ALL), "of which duplicate q2/half rows of one line:", int(ALL.dup_key.duplicated().sum()))
for lab, X in [("96 lines (Nov 25-Dec 12)", ALL[ALL.src != "Dec 14"]), ("Dec 14", ALL[ALL.src == "Dec 14"]),
               ("all", ALL), ("all, one row per line", ALL.drop_duplicates("dup_key", keep="last"))]:
    print(f"\n== {lab}: {s(X).to_dict()}")
    for rule, col in [("season", "edge_season"), ("last-10", "edge_l10"), ("both (min)", "edge_min_base"),
                      ("either (max)", "edge_max_base")]:
        hold = X[col] >= LV.LIVE_MIN_EDGE
        a, b = s(X[hold]), s(X[~hold])
        print(f"  {rule:12s} holds: n={a.n:3.0f} {a.won:.0f}W hit {a.hit:.0%} roi {a.roi:+.1%} | fails: n={b.n:3.0f} "
              f"{b.won:.0f}W hit {b.hit:.0%} roi {b.roi:+.1%} units {b.units:+.2f}")
    X = X.assign(drop_gap=X.edge_over - X.edge_season)
    print("  by how much of the edge is tonight's rate (edge_over - edge_season):")
    print(X.groupby(pd.cut(X.drop_gap, [-1, 0.0, 0.05, 0.10, 1.0])).apply(s, include_groups=False).to_string())

X = ALL.drop_duplicates("dup_key", keep="last")
print("\n== by night (one row per line): fails at season rate")
for n, g in X.groupby("night"):
    f = g[g.edge_season < LV.LIVE_MIN_EDGE]
    h = g[g.edge_season >= LV.LIVE_MIN_EDGE]
    print(f"  {n} holds {len(h):2d} roi {h.ret_over.mean() if len(h) else np.nan:+.1%} | fails {len(f):2d} "
          f"roi {f.ret_over.mean() if len(f) else np.nan:+.1%}")
print("\n== by stat (one row per line), season rule")
for st, g in X.groupby("stat"):
    f = g[g.edge_season < LV.LIVE_MIN_EDGE]; h = g[g.edge_season >= LV.LIVE_MIN_EDGE]
    print(f"  {st:4s} holds {len(h):3d} roi {h.ret_over.mean() if len(h) else np.nan:+.1%} | fails {len(f):3d} "
          f"roi {f.ret_over.mean() if len(f) else np.nan:+.1%}")
print("\n== Dec 14 rows")
print(ALL[ALL.src == "Dec 14"][["player", "stat", "line", "over", "now", "need", "exp_left", "exp_season", "exp_l10",
                                 "edge_over", "edge_season", "edge_l10", "team_lead", "over_win"]].round(3).to_string())
