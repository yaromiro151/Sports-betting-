"""Cumulative check of the halftime playbook's team-lead filters (team up 6+, team down 6+): overs at DK's live
price, all lines and inside the playbook's other filters (no edge / 10% edge). One row per line (latest snapshot).
Sources: history/analysis/halftime-2026-12-10/halftime_lines.csv (Nov 25 - Dec 8, half and late Q2),
history/analysis/minutes-2026-12-11/dec10_graded.csv (Dec 10), history/analysis/review-2026-12-12/dec11_graded.csv.
Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV  # noqa: E402

A = pd.read_csv(ROOT / "history/analysis/halftime-2026-12-10/halftime_lines.csv")
A = A[A.phase.isin(["half", "q2"])].assign(team_lead=lambda d: d.lead, night="Nov 25-Dec 8")
B = pd.read_csv(ROOT / "history/analysis/minutes-2026-12-11/dec10_graded.csv")
order = {'7pm': 0, '7pm-b': 1, '730pm': 2, '8pm-tormil': 3, '8pm-pordal': 4, '9pm': 5, '10pm-minsac': 6, '10pm-b': 7,
         '1030pm': 8}
B = (B[B.stale != True].assign(o=B.file.map(order)).sort_values("o")
     .drop_duplicates(["matchup", "player", "stat", "line"], keep="last").assign(night="Dec 10"))
C = pd.read_csv(ROOT / "history/analysis/review-2026-12-12/dec11_graded.csv")
C = (C[C.stale != True].assign(o=C.snap.str.startswith("Half").astype(int)).sort_values("o")
     .drop_duplicates(["player", "stat", "line"], keep="last").assign(night="Dec 11"))
cols = ["night", "player", "stat", "line", "over", "under", "need", "exp_left", "edge_over", "stale", "team_lead",
        "over_win", "ret_over"]
L = pd.concat([A[cols], B[cols], C[cols]], ignore_index=True)


def other(r, edge):
    return not [w for w in LV.halftime_why(r, edge) if not w.startswith(("team up", "team down"))]


L["in_noedge"] = [other(r, None) for _, r in L.iterrows()]
L["in_edge"] = [other(r, LV.LIVE_MIN_EDGE) for _, r in L.iterrows()]
L["grp"] = np.where(L.team_lead >= 6, "up 6+", np.where(L.team_lead <= -6, "down 6+", "within 5"))


def s(g):
    return pd.Series({"n": len(g), "hit": g.over_win.mean(), "roi": g.ret_over.mean(), "units": g.ret_over.sum()})


for lab, m in [("all overs", L.index == L.index), ("inside other filters, no edge", L.in_noedge),
               ("inside other filters, 10% edge", L.in_edge)]:
    t = L[m].groupby(["grp", "night"], sort=False).apply(s, include_groups=False)
    tot = L[m].groupby("grp").apply(s, include_groups=False)
    print(f"\n== {lab}"); print(t.round(3).to_string()); print("-- all nights"); print(tot.round(3).to_string())

# per night and by lead size, inside the other filters (no edge)
A2 = pd.read_csv(ROOT / "history/analysis/halftime-2026-12-10/halftime_lines.csv")
A2 = A2[A2.phase.isin(["half", "q2"])].assign(team_lead=lambda d: d.lead, night=lambda d: d.date)
B2 = B.assign(night="2026-12-10"); C2 = C.assign(night="2026-12-11")
N = pd.concat([A2[cols], B2[cols], C2[cols]], ignore_index=True)
N["in_noedge"] = [other(r, None) for _, r in N.iterrows()]
N["grp"] = np.where(N.team_lead >= 15, "up 15+", np.where(N.team_lead >= 6, "up 6-14",
                    np.where(N.team_lead <= -6, "down 6+", "within 5")))
U = N[N.in_noedge & N.grp.str.startswith("up")]
print("\n== team up 6+, inside other filters (no edge), by night"); print(U.groupby("night").apply(s, include_groups=False).round(3).to_string())
print("\n== by lead size, inside other filters (no edge)"); print(N[N.in_noedge].groupby("grp").apply(s, include_groups=False).round(3).to_string())
nights_pos = (U.groupby("night").ret_over.sum() > 0).sum()
print("nights with up-6+ units > 0:", nights_pos, "of", U.night.nunique())
N["era"] = np.where(N.night < "2026-12-10", "Nov 25-Dec 8", "Dec 10-11")
print("\n== by lead size and era, inside other filters (no edge)")
print(N[N.in_noedge].groupby(["grp", "era"]).apply(s, include_groups=False).round(3).to_string())
N["in_edge"] = [other(r, LV.LIVE_MIN_EDGE) for _, r in N.iterrows()]
print("\n== by lead size and era, inside other filters AND 10% edge")
print(N[N.in_edge].groupby(["grp", "era"]).apply(s, include_groups=False).round(3).to_string())
print(N[N.in_edge].groupby(["grp"]).apply(s, include_groups=False).round(3).to_string())
print("games (matchups) behind up 6-14 inside filters:", N[N.in_noedge & (N.grp == "up 6-14")].groupby("era").night.nunique().to_dict())
