"""Dec 18 review: the whole TNF SF @ LAC prop board (data/nfl_priced_2026-12-17.csv, 23:31Z) graded against the ESPN box
(tnf_box.csv; INT from the ESPN passing line): Brier of the model vs DK no-vig on two-sided props, all and SF only, and
how the model's favourite side did when it differed from DK's. Run: PYTHONPATH=. python history/analysis/review-2026-12-18/tnf_board.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-18"
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
box = pd.read_csv(f"{A}/tnf_box.csv").assign(k=lambda d: d.player.map(key)).set_index("k")
M = {"pass_att": "attempts", "pass_yds": "pass_yds", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries",
     "rush_yds": "rush_yds"}
INTS = {"brockpurdy": 1.0, "justinherbert": 0.0}
b = pd.read_csv("data/nfl_priced_2026-12-17.csv")
b = b[b.under.notna() & (b.stat != "anytime_td")].copy()
b["k"] = b.player.map(key)


def fin(r):
    if r.stat == "pass_int":
        return INTS.get(r.k, np.nan)
    if r.stat in M and r.k in box.index:
        return float(box.loc[r.k, M[r.stat]])
    if r.stat == "pass_tds" and r.k in ("brockpurdy", "justinherbert"):
        return {"brockpurdy": 3.0, "justinherbert": 2.0}[r.k]
    if r.stat == "pass_cmp" and r.k in ("brockpurdy", "justinherbert"):
        return {"brockpurdy": 24.0, "justinherbert": 29.0}[r.k]
    return np.nan


b["final"] = b.apply(fin, axis=1)
print("no final:", b[b.final.isna()][["player", "stat"]].values.tolist())
b = b[b.final.notna()].copy()
b["over_won"] = (b.final > b.line).astype(int)
b["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(b.over, b.under)]
for lab, x in [("all", b), ("SF", b[b.team == "SF"]), ("LAC", b[b.team == "LAC"])]:
    bm = ((x.model_over - x.over_won) ** 2).mean(); bd = ((x.dk - x.over_won) ** 2).mean()
    print(f"{lab}: n {len(x)}  Brier model {bm:.4f}  DK {bd:.4f}  overs hit {x.over_won.mean():.2f}  model {x.model_over.mean():.2f}  DK {x.dk.mean():.2f}")
b["model_side"] = np.where(b.model_over > b.dk, "over", "under")
b["gap"] = (b.model_over - b.dk).abs()
b["model_side_won"] = np.where(b.model_side == "over", b.over_won == 1, b.over_won == 0)
for lo in (0.0, 0.10, 0.20):
    x = b[b.gap >= lo]
    print(f"model side where |model - DK| >= {lo:.2f}: {int(x.model_side_won.sum())}-{int((~x.model_side_won).sum())}")
pd.set_option("display.width", 220)
print(b.sort_values("gap", ascending=False)[["player", "team", "stat", "line", "over", "under", "model_over", "dk", "final", "model_side", "model_side_won"]].to_string(index=False))
