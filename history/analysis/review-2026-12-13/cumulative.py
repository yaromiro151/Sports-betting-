"""Cumulative halftime lines, Nov 25 - Dec 12 (one row per line, latest snapshot): the playbook, the team-lead groups,
heavy prices, and foul trouble on overs. Adds Dec 12 (dec12_graded.csv) to the Dec 12 review's sources.
Run from the repo root: python history/analysis/review-2026-12-13/cumulative.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV  # noqa: E402

A = pd.read_csv(ROOT / "history/analysis/halftime-2026-12-10/halftime_lines.csv")
A = A[A.phase.isin(["half", "q2"])].assign(team_lead=lambda d: d.lead, night=lambda d: d.date, pf=np.nan)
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
cols = ["night", "player", "stat", "line", "over", "under", "need", "exp_left", "model_over", "edge_over", "stale",
        "team_lead", "over_win", "ret_over", "pf", "fair_over"]
for X in (A, B, C, D):
    if "fair_over" not in X:
        X["fair_over"] = np.nan
L = pd.concat([A[cols], B[cols], C[cols], D[cols]], ignore_index=True)
L["in_noedge"] = [not [w for w in LV.halftime_why(r, None) if not w.startswith(("team up", "team down"))]
                  for _, r in L.iterrows()]
L["in_edge"] = L.in_noedge & (L.edge_over >= LV.LIVE_MIN_EDGE)
L["grp"] = np.where(L.team_lead >= 15, "up 15+", np.where(L.team_lead >= 6, "up 6-14",
                    np.where(L.team_lead <= -6, "down 6+", "within 5")))
L["dec12"] = L.night == "2026-12-12"


def s(g):
    return pd.Series({"n": len(g), "hit": g.over_win.mean(), "roi": g.ret_over.mean(), "units": g.ret_over.sum(),
                      "nights_pos": (g.groupby("night").ret_over.sum() > 0).sum(), "nights": g.night.nunique()})


print("== inside the other filters AND the 10% edge, by lead group: before Dec 12 / Dec 12 / all")
for lab, m in [("before", ~L.dec12), ("Dec 12", L.dec12), ("all", L.index == L.index)]:
    print("--", lab); print(L[m & L.in_edge].groupby("grp").apply(s, include_groups=False).round(3).to_string())
print("\n== inside the other filters, any edge, all nights")
print(L[L.in_noedge].groupby("grp").apply(s, include_groups=False).round(3).to_string())

print("\n== threes overs needing 1 (any lead), 10%+ edge: by lead group")
t = L[(L.stat == "3pm") & (L.need == 1) & (L.edge_over >= 0.10)]
print(t.groupby("grp").apply(s, include_groups=False).round(3).to_string())

print("\n== Heavy prices: overs at -250 or shorter, all halftime lines (DK fair where saved)")
for lo, hi in [(-1000, -400), (-400, -250), (-250, -180), (-180, -130)]:
    h = L[(L.over > lo) & (L.over <= hi)]
    print(f"  ({lo},{hi}] n={len(h)} hit {h.over_win.mean():.1%} model {h.model_over.mean():.1%} "
          f"DK fair {h.fair_over.mean():.1%} ROI {h.ret_over.mean():+.1%}")

print("\n== Foul trouble (3+ first-half fouls) on overs, nights with pf saved (Dec 10-12)")
F = L[L.pf.notna()]
for lab, m in [("0-2 fouls", F.pf < 3), ("3 fouls", F.pf == 3), ("4+ fouls", F.pf >= 4)]:
    g = F[m]
    print(f"  {lab:10s} n={len(g)} hit {g.over_win.mean():.1%} model {g.model_over.mean():.1%} DK fair "
          f"{g.fair_over.mean():.1%} ROI {g.ret_over.mean():+.1%}")
