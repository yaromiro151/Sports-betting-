"""Run the live gate (preflight.run with --live) the next morning on the 20 Dec 13 NFL live picks, one window at a
time, on the snapshot each was priced from. Hindsight caveat: the injury report and the pregame board reads are
today's. Output stays here (NOT history/preflight/<date>-live-*.csv), so the picks still read as ungated.
Run from the repo root: python history/analysis/review-2026-12-14/retro_gate.py"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, ".")
from sportsedge import preflight

OUT = Path("history/analysis/review-2026-12-14")
P = pd.read_csv("history/prop_picks.csv")
L = P[(P.date == "2026-12-13") & (P.sport == "nfl") & (P.kind == "live")].copy()
L["tag"] = ["half1" if t < "2026-12-13T20" else ("half4b" if t < "2026-12-14" else "halfsnf3") for t in L.logged_at]
res = []
for tag, g in L.groupby("tag"):
    f = OUT / f"retro_picks_{tag}.csv"
    g[["sport", "game", "player", "stat", "side", "line"]].to_csv(f, index=False)
    r = preflight.run("2026-12-13", extra_csv=str(f), live_csv=f"data/nfl_live_2026-12-13_{tag}.csv")
    r = r[r.source == "extra"].assign(tag=tag)
    res.append(r)
    f.unlink()
R = pd.concat(res, ignore_index=True)
R = R.merge(L[["player", "stat", "line", "result", "final", "price", "profit"]], on=["player", "stat", "line"], how="left")
R.to_csv(OUT / "retro_gate_2026-12-13.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 200)
for r in R.itertuples(index=False):
    print(f"{r.tag:9} {r.player:20} {r.stat:8} {r.side:5} {r.line:6} {r.result:4} {r.verdict:5} | {r.reasons}")
print(R.groupby("verdict").apply(lambda g: f"{(g.result == 'W').sum()}-{(g.result == 'L').sum()} ({g.profit.sum():+.2f}u)",
      include_groups=False))
