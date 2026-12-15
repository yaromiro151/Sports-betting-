"""MNF PIT @ JAX halftime board (Dec 14, 3:13 of the 2nd): every line graded. Realistic chance (`real_over`, the
staking.shrunk blend shown since Dec 14) vs the raw live model vs DK no-vig. Run from the repo root (needs ESPN)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import tracker  # noqa: E402
from sportsedge.props import _norm  # noqa: E402
from sportsedge.pricing import implied_prob, decimal  # noqa: E402
F = tracker._nfl_finals("2026-12-14")
d = pd.read_csv(ROOT / "data/nfl_live_2026-12-14_mnfhalf.csv")
d["final"] = [F.get((_norm(p), s), np.nan) for p, s in zip(d.player, d.stat)]
d = d[d.final.notna() & d.under.notna() & (d.stat != "anytime_td")].copy()
d["y"] = (d.final > d.line).astype(int)
io, iu = np.array([implied_prob(x) for x in d.over]), np.array([implied_prob(x) for x in d.under])
d["dk_over"] = io / (io + iu)
d["ret_over"] = np.where(d.y == 1, [decimal(x) - 1 for x in d.over], -1.0)
d.to_csv(Path(__file__).resolve().parent / "mnf_graded.csv", index=False)
G = d[~d.stale]
b = lambda p: float(((p - G.y) ** 2).mean())
print(f"lines {len(d)}, non-stale {len(G)}: hit {G.y.mean():.0%}, model {G.model_over.mean():.0%}, real "
      f"{G.real_over.mean():.0%}, DK {G.dk_over.mean():.0%}")
print(f"Brier model {b(G.model_over):.4f} real {b(G.real_over):.4f} DK {b(G.dk_over):.4f}")
e = G[G.edge_over >= 0.10]
print(f"10%+ raw over edges: {len(e)}, won {int(e.y.sum())}, model {e.model_over.mean():.0%}, real {e.real_over.mean():.0%}, "
      f"DK {e.dk_over.mean():.0%}, roi {e.ret_over.mean():+.1%}")
eu = G[G.edge_under >= 0.10]
print(f"10%+ raw under edges: {len(eu)}, won {int((1 - eu.y).sum())}")
pd.set_option("display.width", 250)
print(d[["player", "team", "stat", "line", "over", "under", "now", "need", "model_over", "real_over", "dk_over", "edge_over",
         "stale", "qb_change", "final", "y"]].round(3).to_string())
