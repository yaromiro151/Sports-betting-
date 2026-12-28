"""Dec 28 review: overs with a cleared teammate (MISTAKES #80). Preflight's WAIT "if he returns, the minutes this over depends
on drop" reads ESPN's list, so it goes silent when the teammate is cleared and drops off it. Dec 15-27, every saved pregame NBA
board (data/priced_<date>.csv): overs on a team where a 20+ minute regular sat the last game (or more), had played one of the
team's last 10, and was back tonight, against all the others: over hit rate and DK's no-vig, by team-game bootstrap.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-28/returners.py"""
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.preflight import regular_minutes
from sportsedge.pricing import implied_prob

box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["_n"] = box.player.map(props._norm)
rows, back = [], []
for f in sorted(Path("data").glob("priced_2026-12-*.csv")):
    d = f.stem.split("_")[1]
    if len(d) != 10 or d < "2026-12-06":
        continue
    b = pd.read_csv(f)
    today, h = box[(box.game_date == d) & (box["min"] > 0)], box[box.game_date < d]
    fin = today.drop_duplicates("_n").set_index("_n")
    ret = {}
    for tm in today.team.unique():
        tb = h[h.team == tm]
        ds = sorted(tb.game_date.unique())
        for n in set(today[today.team == tm]._n):
            q = tb[(tb._n == n) & (tb["min"] > 0)]
            if len(q) and q.game_date.max() != ds[-1] and q.game_date.max() in ds[-10:] and regular_minutes(q) >= 20:
                ret.setdefault(tm, []).append(n)
                back.append((d, tm, q.player.iloc[-1], sum(x > q.game_date.max() for x in ds)))
    b["_n"] = b.player.map(props._norm)
    b = b[b._n.isin(fin.index) & b.over.notna() & b.under.notna() & b.stat.isin(["pts", "reb", "ast", "3pm"])]
    b["final"] = [float(fin.loc[n][s]) for n, s in zip(b._n, b.stat)]
    b["cl"] = d + " " + b.team
    b["ret"] = [any(x != n for x in ret.get(t, [])) for n, t in zip(b._n, b.team)]
    b["self"] = [n in ret.get(t, []) for n, t in zip(b._n, b.team)]
    rows.append(b.assign(day=d))
X = pd.concat(rows, ignore_index=True)
X = X[~X.self & (X.final != X.line)]
X["won"] = (X.final > X.line).astype(float)
X["dk"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(X.over, X.under)]
X["pr"] = [(o / 100 if o > 0 else 100 / -o) if w else -1.0 for o, w in zip(X.over, X.won)]
rng = np.random.default_rng(1228)
print("returners:", len(back), "in", len({x[:2] for x in back}), "team-games")
for lab, x in [("a teammate is back", X[X.ret]), ("  he missed 2+", None), ("nobody back", X[~X.ret])]:
    if x is None:
        two = {(d, t) for d, t, _, k in back if k >= 2}
        x = X[np.array([(d, t) in two for d, t in zip(X.day, X.team)]) & X.ret.to_numpy()]
    c = (x.won - x.dk).groupby(x.cl)
    s, n = c.sum().values, c.size().values
    ix = rng.integers(0, len(s), (5000, len(s)))
    lo, hi = np.percentile(s[ix].sum(1) / n[ix].sum(1), [2.5, 97.5])
    print(f"{lab}: {len(x)} props, {x.cl.nunique()} team-games, overs hit {x.won.mean():.3f}, DK {x.dk.mean():.3f}, "
          f"diff {(x.won - x.dk).mean():+.3f} (95% {lo:+.3f} to {hi:+.3f}), return {x.pr.mean():+.3f}")
