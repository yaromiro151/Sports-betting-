"""Logged NFL live picks (all dates): the model's claimed probability vs DK's no-vig at the snapshot vs what happened.
Dec 13 picks are matched to the snapshot they were priced on. Run after nfl_live_grade.py (reads its CSV).
Run from the repo root: python history/analysis/review-2026-12-14/nfl_live_picks.py"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from sportsedge.pricing import implied_prob
from sportsedge.props import _norm

P = pd.read_csv("history/prop_picks.csv")
L = P[(P.sport == "nfl") & (P.kind == "live")].copy()
G = pd.read_csv("history/analysis/review-2026-12-14/nfl_live_graded.csv")
G["_n"] = G.player.map(_norm); L["_n"] = L.player.map(_norm)
# the snapshot each Dec 13 window was priced on (commit history): 1pm half1; 4pm half4b; SNF halfsnf (Kincaid,
# K. Johnson first lines) and halfsnf3 (re-check: Shakir, Moore, moved Kincaid/K. Johnson lines)
def snap_for(r):
    if r.date != "2026-12-13":
        return None
    t = r.logged_at
    if t < "2026-12-13T20":
        return "half1"
    if t < "2026-12-14":
        return "half4b"
    return "halfsnf3"
L["tag"] = L.apply(snap_for, axis=1)
m = L.merge(G[["date", "tag", "_n", "stat", "line", "dk_over", "model_over", "stale", "now", "need", "exp_left",
               "margin", "game"]], on=["date", "tag", "_n", "stat", "line"], how="left", suffixes=("", "_snap"))
m["p_dk_side"] = np.where(m.side == "over", m.dk_over, 1 - m.dk_over)
m["p_model_side"] = m.model_p
m["imp"] = m.price.map(implied_prob)
cols = ["date", "player", "stat", "side", "line", "price", "model_p", "p_dk_side", "imp", "stale", "need", "exp_left",
        "margin", "result", "final"]
pd.set_option("display.width", 250)
print(m[m.date == "2026-12-13"][cols].round(3).to_string(index=False))
d = m[(m.date == "2026-12-13") & m.result.isin(["W", "L"])]
print(f"\nDec 13 graded: n={len(d)}  W={int((d.result == 'W').sum())}  model says {d.model_p.sum():.1f} wins "
      f"({d.model_p.mean():.3f}), DK no-vig {d.p_dk_side.sum():.1f} ({d.p_dk_side.mean():.3f}), break-even "
      f"{d.imp.sum():.1f}")
a = m[m.result.isin(["W", "L"])]
print(f"All NFL live picks: n={len(a)} W={int((a.result == 'W').sum())} hit {(a.result == 'W').mean():.3f} model "
      f"{a.model_p.mean():.3f} break-even {a.imp.mean():.3f} units {a.profit.sum():.2f}")
print(a.groupby("date").apply(lambda g: pd.Series({"n": len(g), "W": (g.result == "W").sum(), "model": g.model_p.mean(),
      "imp": g.imp.mean(), "units": g.profit.sum()}), include_groups=False).round(3).to_string())
m.to_csv("history/analysis/review-2026-12-14/nfl_live_picks.csv", index=False)
