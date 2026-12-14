"""Dec 13 NFL halftime board (the only snapshots with the score): do overs that fit the game script do better?
Script-aligned = the leading team's (7+) carries / rush yards, or the trailing team's (7+) catches, receiving yards
and pass volume. Against = the reverse. Close = within 6. Not-stale lines with both DK prices, no ATD.
Run after nfl_live_grade.py: python history/analysis/review-2026-12-14/nfl_script.py"""
import numpy as np, pandas as pd

G = pd.read_csv("history/analysis/review-2026-12-14/nfl_live_graded.csv")
H = G[(G.date == "2026-12-13") & (G.phase == "half") & G.dk_over.notna() & (G.stat != "anytime_td") & ~G.stale]
H = H[H.tag.isin(["half1", "half4b", "halfsnf3"])].copy()
RUSH = {"rush_att", "rush_yds"}
PASSV = {"rec", "rec_yds", "pass_att", "pass_cmp", "pass_yds"}
def lab(r):
    if abs(r.margin) <= 6:
        return "close (within 6)"
    lead = r.margin > 0
    if (lead and r.stat in RUSH) or ((not lead) and r.stat in PASSV):
        return "aligned"
    if (lead and r.stat in PASSV) or ((not lead) and r.stat in RUSH):
        return "against"
    return "other"
H["script"] = H.apply(lab, axis=1)
H["edge_o"] = H.model_over - H.dk_over
f = lambda g: pd.Series({"n": len(g), "model": g.model_over.mean(), "dk": g.dk_over.mean(), "over_hit": g.y.mean()})
print("all overs, by script"); print(H.groupby("script").apply(f, include_groups=False).round(3).to_string())
print("\nmodel over edge 10%+ (vs DK no-vig), by script")
print(H[H.edge_o >= 0.10].groupby("script").apply(f, include_groups=False).round(3).to_string())
