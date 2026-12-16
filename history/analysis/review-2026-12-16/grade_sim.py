"""Dec 16 review: grade the Dec 15 SA @ CLE 20,000-game sim (history/analysis/sim-2026-12-15/sim_sacle_output.txt)
against the final box. Both cases are graded; Harper was ruled out, so the "Harper out" table is the one that counts.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-16/grade_sim.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props

OUT = "history/analysis/review-2026-12-16"
box = props.load_boxscores(2027)
box = box[(box.game_date.astype(str) == "2026-12-15") & box.team.isin(["SA", "CLE"])]
FIN = {r["player"]: r for r in box[["player", "min", "pts", "reb", "ast", "3pm"]].to_dict("records")}
txt = open("history/analysis/sim-2026-12-15/sim_sacle_output.txt").read()
blocks = re.split(r"=== ", txt)[1:]
out = []
for blk in blocks:
    case = blk.split(":")[0]
    for line in blk.splitlines():
        m = re.match(r"\s*(.+?)\s+(pts|reb|ast|3pm)\s+([\d.]+)\s+(-?\d+)\s+(-?\d+)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(-?[\d.]+)", line)
        if not m:
            continue
        pl, st, ln, ov, un, mean, p10, p90, so, do, gap = m.groups()
        r = FIN.get(pl)
        fin = float(r[st]) if r else np.nan
        out.append(dict(case=case, player=pl, stat=st, line=float(ln), over=int(ov), under=int(un), sim_mean=float(mean),
                        sim_over=float(so), dk_over=float(do), gap=float(gap), final=fin,
                        over_won=(fin > float(ln)) if r else np.nan))
s = pd.DataFrame(out).dropna(subset=["final"])
s.to_csv(f"{OUT}/sim_graded.csv", index=False)


def prof(price, won):
    return (price / 100 if price > 0 else 100 / -price) if won else -1.0


for case, x in s.groupby("case"):
    x = x.copy()
    w = x.over_won.astype(float)
    print(f"\n== {case}: {len(x)} props")
    print(f"  Brier sim {((x.sim_over - w) ** 2).mean():.4f}  DK {((x.dk_over - w) ** 2).mean():.4f}")
    print(f"  mean abs error sim_mean vs final: {(x.sim_mean - x.final).abs().mean():.2f}; line vs final {(x.line - x.final).abs().mean():.2f}")
    big = x[x.gap.abs() >= 0.08].copy()
    big["side"] = np.where(big.gap > 0, "over", "under")
    big["won"] = np.where(big.gap > 0, big.over_won, ~big.over_won.astype(bool))
    big["u"] = [prof(o if sd == "over" else u, wn) for o, u, sd, wn in zip(big.over, big.under, big.side, big.won)]
    print(f"  |gap| >= 8 points: {int(big.won.sum())}-{int((~big.won.astype(bool)).sum())}, {big.u.sum():+.2f} units at the 16:49Z prices")
    print(big[["player", "stat", "side", "line", "sim_mean", "final", "sim_over", "dk_over", "gap", "won"]].to_string(index=False))
    for st, y in x.groupby("stat"):
        print(f"  {st}: sim mean total {y.sim_mean.sum():.1f}, actual {y.final.sum():.0f}, lines {y.line.sum():.1f}")
print("\nminutes: Wemby", FIN["Victor Wembanyama"]["min"], "Castle", FIN["Stephon Castle"]["min"], "Vassell", FIN["Devin Vassell"]["min"])
