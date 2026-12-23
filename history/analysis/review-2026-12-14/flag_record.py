"""Every graded pregame pick (NBA and NFL, placed or not) by the preflight flags it carried in the pre-game record
(history/preflight/<date>.csv, then the day's -extra- files; the -rerun file only when nothing else has the pick).
Which BLOCKs and WARNs lose? Run from the repo root: python history/analysis/review-2026-12-14/flag_record.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from sportsedge.props import _norm
from sportsedge.pricing import implied_prob

P = pd.read_csv("history/prop_picks.csv")
P = P[(P.kind != "live") & P.result.isin(["W", "L"])].copy()
P["placed"] = P.placed.astype(str) != "False"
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
M["imp"] = M.price.map(lambda p: implied_prob(p) if pd.notna(p) else np.nan)
print("graded pregame picks with a preflight record:", len(M), M.date.min(), "-", M.date.max())
f = lambda g: pd.Series({"n": len(g), "W": int((g.result == "W").sum()), "L": int((g.result == "L").sum()),
                         "units": round(g.profit.sum(), 2), "exp_W_at_price": round(g.imp.sum(), 1)})
print("\nby verdict and sport"); print(M.groupby(["sport", "verdict"]).apply(f, include_groups=False).to_string())
KEYS = {"BLOCK model vs line gap": r"BLOCK: model [\d.]+ vs line", "BLOCK raw edge": r"BLOCK: raw edge",
        "BLOCK rule": r"BLOCK: rule", "BLOCK line vs season (role)": r"BLOCK: line [\d.]+ vs season",
        "BLOCK market check": r"BLOCK: market check", "BLOCK questionable (swap)": r"QUESTIONABLE",
        "WARN raw edge": r"WARN: raw edge", "WARN line vs season": r"WARN: line [\d.]+ vs season",
        "WARN replacement starter": "replacement starter", "WARN off-board line": "isn't on the DK board",
        "WARN under the 1.5% bar": "under the 1.5% bar"}
rows = []
for k, pat in KEYS.items():
    g = M[M.reasons.str.contains(pat, regex=True)]
    rows.append(dict(flag=k, n=len(g), W=int((g.result == "W").sum()), L=int((g.result == "L").sum()),
                     units=round(g.profit.sum(), 2), exp_W=round(g.imp.sum(), 1), placed=int(g.placed.sum())))
print("\nby flag (a pick can carry several)"); print(pd.DataFrame(rows).to_string(index=False))
g = M[M.reasons.str.contains(r"BLOCK: model [\d.]+ vs line", regex=True)]
print("\nmodel-vs-line gap BLOCKs:"); print(g[["date", "sport", "player", "stat", "side", "line", "price", "result", "final"]].to_string(index=False))
d13 = M[M.date == "2026-12-13"]
print("\nDec 13:"); print(d13[["sport", "player", "stat", "side", "line", "placed", "verdict", "result"]].to_string(index=False))

g = M[M.reasons.str.contains(r"WARN: line [\d.]+ vs season", regex=True)].copy()
g["ratio"] = g.reasons.str.extract(r"WARN: line ([\d.]+) vs season avg ([\d.]+)").astype(float).pipe(lambda x: x[0] / x[1])
print("\n'line vs season: check role' WARN picks"); print(g[["date", "sport", "player", "stat", "side", "line", "price",
      "placed", "verdict", "result", "final", "ratio"]].round(2).to_string(index=False))
