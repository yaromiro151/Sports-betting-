"""Dec 11 audit proposal: a position-level opponent points factor for bigs. Is "how much bigs score against team X"
stable? Split-half check on 2025-26: each opponent's ratio (bigs' actual points / their own per-minute rate x minutes)
in Oct-Jan 15 vs Jan 16-Apr 12, across 30 teams, next to the same split for all players' points (what the model's
team factor uses). Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import props as P  # noqa: E402

b = P.load_boxscores(2026)
b = b[(b["min"] > 0) & (b.game_date <= "2026-04-12") & ~b.opp.isin(["STARS", "STRIPES", "WORLD"])
      & ~b.team.isin(["STARS", "STRIPES", "WORLD"])].copy()
tot = b.groupby("pid")[["min", "pts", "reb"]].sum()
gp = b.groupby("pid").size()
rate = (tot.pts / tot["min"]).rename("rate")
r36 = (tot.reb / tot["min"] * 36).rename("r36")
avgmin = (tot["min"] / gp).rename("avgmin")
b = b.join(rate, on="pid").join(r36, on="pid").join(avgmin, on="pid")
b["exp"] = b.rate * b["min"]
b["half"] = np.where(b.game_date <= "2026-01-15", "H1", "H2")


def split(df):
    g = df.groupby(["opp", "half"]).apply(lambda x: x.pts.sum() / x.exp.sum(), include_groups=False).unstack()
    n = df.groupby(["opp", "half"]).size().unstack()
    return g, n


for lab, m in [("bigs (10+ reb/36, 15+ min)", (b.r36 >= 10) & (b.avgmin >= 15)),
               ("everyone (15+ min)", b.avgmin >= 15)]:
    g, n = split(b[m])
    print(f"{lab}: games per opponent-half ~{int(n.values.mean())}; spread of opp ratios H1 sd {g.H1.std():.3f}, "
          f"H2 sd {g.H2.std():.3f}; split-half correlation {g.H1.corr(g.H2):.2f}")
big, _ = split(b[(b.r36 >= 10) & (b.avgmin >= 15)])
allp, _ = split(b[b.avgmin >= 15])
rel = (big.H1 / allp.H1).rename("rel_H1").to_frame().join((big.H2 / allp.H2).rename("rel_H2"))
print(f"bigs relative to everyone (the extra a position factor would add): split-half corr "
      f"{rel.rel_H1.corr(rel.rel_H2):.2f}, sd H1 {rel.rel_H1.std():.3f}")
