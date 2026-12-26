"""Dec 26 review: the NFL pregame model against DK, every dated saved board (data/nfl_priced_2026-*.csv, Nov 29 - Dec 25).
Same method and code as history/analysis/review-2026-12-25/nfl_calibration.py, itself the Dec 22 method (two-sided yardage / volume props, no TDs, one row
per (date, player, stat, line, team): the last board of its date; graded against nflverse weekly, matched on player,
team and opponent), with two changes:
- "last board of its date" is by file name, not file time: the repo moved to a new container on Dec 24 and every
  checkout has fresh mtimes. A `-pretip` board ranks after the plain board of its date; other suffixes (`_minne`,
  `-snf`) are other games. The script prints the Nov 29 - Dec 21 count to show it reproduces the Dec 22 review's 2,532.
- when a player has two games against the same opponent (a division rematch), the board's week picks the game
  (store.load_games); the Dec 22 script took the latest.
- eight early boards (Nov 29 - Dec 6: `_am`, `_noon`, `_4pm`, `_snf`, `_mnf`, `_tnf`, `_tnf_pm`, `_1pm`) were untracked on
  Dec 11 (bf1329c, "kept locally") and did not survive the container move (MISTAKES #75). They are tracked again
  (restored from git history byte for byte), and boards of one date are ranked in time order by suffix (am, noon / 1pm,
  4pm, snf; tnf, tnf_pm; pretip last).
Brier of the model's over probability vs DK no-vig, the best blend weight (0.00-1.00 by 0.05), and Dec 25 alone (by game too).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/nfl_calibration.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props, nflprops, store
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-26"
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "rec": "rec", "rec_yds": "rec_yds",
     "rush_att": "carries", "rush_yds": "rush_yds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
w = nflprops.load(2026)
w["k"] = w.player.map(key)
w = w.drop_duplicates(["k", "team", "opp", "week"]).set_index(["k", "team", "opp"]).sort_index()
g = store.load_games("nfl")
g = g[g.game_id.astype(str).str.startswith("2026_")].copy()
g["d"] = g.game_date.astype(str).str[:10]
g["week"] = g.game_id.str.split("_").str[1].astype(int)
WEEK = {}
for r in g.itertuples():
    a, h = r.game_id.split("_")[2:4]
    WEEK[(r.d, a)] = WEEK[(r.d, h)] = r.week


SUF = {"_am": 0, "_tnf": 0, "_mnf": 0, "": 1, "_1pm": 1, "_noon": 1, "_tnf_pm": 2, "_4pm": 2, "_snf": 3, "-snf": 3,
       "_minne": 1, "-pretip": 9}


def order(name):
    d = re.search(r"(2026-\d\d-\d\d)", name).group(1)
    suf = name.split(d)[1].replace(".csv", "")
    return (d, SUF.get(suf, 5), name)


src = {f.name: (lambda f=f: pd.read_csv(f)) for f in Path("data").glob("nfl_priced_2026-*.csv")}
rows = []
for i, name in enumerate(sorted(src, key=order)):
    d = re.search(r"(2026-\d\d-\d\d)", name).group(1)
    b = src[name]()
    if not {"model_over", "over", "under", "team", "opp"} <= set(b.columns):
        print("skipped (no model / two-sided columns):", name)
        continue
    rows.append(b[b.stat.isin(M) & b.over.notna() & b.under.notna()].assign(date=d, file=name, rank=i))
B = pd.concat(rows, ignore_index=True).sort_values("rank", kind="stable")
B = B.drop_duplicates(["date", "player", "stat", "line", "team"], keep="last")
B["k"] = B.player.map(key)


def final(k, team, opp, d, stat):
    try:
        r = w.loc[(k, team, opp)]
    except KeyError:
        return np.nan
    if isinstance(r, pd.DataFrame):      # a rematch: take the game of the board's week, else the latest (Dec 22 rule)
        wk = WEEK.get((d, team))
        r = r[r.week == wk].iloc[0] if wk is not None and (r.week == wk).any() else r.iloc[-1]
    return float(r[M[stat]])


B["final"] = [final(k, t, o, d, s) for k, t, o, d, s in zip(B.k, B.team, B.opp, B.date, B.stat)]
B = B[B.final.notna() & (B.final != B.line)].copy()
B["won"] = (B.final > B.line).astype(float)
B["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(B.over, B.under)]
B[["date", "file", "game", "player", "team", "opp", "stat", "line", "over", "under", "model_over", "dk", "final",
   "won"]].to_csv(f"{A}/nfl_calibration.csv", index=False)
print("props by date:", B.groupby("date").size().to_dict(), "total", len(B))
print("Nov 29 - Dec 21 (the Dec 22 review had 2,532):", int((B.date <= "2026-12-21").sum()))


def show(x, lab):
    bm, bd = ((x.model_over - x.won) ** 2).mean(), ((x.dk - x.won) ** 2).mean()
    grid = [(round(k, 2), ((k * x.model_over + (1 - k) * x.dk - x.won) ** 2).mean()) for k in np.arange(0, 1.001, 0.05)]
    best = min(grid, key=lambda t: t[1])
    gd = dict(grid)
    print(f"{lab}: n {len(x)}, Brier model {bm:.4f} DK {bd:.4f}, best weight {best[0]:.2f} ({best[1]:.5f}; "
          f"0.00 {gd[0.0]:.5f}, 0.10 {gd[0.1]:.5f}, 0.20 {gd[0.2]:.5f})")


show(B, "all")
show(B[B.date <= "2026-12-21"], "Nov 29 - Dec 21")
for d, x in B.groupby("date"):
    show(x, f"  {d}")
d24 = B[B.date == "2026-12-25"]
for s, x in d24.groupby("stat"):
    show(x, f"  Dec 25 {s}")
B["lean"] = np.where(B.model_over > B.dk, "over", "under")
B["gap"] = (B.model_over - B.dk).abs()
for lab, X in [("all", B), ("Dec 25", d24.assign(lean=np.where(d24.model_over > d24.dk, "over", "under"),
                                                  gap=(d24.model_over - d24.dk).abs()))]:
    for (ln, big), x in X.groupby(["lean", X.gap >= 0.10]):
        won = (x.won == 1) if ln == "over" else (x.won == 0)
        prof = [(-1.0 if not wn else (p / 100 if p > 0 else 100 / -p)) for wn, p in
                zip(won, [(o if ln == "over" else u) for o, u in zip(x.over, x.under)])]
        print(f"{lab}: model leans {ln}, gap {'10%+' if big else '<10%'}: n {len(x)}, lean won {won.mean():.3f}, "
              f"ROI {np.mean(prof):+.3f}")
# by-slate bootstrap of the best weight
rng = np.random.default_rng(1226)
dates = B.date.unique()
grid = np.arange(0, 1.001, 0.05)
best = []
for _ in range(2000):
    s = pd.concat([B[B.date == d] for d in rng.choice(dates, len(dates))])
    best.append(grid[np.argmin([((k * s.model_over + (1 - k) * s.dk - s.won) ** 2).mean() for k in grid])])
print(f"by-slate bootstrap ({len(dates)} slates, 2000 draws): best weight 95% {np.percentile(best, 2.5):.2f}-"
      f"{np.percentile(best, 97.5):.2f}; share at 0.00: {np.mean(np.array(best) == 0):.2f}")
for gm, x in d24.groupby("game"):
    show(x, f"  Dec 25 {gm}")
show(B[B.date <= "2026-12-24"], "Nov 29 - Dec 24 (the Dec 25 review had 2,593)")
