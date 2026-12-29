"""Dec 29 review: does the hot-run WARN say anything once the price is DK's? White's over carried it (last 5 at 1.21x the
season). Every NBA over on the first midday DK board of each day (history/consensus, Dec 4-28, points / rebounds / assists /
threes, 10+ games before that day), by last-5 average / season average (all games before that day). Hit rate against DK's
no-vig price, and the return at DK's over price. Intervals: bootstrap over games (4,000).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-29/hot_run_market.py"""
import glob
import os
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

N = props._norm
rng = np.random.default_rng(29)
box = props.load_boxscores(2027)
box = box[box["min"] > 0].assign(game_date=box.game_date.astype(str), k=box.player.map(N)).sort_values("game_date")
H = {k: g for k, g in box.groupby("k")}
seen, rows = set(), []
for f in sorted(glob.glob("history/consensus/nba_*.csv")):
    ts = pd.Timestamp(pd.to_datetime(os.path.basename(f)[4:-4].replace("_", "T"), format="%Y-%m-%dT%H%M"), tz="UTC")
    if not 16 <= ts.hour + ts.minute / 60 <= 19.5:
        continue
    d = pd.read_csv(f)
    st = pd.to_datetime(d.commence, utc=True)
    d = d[st > ts].assign(day=st.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    for r in d[d.over.notna() & d.under.notna()].itertuples():
        k = (r.day, N(r.player), r.stat)
        h = H.get(k[1])
        if k in seen or h is None or r.stat not in ("pts", "reb", "ast", "3pm") or r.day != ts.strftime("%Y-%m-%d"):
            continue
        p, t = h[h.game_date < r.day], h[h.game_date == r.day]
        if len(p) < 10 or t.empty or p[r.stat].mean() <= 0:
            continue
        seen.add(k)
        o, u = implied_prob(r.over), implied_prob(r.under)
        won = float(t.iloc[0][r.stat]) > r.line
        rows.append(dict(day=r.day, game=r.game, player=r.player, stat=r.stat, ratio=p[r.stat].tail(5).mean() / p[r.stat].mean(),
                         dk=o / (o + u), won=won, ret=(1 / o - 1) if won else -1.0))
R = pd.DataFrame(rows)
print("overs:", len(R), "days", R.day.nunique(), R.day.min(), "to", R.day.max())
R["b"] = pd.cut(R.ratio, [0, .8, .95, 1.05, 1.15, 1.35, 99], labels=["<0.80", "0.80-0.95", "0.95-1.05", "1.05-1.15", "1.15-1.35", "1.35+"])


def show(lab, x):
    x = x.assign(gap=x.won - x.dk)
    g = x.groupby(["day", "game"])[["gap", "ret"]].sum().to_numpy()
    n = x.groupby(["day", "game"]).size().to_numpy()
    i = rng.integers(0, len(g), (4000, len(g)))
    a, b = np.percentile(g[i, 0].sum(1) / n[i].sum(1), [2.5, 97.5])
    print(f"{lab:22s} n {len(x):5d}  hit {x.won.mean():.3f}  DK no-vig {x.dk.mean():.3f}  gap {x.gap.mean():+.3f} (95% {a:+.3f} to {b:+.3f})  return {x.ret.mean():+.1%}")


for b, x in R.groupby("b", observed=True):
    show(str(b), x)
print("points only:")
for b, x in R[R.stat == "pts"].groupby("b", observed=True):
    show("  " + str(b), x)
