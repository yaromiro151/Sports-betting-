"""Dec 17 review: grade the Dec 16 deep-dive game-script sims (deepsim_dec16.py, copied from the session scratchpad)
against the box scores and DK: MIL@HOU priced live at 9:38 of the 1st (1-6), LAL@MIN priced pregame. Over sides only
(one row per DK line), Brier sim vs DK no-vig, and the sim's minutes vs actual.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-17/grade_deepsim.py"""
import numpy as np
import pandas as pd
from sportsedge import props

D = "history/analysis/review-2026-12-17"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-16"]
F = box.set_index("player")
for tag in ["milhou", "lalmin"]:
    s = pd.read_csv(f"{D}/deepsim_{tag}.csv")
    s = s[s.side == "over"].copy()
    s["final"] = [sum(F.loc[p, x] for x in st.split("+")) if p in F.index else np.nan for p, st in zip(s.player, s.stat)]
    s = s[s.final.notna()]
    s["won"] = (s.final > s.line).astype(int)
    main = s[~s.alt]
    for lab, x in [("main lines", main), ("main + alt", s)]:
        print(f"{tag} {lab}: n {len(x)}  Brier sim {((x.sim - x.won) ** 2).mean():.4f}  DK {((x.mkt - x.won) ** 2).mean():.4f}"
              f"  claimed sim {x.sim.mean():.3f} DK {x.mkt.mean():.3f} hit {x.won.mean():.3f}")
    big = main[(main.sim - main.mkt).abs() >= 0.08]
    side_won = np.where(big.sim > big.mkt, big.won, 1 - big.won)
    print(f"  main lines where sim is 8+ pts off DK: {int(side_won.sum())}-{len(big) - int(side_won.sum())} (n {len(big)})")
    pl = pd.read_csv(f"{D}/deepsim_{tag}_players.csv")
    pl["actual_min"] = pl.player.map(box.set_index("player")["min"])
    pl["err"] = pl.proj_min - pl.actual_min
    for st, x in pl[pl.actual_min.notna()].groupby("starter"):
        print(f"  minutes, starter={st}: n {len(x)}  sim-actual bias {x.err.mean():+.1f}  MAE {x.err.abs().mean():.1f}")
    print("  players in the sim who did not play:", pl[pl.actual_min.isna()].player.tolist())
