"""Live calibration drift, Dec 10-12: rest-of-game output actual / projected by stat (one row per player-stat and
snapshot, non-stale), the model's claimed probability vs what happened at 10%+ edges, and Brier vs DK's no-vig.
Run from the repo root: python history/analysis/review-2026-12-13/drift.py"""
import numpy as np, pandas as pd
B = pd.read_csv("history/analysis/minutes-2026-12-11/dec10_graded.csv").assign(night="Dec 10", snap=lambda d: d.file)
C = pd.read_csv("history/analysis/review-2026-12-12/dec11_graded.csv").assign(night="Dec 11")
D = pd.read_csv("history/analysis/review-2026-12-13/dec12_graded.csv").assign(night="Dec 12")
cols = ["night", "snap", "player", "stat", "line", "now", "exp_left", "final", "model_over", "fair_over", "over_win",
        "ret_over", "edge_over", "stale"]
L = pd.concat([X[cols] for X in (B, C, D)], ignore_index=True)
L = L[L.stale != True]
L["act_left"] = L.final - L.now
one = L.drop_duplicates(["night", "snap", "player", "stat"])
t = one.groupby(["stat", "night"]).apply(lambda g: g.act_left.sum() / g.exp_left.sum(), include_groups=False).unstack()
t["all 3"] = one.groupby("stat").apply(lambda g: g.act_left.sum() / g.exp_left.sum(), include_groups=False)
print("actual / projected rest of game (calibrated live model):"); print(t.round(3))
print("\nlines per night:", L.groupby("night").size().to_dict())
for nm, g in L.groupby("night"):
    e = g[g.edge_over >= 0.10]
    print(f"{nm}: Brier model {((g.model_over - g.over_win) ** 2).mean():.4f} DK {((g.fair_over - g.over_win) ** 2).mean():.4f}"
          f" | 10%+ edge overs n={len(e)} model {e.model_over.mean():.1%} DK {e.fair_over.mean():.1%} hit "
          f"{e.over_win.mean():.1%} ROI {e.ret_over.mean():+.1%}")
e = L[L.edge_over >= 0.10]
print(f"ALL: 10%+ edge overs n={len(e)} model {e.model_over.mean():.1%} DK {e.fair_over.mean():.1%} hit {e.over_win.mean():.1%}"
      f" ROI {e.ret_over.mean():+.1%}")
