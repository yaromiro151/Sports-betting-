"""Dec 22 review: the NFL pregame model against DK, every dated saved board (data/nfl_priced_2026-*.csv, Nov 29 - Dec 21).
Two-sided yardage / volume props only (no TDs), one row per (player, stat, line, game): the last board of its date.
Graded against nflverse weekly (nflprops.load(2026)), matched on player, team and opponent. Brier of the model's over
probability vs DK no-vig, the best blend weight, and how the model's 10%+ leans did by side.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/nfl_calibration.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props, nflprops
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-22"
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "rec": "rec", "rec_yds": "rec_yds",
     "rush_att": "carries", "rush_yds": "rush_yds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
w = nflprops.load(2026)
w["k"] = w.player.map(key)
w = w.drop_duplicates(["k", "team", "opp", "week"]).set_index(["k", "team", "opp"]).sort_index()
rows = []
for f in sorted(Path("data").glob("nfl_priced_2026-*.csv")):
    d = re.search(r"(2026-\d\d-\d\d)", f.name).group(1)
    b = pd.read_csv(f)
    if not {"model_over", "over", "under", "team", "opp"} <= set(b.columns):
        continue
    rows.append(b[b.stat.isin(M) & b.over.notna() & b.under.notna()].assign(date=d, file=f.name, mt=f.stat().st_mtime))
B = pd.concat(rows, ignore_index=True).sort_values("mt")
B = B.drop_duplicates(["date", "player", "stat", "line", "team"], keep="last")
B["k"] = B.player.map(key)


def final(k, team, opp, stat):
    try:
        r = w.loc[(k, team, opp)]
    except KeyError:
        return np.nan
    r = r.iloc[-1] if isinstance(r, pd.DataFrame) else r
    return float(r[M[stat]])


B["final"] = [final(k, t, o, s) for k, t, o, s in zip(B.k, B.team, B.opp, B.stat)]
B = B[B.final.notna() & (B.final != B.line)].copy()
B["won"] = (B.final > B.line).astype(float)
B["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(B.over, B.under)]
B[["date", "file", "game", "player", "team", "opp", "stat", "line", "over", "under", "model_over", "dk", "final",
   "won"]].to_csv(f"{A}/nfl_calibration.csv", index=False)
print("props by date:", B.groupby("date").size().to_dict(), "total", len(B))


def show(x, lab):
    bm, bd = ((x.model_over - x.won) ** 2).mean(), ((x.dk - x.won) ** 2).mean()
    grid = [(k, ((k * x.model_over + (1 - k) * x.dk - x.won) ** 2).mean()) for k in np.arange(0, 1.001, 0.05)]
    best = min(grid, key=lambda t: t[1])
    w20 = dict((round(k, 2), b) for k, b in grid)[0.2]
    print(f"{lab}: n {len(x)}, Brier model {bm:.4f} DK {bd:.4f}, best weight {best[0]:.2f} ({best[1]:.4f}; 0.20 {w20:.4f})")


show(B, "all")
for d, x in B.groupby("date"):
    show(x, f"  {d}")
for s, x in B.groupby("stat"):
    show(x, f"  {s}")
B["lean"] = np.where(B.model_over > B.dk, "over", "under")
B["gap"] = (B.model_over - B.dk).abs()
for (ln, big), x in B.groupby(["lean", B.gap >= 0.10]):
    won = (x.won == 1) if ln == "over" else (x.won == 0)
    pr = np.where(won, [(o if ln == "over" else u) for o, u in zip(x.over, x.under)], np.nan)
    prof = [(-1.0 if not wn else (p / 100 if p > 0 else 100 / -p)) for wn, p in
            zip(won, [(o if ln == "over" else u) for o, u in zip(x.over, x.under)])]
    print(f"model leans {ln}, gap {'10%+' if big else '<10%'}: n {len(x)}, lean won {won.mean():.3f}, "
          f"model said {np.where(ln == 'over', x.model_over, 1 - x.model_over).mean():.3f}, "
          f"DK said {np.where(ln == 'over', x.dk, 1 - x.dk).mean():.3f}, ROI {np.mean(prof):+.3f}")

# Dec 22 review additions: Dec 21 alone (NE @ KC, the weather-home game) and all before it (the Dec 21 review's 2,491)
for lab, x in [("Nov 29 - Dec 20", B[B.date <= "2026-12-20"]), ("Dec 21", B[B.date == "2026-12-21"])]:
    show(x, lab)
q = B[B.stat.isin(["pass_att", "pass_cmp", "pass_yds"]) & (B.lean == "under") & (B.gap >= 0.10)]
for lab, y in [("all", q), ("Dec 21", q[q.date == "2026-12-21"])]:
    won = (y.won == 0)
    prof = [(-1.0 if not wn else (u / 100 if u > 0 else 100 / -u)) for wn, u in zip(won, y.under)]
    print(f"QB-stat 10%+ under leans ({lab}): n {len(y)}, won {won.mean():.3f}, ROI {np.mean(prof):+.3f}")
x = B[(B.date == "2026-12-21") & B.stat.isin(["pass_att", "pass_cmp", "pass_yds", "rec", "rec_yds"])]
print(f"Dec 21 passing + receiving overs: {int(x.won.sum())} of {len(x)}, DK {x.dk.mean():.3f}, model {x.model_over.mean():.3f}")
print(B[B.date == "2026-12-21"].groupby("stat").apply(lambda y: f"{int(y.won.sum())}/{len(y)} overs, model {y.model_over.mean():.2f}, DK {y.dk.mean():.2f}", include_groups=False).to_string())
