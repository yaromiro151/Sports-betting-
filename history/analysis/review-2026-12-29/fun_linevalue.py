"""Dec 29 review: does fun mode's edge survive to the close? Every saved NBA consensus day (Dec 4-28): fun mode's own rule
(funmode.candidates) on the day's midday snapshot (first one at 16:00-19:30Z), then the fair price computed the same way
at the last snapshot before that game's tip, 2+ hours later, at the same line, minus the break-even of the price taken.
Results graded at the midday price. Baseline: every side at -150 to +130 on the same snapshots. No odds credits.
Intervals: bootstrap over games (4,000).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-29/fun_linevalue.py"""
import glob
import os
import numpy as np
import pandas as pd
from sportsedge import funmode, props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-29"
N = props._norm
rng = np.random.default_rng(29)
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
BX = {(d, N(p)): r for d, p, r in zip(box.game_date, box.player, box.to_dict("records"))}
fr = []
for f in sorted(glob.glob("history/consensus/nba_*.csv")):
    s = os.path.basename(f)[4:-4].replace("_", "T")
    d = pd.read_csv(f)
    d["ts"] = pd.Timestamp(pd.to_datetime(s, format="%Y-%m-%dT%H%M"), tz="UTC")
    fr.append(d)
C = pd.concat(fr, ignore_index=True)
C["start"] = pd.to_datetime(C.commence, utc=True)
C = C[C.ts < C.start]
C["day"] = C.start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def fair_of(r, side):
    b = r.cons_over if (r.n_books or 0) >= 3 else np.nan
    v = [x if side == "over" else 1 - x for x in (r.sharp_over, b) if pd.notna(x)]
    return np.mean(v) if v else np.nan


rows = []
for day, x in C.groupby("day"):
    mid = [t for t in sorted(x.ts.unique()) if 16 <= t.hour + t.minute / 60 <= 19.5 and t.strftime("%Y-%m-%d") == day]
    if not mid:
        continue
    m = x[x.ts == mid[0]]
    c = funmode.candidates(m)
    qual = {(N(r.player), r.stat, r.side, r.line): i for i, r in enumerate(c.itertuples())} if len(c) else {}
    late = x[x.ts >= mid[0] + pd.Timedelta(hours=2)].sort_values("ts").drop_duplicates(["event_id", "player", "stat", "line"], keep="last")
    L = {(N(r.player), r.stat, r.line): r for r in late.itertuples()}
    for r in m[m.over.notna() & m.under.notna()].itertuples():
        for side in ("over", "under"):
            p = getattr(r, side)
            if not funmode.PRICE_LO <= p <= funmode.PRICE_HI or not np.isfinite(f0 := fair_of(r, side)):
                continue
            z = L.get((N(r.player), r.stat, r.line))
            b = BX.get((day, N(r.player)))
            won = np.nan if b is None or not b["min"] else float((b[r.stat] > r.line) == (side == "over"))
            f1 = fair_of(z, side) if z is not None else np.nan
            k = qual.get((N(r.player), r.stat, side, r.line))
            be = implied_prob(p)
            dk1 = np.nan
            if z is not None and pd.notna(z.over) and pd.notna(z.under):
                po, pu = implied_prob(z.over), implied_prob(z.under)
                dk1 = (po if side == "over" else pu) / (po + pu) - be
            rows.append(dict(day=day, game=r.game, player=r.player, stat=r.stat, side=side, line=r.line, price=p, rank=k,
                             edge0=f0 - be, edge1=f1 - be, dk1=dk1, won=won,
                             ret=np.nan if won != won else (p / 100 if p > 0 else 100 / -p) if won else -1.0))
R = pd.DataFrame(rows)
R[R["rank"].notna()].round(4).to_csv(f"{A}/fun_linevalue.csv", index=False)


def ci(x, col):
    g = x.groupby(["day", "game"])[col].agg(["sum", "size"]).to_numpy()
    i = rng.integers(0, len(g), (4000, len(g)))
    return np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])


def line(lab, x):
    c = x[x.edge1.notna()]
    if len(c) < 2:
        print(f"{lab}: n {len(x)}, too few with a close"); return
    a, b = ci(c, "edge1")
    w = x[x.won.notna()]
    k = x[x.dk1.notna()]
    print(f"{lab}: n {len(x)}, days {x.day.nunique()} | with a close at the line {len(c)}: edge at pick {c.edge0.mean():+.2%}, at close "
          f"{c.edge1.mean():+.2%} (95% {a:+.2%} to {b:+.2%}), still 0%+ at close {(c.edge1 >= 0).mean():.0%} | DK's own close {k.dk1.mean():+.2%} ({len(k)}) | "
          f"result {int(w.won.sum())}-{int((1 - w.won).sum())}, {w.ret.sum():+.2f}u, {w.ret.mean():+.1%}")


print("days:", R.day.nunique(), "from", R.day.min(), "to", R.day.max())
Q = R[R["rank"].notna()]
line("fun-mode qualifying sides", Q)
line("  ... shortlist (top 14)", Q[Q["rank"] < 14])
line("  ... day's top side", Q[Q["rank"] == 0])
line("  ... 1%+ edge", Q[Q.edge0 >= 0.01])
line("every side -150 to +130", R)
