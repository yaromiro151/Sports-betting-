"""Every graded NBA pregame pick (placed or dropped) by the preflight flags it carried in the morning re-run
(history/preflight/<date>-rerun.csv; the day's record when there is no re-run). Which WARNs lose?
Run from the repo root: python history/analysis/review-2026-12-13/warn_record.py"""
import re
from pathlib import Path
import numpy as np, pandas as pd
import sys
sys.path.insert(0, ".")
from sportsedge.props import _norm

P = pd.read_csv("history/prop_picks.csv")
P = P[(P.sport == "nba") & (P.kind != "live") & P.result.isin(["W", "L"])].copy()
P["placed"] = P.placed.astype(str) != "False"
recs = []
for d in sorted(P.date.unique()):
    f = Path(f"history/preflight/{d}-rerun.csv")
    if not f.exists():
        f = Path(f"history/preflight/{d}.csv")
    if not f.exists():
        continue
    r = pd.read_csv(f)
    recs.append(r.assign(date=d))
R = pd.concat(recs, ignore_index=True)
R = R[R.sport == "nba"]
R["_n"] = R.player.map(_norm); P["_n"] = P.player.map(_norm)
M = P.merge(R[["date", "_n", "stat", "side", "line", "verdict", "reasons"]], on=["date", "_n", "stat", "side", "line"],
            how="inner").drop_duplicates(["date", "_n", "stat", "side", "line", "kind"])
M = M.drop_duplicates(["date", "_n", "stat", "side", "line"])        # card legs repeat singles: one row per pick
KEYS = {"raw edge": r"raw edge (\d+)%", "fresh absence": "fresh absence", "line vs season": r"line [\d.]+ vs season",
        "cold run": "cold run", "edge from the last 5": "edge from the last 5", "hot run": "edge from a hot run",
        "new starter": "new starter", "replacement starter": "replacement starter", "role changed": "role changed",
        "market check": "market check", "not a star / role player": "not a star|role player"}
print("graded NBA pregame picks matched to a preflight record:", len(M), "dates", M.date.min(), "-", M.date.max())
rows = []
for k, pat in KEYS.items():
    m = M.reasons.str.contains(pat, regex=True)
    g = M[m]
    rows.append(dict(flag=k, n=len(g), W=int((g.result == "W").sum()), L=int((g.result == "L").sum()),
                     units=round(g.profit.sum(), 2), unders=int((g.side == "under").sum())))
print(pd.DataFrame(rows).to_string(index=False))
M["raw"] = M.reasons.str.extract(r"raw edge (\d+)%")[0].astype(float)
M["raw_b"] = pd.cut(M.raw.fillna(0), [-1, 0, 19.5, 24.5, 100], labels=["none (<15%)", "15-19%", "20-24%", "25%+"])
print("\nunders by the raw-edge WARN size")
u = M[M.side == "under"]
print(u.groupby("raw_b", observed=True).apply(lambda g: pd.Series({"n": len(g), "W": (g.result == "W").sum(),
      "units": round(g.profit.sum(), 2), "placed": g.placed.sum()}), include_groups=False).to_string())
print("\nverdict x result (unders)")
print(pd.crosstab(u.verdict, u.result))
print("\nWARN-flagged unders that lost, Dec 12:")
print(M[(M.date == "2026-12-12") & (M.verdict == "WARN") & (M.result == "L")][["player", "stat", "line", "placed",
      "reasons"]].to_string())

print("\nunders with a raw-edge WARN of 20%+ (placed and dropped)")
print(u[u.raw >= 20][["date", "player", "stat", "line", "price", "placed", "result", "raw"]].to_string(index=False))
print("\n'line vs season' WARN picks")
print(M[M.reasons.str.contains(r"line [\d.]+ vs season avg [\d.]+: check role", regex=True)][
    ["date", "player", "stat", "side", "line", "placed", "result"]].to_string(index=False))
