"""Does the pregame rule BLOCK (mostly N1 "low volume") tell good NFL halftime overs from bad ones? Join each
halftime line to the pregame board's rule_ok for the same player and stat (latest board of the day), then compare
10%+ model-edge overs. Run after nfl_live_grade.py: python history/analysis/review-2026-12-14/nfl_live_pregame_rule.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from sportsedge.props import _norm

S = pd.read_csv("history/analysis/review-2026-12-14/nfl_live_sides.csv")
S = S[S.side == "over"].copy()
boards = {"2026-11-29": ["nfl_priced_2026-11-29_am.csv", "nfl_priced_2026-11-29_noon.csv", "nfl_priced_2026-11-29_4pm.csv",
                         "nfl_priced_2026-11-29_snf.csv"],
          "2026-12-03": ["nfl_priced_2026-12-03_tnf.csv", "nfl_priced_2026-12-03_tnf_pm.csv"],
          "2026-12-10": ["nfl_priced_2026-12-10.csv", "nfl_priced_2026-12-10_minne.csv"],
          "2026-12-13": ["nfl_priced_2026-12-13.csv", "nfl_priced_2026-12-13-snf.csv"]}
rule = {}
for d, fs in boards.items():
    for f in fs:
        b = pd.read_csv(Path("data") / f)
        for r in b.itertuples(index=False):
            rule[(d, _norm(r.player), r.stat)] = (bool(r.rule_ok), str(r.note))
S["rule_ok"] = [rule.get((d, _norm(p), s), (np.nan, ""))[0] for d, p, s in zip(S.date, S.player, S.stat)]
S["note"] = [rule.get((d, _norm(p), s), (np.nan, ""))[1] for d, p, s in zip(S.date, S.player, S.stat)]
f = lambda g: pd.Series({"n": len(g), "model": g.p_model.mean(), "dk": g.p_dk.mean(), "hit": g.won.mean(), "roi": g.u.mean()})
x = S[S.edge >= 0.10]
print("10%+ edge halftime overs by the pregame rule (nan = not on the pregame board)")
print(x.groupby(x.rule_ok.astype(str)).apply(f, include_groups=False).round(3).to_string())
print("\nall halftime overs (any edge) by the pregame rule")
print(S.groupby(S.rule_ok.astype(str)).apply(f, include_groups=False).round(3).to_string())
print("\n10%+ overs with 'low volume' in the note:")
print(f(x[x.note.str.contains("low volume")]).round(3).to_dict())
