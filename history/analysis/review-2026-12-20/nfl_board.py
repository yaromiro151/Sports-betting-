"""Dec 20 review: the Dec 19 NFL pregame boards (SEA @ PHI, CHI @ BUF), every two-sided prop graded against the week 15
box (nfl_box_w15.csv): Brier of the model's over probability vs DK no-vig, both at 11:47 (16:49Z board, 4df9ebe) and
pre-tip (d76f9d8). Same check as the Dec 18 review's TNF board (model 0.293, DK 0.248 on 44 props).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-20/nfl_board.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-20"
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
     "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
box = pd.read_csv(f"{A}/nfl_box_w15.csv")
box["k"] = box.player.map(key)
box = box.drop_duplicates("k").set_index("k")
for lab, f in [("11:47", f"{A}/nfl_priced_1649.csv"), ("pre-tip", "data/nfl_priced_2026-12-19.csv")]:
    b = pd.read_csv(f)
    b = b[b.stat.isin(M) & b.over.notna() & b.under.notna()].copy()
    b["k"] = b.player.map(key)
    b = b[b.k.isin(box.index)]
    b["final"] = [float(box.loc[k][M[s]]) for k, s in zip(b.k, b.stat)]
    b = b[b.final != b.line]
    b["won"] = (b.final > b.line).astype(float)
    b["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(b.over, b.under)]
    bm, bd = ((b.model_over - b.won) ** 2).mean(), ((b.dk - b.won) ** 2).mean()
    print(f"{lab}: {len(b)} props, Brier model {bm:.3f} DK {bd:.3f}; over hit {b.won.mean():.3f}, model {b.model_over.mean():.3f}, "
          f"DK {b.dk.mean():.3f}")
    for k in (0, .1, .2, .3, .5):
        print(f"   weight {k}: {(((k * b.model_over + (1 - k) * b.dk) - b.won) ** 2).mean():.4f}")
    e = b[(b.model_over - b.dk).abs() >= .15]
    print(f"   model 15+ pts from DK: {len(e)}, model side won {int(((e.model_over > e.dk) == (e.won == 1)).sum())}")
