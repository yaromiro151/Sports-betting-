"""Dec 14 NBA halftime board: calibration drift, the playbook, the lead groups, minutes, and how the logged and dropped
candidates did. Run grade_dec14.py first. Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 40)
L = pd.read_csv(Path(__file__).resolve().parent / "dec14_graded.csv")
G = L[~L.stale]
b = lambda p, g: ((p - g.over_win) ** 2).mean()
print(f"lines {len(L)}, non-stale {len(G)}, snapshots {L.snap.nunique()}")
print(f"Brier model {b(G.model_over, G):.4f} DK {b(G.fair_over, G):.4f}; claimed model {G.model_over.mean():.3f} DK "
      f"{G.fair_over.mean():.3f} actual {G.over_win.mean():.3f}")
for s, g in G.groupby("snap"):
    print(f"  {s:5s} n={len(g):2d} model {b(g.model_over, g):.4f} DK {b(g.fair_over, g):.4f} lead {g.team_lead.abs().max():.0f}")
e = G[G.edge_over >= 0.10]
print(f"10%+ overs: {len(e)} won {int(e.over_win.sum())} hit {e.over_win.mean():.1%} model {e.model_over.mean():.1%} "
      f"DK {e.fair_over.mean():.1%} roi {e.ret_over.mean():+.1%}")
G = G.assign(grp=np.where(G.team_lead >= 15, "up 15+", np.where(G.team_lead >= 6, "up 6-14",
              np.where(G.team_lead <= -6, "down 6+", "within 5"))))
print("10%+ overs by lead group:")
print(G[G.edge_over >= 0.10].groupby("grp").apply(lambda g: pd.Series({"n": len(g), "won": g.over_win.sum(),
      "roi": round(g.ret_over.mean(), 3)}), include_groups=False).to_string())
pb = G[G.ht_ok]
print(f"playbook: {len(pb)} lines {int(pb.over_win.sum())}-{len(pb) - int(pb.over_win.sum())} roi {pb.ret_over.mean():+.1%}")
print(pb[["snap", "player", "stat", "line", "over", "under", "need", "edge_over", "fair_over", "final", "over_win"]].to_string())
an = G[G.anyway]
print(f"props anyway (lead-only fails, 10%): {len(an)} {int(an.over_win.sum())}-{len(an) - int(an.over_win.sum())} "
      f"roi {an.ret_over.mean():+.1%}")
print("live unders, 10%+ under edge:")
u = G[G.edge_under >= 0.10]
print(f"  {len(u)} won {int(u.under_win.sum())} roi {u.ret_under.mean():+.1%}")
D = G.drop_duplicates(["snap", "pn", "stat"])
t = D.groupby("stat").apply(lambda x: pd.Series({"n": len(x), "ratio": x.actual_left.sum() / x.exp_left.sum()}),
                            include_groups=False)
print("rest of game / projection:"); print(t.round(3).to_string())
M = L.drop_duplicates(["snap", "pn"]).copy()
M["err"] = M.mins_actual_left - M.mins_left
for st, g in M.groupby("starter"):
    print(f"  minutes {'starters' if st == 1 else 'bench'} n={len(g)} bias {g.err.mean():+.2f} MAE {g.err.abs().mean():.2f}")
print(M.reindex(M.err.abs().sort_values(ascending=False).index)[["snap", "player", "team", "starter", "pf", "mins",
      "mins_left", "mins_actual_left", "err", "team_lead"]].head(10).to_string())
