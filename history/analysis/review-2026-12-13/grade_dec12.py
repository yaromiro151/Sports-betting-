"""Dec 12: grade all eight late-2nd-quarter snapshots against the final box (live calibration drift, the halftime
playbook, the lead groups, heavy prices). The halftime minutes blend was on for every snapshot (18-26 min played).

Run from the repo root:  python history/analysis/review-2026-12-13/grade_dec12.py
Writes history/analysis/review-2026-12-13/dec12_graded.csv
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV, props as P                     # noqa: E402
from sportsedge.pricing import implied_prob, decimal               # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 40)
OUT = Path(__file__).resolve().parent
SNAPS = sorted((ROOT / "data").glob("nba_live_2026-12-12_*.csv"))

box = P.load_boxscores(2027)
box["_n"] = box.player.map(P._norm)
tonight = box[box.game_date == "2026-12-12"].set_index("_n")
CLK = re.compile(r"\((?:(\d+):(\d+)|([\d.]+)) - 2nd")

frames = []
for f in SNAPS:
    d = pd.read_csv(f)
    m = CLK.search(d.game.iloc[0])
    left = int(m.group(1)) + int(m.group(2)) / 60 if m.group(1) else float(m.group(3)) / 60
    d["played"] = 24 - left
    d["snap"] = f.stem.replace("nba_live_2026-12-12_", "")
    pb = LV.halftime_playbook(d)
    pb["snap"] = d.snap.iloc[0]; pb["played"] = d.played.iloc[0]
    frames.append(pb)
L = pd.concat(frames, ignore_index=True)
L["pn"] = L.player.map(P._norm)
L["final"] = [tonight.loc[n, s] if n in tonight.index else np.nan for n, s in zip(L.pn, L.stat)]
L["final_min"] = [tonight.loc[n, "min"] if n in tonight.index else np.nan for n in L.pn]
missing = L[L.final.isna()]
print("unmatched rows:", len(missing), missing.player.unique())
L = L[L.final.notna()].copy()
L["over_win"] = (L.final > L.line).astype(int)
L["under_win"] = (L.final < L.line).astype(int)
L["ret_over"] = np.where(L.over_win == 1, [decimal(p) - 1 for p in L.over], -1.0)
L["ret_under"] = np.where(L.under_win == 1, [decimal(p) - 1 if pd.notna(p) else np.nan for p in L.under], -1.0)
L["imp_over"] = [implied_prob(p) for p in L.over]
L["imp_under"] = [implied_prob(p) if pd.notna(p) else np.nan for p in L.under]
L["fair_over"] = L.imp_over / (L.imp_over + L.imp_under)
L["actual_left"] = L.final - L.now
L["mins_actual_left"] = L.final_min - L.mins
L["lead_group"] = np.where(L.team_lead >= 6, "up 6+", np.where(L.team_lead <= -6, "down 6+", "within 5"))
L["other_ok"] = [not [w for w in LV.halftime_why(r, LV.LIVE_MIN_EDGE) if not w.startswith(("team up", "team down"))]
                 for _, r in L.iterrows()]
L.to_csv(OUT / "dec12_graded.csv", index=False)

G = L[~L.stale]
print(f"\nlines {len(L)}, non-stale {len(G)}, games {L.snap.nunique()}")
print("\n== per snapshot (non-stale)")
for s, g in G.groupby("snap"):
    pb = g[g.ht_ok]
    print(f"{s:9s} {g.game.iloc[0][:40]:40s} n={len(g):2d} overs hit {g.over_win.mean():.0%} over ROI "
          f"{g.ret_over.mean():+.1%} under ROI {g.ret_under.mean():+.1%} | playbook {len(pb)}: "
          f"{int(pb.over_win.sum())}-{len(pb) - int(pb.over_win.sum())} {pb.ret_over.sum():+.2f}u")
print(f"ALL overs hit {G.over_win.mean():.1%} ROI {G.ret_over.mean():+.1%} ; unders ROI {G.ret_under.mean():+.1%}")
pb = G[G.ht_ok]
print(f"PLAYBOOK (10% edge): {len(pb)} lines, {int(pb.over_win.sum())}-{len(pb)-int(pb.over_win.sum())}, "
      f"ROI {pb.ret_over.mean():+.1%}, units {pb.ret_over.sum():+.2f}")
print(pb[["snap", "player", "stat", "line", "over", "now", "need", "exp_left", "model_over", "edge_over", "team_lead",
          "final", "over_win"]].to_string())

print("\n== Brier on the over (non-stale): live model vs DK no-vig")
b = lambda p, g: ((p - g.over_win) ** 2).mean()
for s, g in G.groupby("snap"):
    print(f"  {s:9s} model {b(g.model_over, g):.4f}  DK {b(g.fair_over, g):.4f}  n={len(g)}")
print(f"  ALL      model {b(G.model_over, G):.4f}  DK {b(G.fair_over, G):.4f}  n={len(G)}")
print("  claimed vs happened: model mean", round(G.model_over.mean(), 3), "DK fair mean", round(G.fair_over.mean(), 3),
      "actual", round(G.over_win.mean(), 3))

print("\n== Drift: actual rest of game / projected (exp_left), by stat, non-stale, one row per player-stat")
D = G.drop_duplicates(["snap", "pn", "stat"])
t = D.groupby("stat").apply(lambda x: pd.Series({"n": len(x), "actual": x.actual_left.sum(), "proj": x.exp_left.sum()}),
                            include_groups=False)
t["ratio"] = (t.actual / t.proj).round(3); print(t.round(1))
print("by snapshot, points:")
for s, g in D[D.stat == "pts"].groupby("snap"):
    print(f"  {s:9s} pts {g.actual_left.sum():.0f}/{g.exp_left.sum():.1f} = {g.actual_left.sum() / g.exp_left.sum():.2f}")

print("\n== Minutes left, one row per player per snapshot")
M = L.drop_duplicates(["snap", "pn"]).copy()
M["err"] = M.mins_actual_left - M.mins_left
for st, g in M.groupby("starter"):
    print(f"  {'starters' if st == 1 else 'bench'} n={len(g)} bias {g.err.mean():+.2f} MAE {g.err.abs().mean():.2f} "
          f"ratio {g.mins_actual_left.sum() / g.mins_left.sum():.3f}")
print("  foul trouble (3+ pf):")
print(M[M.pf >= 3][["snap", "player", "starter", "pf", "mins", "mins_left", "final_min", "mins_actual_left", "err"]]
      .to_string())
print("  biggest misses:")
print(M.reindex(M.err.abs().sort_values(ascending=False).index)[["snap", "player", "team", "starter", "pf", "mins",
      "mins_left", "mins_actual_left", "err", "team_lead"]].head(12).to_string())

print("\n== Lead groups (overs, non-stale): all / inside the other filters at 10%")
for lg, g in G.groupby("lead_group"):
    i = g[g.other_ok]
    print(f"  {lg:8s} all {len(g)}: {g.over_win.mean():.0%} {g.ret_over.mean():+.1%} | inside+10%: {len(i)} "
          f"{int(i.over_win.sum())}-{len(i) - int(i.over_win.sum())} {i.ret_over.mean() if len(i) else np.nan:+.1%}")

print("\n== Heavy prices (over -250 or shorter), non-stale")
H = G[G.over <= -250]
print(f"  n={len(H)} hit {H.over_win.mean():.0%} DK fair {H.fair_over.mean():.0%} model {H.model_over.mean():.0%}")
print(H[["snap", "player", "stat", "line", "over", "now", "need", "pf", "model_over", "fair_over", "final", "over_win"]]
      .to_string())
