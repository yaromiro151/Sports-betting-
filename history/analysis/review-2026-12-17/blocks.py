"""Dec 17 review: were the Dec 16 blocks right? The user's 17 pregame overrides (11 props anyway + 6 LAL@MIN deep dive;
McDaniels ast is in both) by the verdict and flags they carried in the pre-game record (flag_record.py logic: the
<date>.csv, then -extra- files, then -rerun), plus every graded pregame pick since Nov 24 that went out over a BLOCK.
1 unit a pick at the logged DK price. Run from the repo root: python history/analysis/review-2026-12-17/blocks.py"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, ".")
from sportsedge.props import _norm
from sportsedge.pricing import implied_prob

P = pd.read_csv("history/prop_picks.csv")
P = P[(P.kind != "live") & P.result.isin(["W", "L"])].copy()
P["_n"] = P.player.map(_norm)
recs = []
for d in sorted(P.date.unique()):
    fs = [Path(f"history/preflight/{d}.csv")] + sorted(Path("history/preflight").glob(f"{d}-extra-*.csv")) + \
         [Path(f"history/preflight/{d}-rerun.csv")]
    for i, f in enumerate(fs):
        if f.exists():
            recs.append(pd.read_csv(f).assign(date=d, pri=i))
R = pd.concat(recs, ignore_index=True)
R["_n"] = R.player.map(_norm)
R = R.sort_values("pri").drop_duplicates(["date", "_n", "stat", "side", "line"], keep="first")
M = P.merge(R[["date", "_n", "stat", "side", "line", "verdict", "reasons"]], on=["date", "_n", "stat", "side", "line"],
            how="inner").drop_duplicates(["date", "_n", "stat", "side", "line"])
M["reasons"] = M.reasons.fillna("")
M["imp"] = M.price.map(implied_prob)
f = lambda g: pd.Series({"n": len(g), "W": int((g.result == "W").sum()), "L": int((g.result == "L").sum()),
                         "units": round(g.profit.sum(), 2), "roi": round(g.profit.mean(), 3),
                         "exp_W_at_price": round(g.imp.sum(), 1)})
n = M[M.date == "2026-12-16"]
print("Dec 16 pregame overrides by verdict:"); print(n.groupby("verdict").apply(f, include_groups=False).to_string())
print(n[["player", "stat", "side", "line", "price", "verdict", "result", "final"]].to_string(index=False))
KEYS = {"raw edge too big (over BLOCK / under 20%+)": r"BLOCK: raw edge", "rule (role player, not a star, ...)": r"BLOCK: rule",
        "market check": r"BLOCK: market check", "model vs line gap": r"BLOCK: model [\d.]+ vs line",
        "role changed": r"BLOCK: role changed", "bet type off / pts over 60%": r"bet type is off|pregame points over",
        "hot-run WARN": r"edge from a hot run", "under the 1.5% bar": r"under the 1.5% bar"}
rows = []
for k, pat in KEYS.items():
    for lab, X in [("Dec 16", n), ("all time", M)]:
        g = X[X.reasons.str.contains(pat, regex=True)]
        rows.append(dict(flag=k, set=lab, n=len(g), W=int((g.result == "W").sum()), L=int((g.result == "L").sum()),
                         units=round(g.profit.sum(), 2), roi=round(g.profit.mean(), 3) if len(g) else np.nan))
print("\nby flag (a pick can carry several):"); print(pd.DataFrame(rows).to_string(index=False))
print("\nall graded pregame picks with a pre-game record, by verdict:")
print(M.groupby("verdict").apply(f, include_groups=False).to_string())
b = M[M.verdict == "BLOCK"]
print("\nBLOCK picks by month half:"); print(b.groupby(b.date < "2026-12-10").apply(f, include_groups=False).to_string())
