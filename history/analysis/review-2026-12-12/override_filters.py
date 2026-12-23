"""When the playbook is empty and the user asks for "props anyway": how did halftime overs do by the filter they
failed? Overs at DK's live price, one row per line (latest snapshot), Nov 25 - Dec 11. Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV  # noqa: E402
exec(open(ROOT / "history/analysis/review-2026-12-12/lead_filters.py").read().split("L = pd.concat")[0])
L = pd.concat([A[cols], B[cols], C[cols]], ignore_index=True)
L = L[L.stale != True]


def tag(r):
    w = LV.halftime_why(r, None)
    keys = []
    for x in w:
        if x.startswith(("team up", "team down")): keys.append("lead")
        elif "rung" in x: keys.append("rung 3-4")
        elif x.startswith("price"): keys.append("plus price")
        elif x.startswith("needs"): keys.append("need > proj")
        elif "assist" in x: keys.append("assists")
        else: keys.append("other")
    return "+".join(sorted(set(keys))) or "passes"


L["fails"] = [tag(r) for _, r in L.iterrows()]
L["e10"] = L.edge_over >= LV.LIVE_MIN_EDGE
s = lambda g: pd.Series({"n": len(g), "hit": g.over_win.mean(), "roi": g.ret_over.mean(), "units": g.ret_over.sum()})
print("== overs with live model edge 10%+, by the filters failed (ignoring the edge filter)")
t = L[L.e10].groupby("fails").apply(s, include_groups=False).sort_values("n", ascending=False)
print(t.round(3).to_string())
print("\n== all overs, by filters failed")
print(L.groupby("fails").apply(s, include_groups=False).sort_values("n", ascending=False).head(14).round(3).to_string())
r = L[L.fails.str.contains("rung") & L.stat.eq("pts")]
print("\n== pts overs needing 3-4, by edge: ")
print(r.groupby(pd.cut(r.edge_over, [-1, 0, 0.1, 0.2, 1])).apply(s, include_groups=False).round(3).to_string())
print("\n== edge 10%+ overs, any filters (the preflight PASS text):", s(L[L.e10]).round(3).to_dict())
print("   Dec 3 on:", s(L[L.e10 & (L.night != "Nov 25-Dec 8")]).round(3).to_dict())
