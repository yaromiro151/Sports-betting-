"""Does betting DraftKings when its price lags the sharper books make money? (user OK Dec 27)

Rules fixed before looking at any result:
- Data: every saved consensus snapshot (history/consensus/*.csv), pregame rows only (snapshot before the game's start).
- Fair price: (A) Pinnacle's no-vig price at DK's same line; (B) the average no-vig price of 3+ other US books at DK's
  same line.
- Edge = fair probability - DK's implied probability (vig included), so edge > 0 means DK pays more than fair.
- One bet per player, stat and day: the first snapshot where either side reaches the threshold. $1 flat at DK's price.
- Thresholds: 0%, 1%, 2%, 3%. The main test is A at 1%+, NBA and NFL together, anytime TDs left out (one-sided prices).
- Interval: bootstrap over games (4,000 draws). Line value: DK's last pregame no-vig price for the same line against
  the price taken, where a later snapshot exists.

    PYTHONPATH=. python history/analysis/dk-lag-2026-12-27/dk_lag.py
"""
import glob
import os

import numpy as np
import pandas as pd

from sportsedge import nflprops as N, props as P
from sportsedge.pricing import decimal, implied_prob
from sportsedge.props import _norm

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(27)


def load():
    fr = []
    for f in sorted(glob.glob("history/consensus/*.csv")):
        d = pd.read_csv(f)
        b = os.path.basename(f)[:-4]
        d["sport"] = b[:3]
        d["file"] = b
        fr.append(d)
    c = pd.concat(fr, ignore_index=True)
    s = c.file.str[4:]
    s = s.where(s.str.contains("T"), s.str.replace("_", "T"))
    c["ts"] = pd.to_datetime(s, format="%Y-%m-%dT%H%M", utc=True, errors="coerce")
    c["start"] = pd.to_datetime(c.commence, utc=True, errors="coerce")
    return c


def results(c):
    box = P.load_boxscores(2027)
    nba = {(d, _norm(p)): r for d, p, r in zip(box.game_date, box.player, box.to_dict("records"))}
    w = N.load(2026)
    from sportsedge import store
    g = store.load_games("nfl")
    g = g[(g.season == 2026) & (g.status == "final")]
    wk = {}
    for gid, d in zip(g.game_id, g.game_date):
        wk.setdefault(d, int(gid.split("_")[1]))
    nfl = {(int(k), _norm(p)): r for k, p, r in zip(w.week, w.player, w.to_dict("records"))}
    nba_days, nfl_weeks = set(box.game_date), set(w.week.astype(int))
    day = c.start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    act = []
    for sp, d, p, st in zip(c.sport, day, c.player, c.stat):
        if sp == "nba":
            r = nba.get((d, _norm(p)))
        else:
            r = nfl.get((wk.get(d, -1), _norm(p)))
        act.append(np.nan if r is None or st not in r else r[st])
    return c.assign(day=day, actual=act)


def bets(c, fair_col, thr):
    d = c[c[fair_col].notna() & c.over.notna() & c.under.notna()].copy()
    d["fo"] = d[fair_col]
    d["eo"] = d.fo - d.over.map(implied_prob)
    d["eu"] = (1 - d.fo) - d.under.map(implied_prob)
    d["side"] = np.where(d.eo >= d.eu, "over", "under")
    d["edge"] = d[["eo", "eu"]].max(axis=1)
    d = d[d.edge >= thr].sort_values("ts").drop_duplicates(["sport", "day", "player", "stat"], keep="first")
    d["price"] = np.where(d.side == "over", d.over, d.under)
    d["fair_p"] = np.where(d.side == "over", d.fo, 1 - d.fo)
    d["imp"] = d.price.map(implied_prob)
    d = d[d.actual.notna() & (d.actual != d.line)]
    d["win"] = np.where(d.side == "over", d.actual > d.line, d.actual < d.line).astype(float)
    d["profit"] = np.where(d.win == 1, d.price.map(decimal) - 1, -1.0)
    return d


def add_close(d, c):
    last = (c.sort_values("ts").drop_duplicates(["sport", "day", "player", "stat", "line"], keep="last")
            .set_index(["sport", "day", "player", "stat", "line"]))
    clv = []
    for r in d.itertuples():
        k = (r.sport, r.day, r.player, r.stat, r.line)
        if k in last.index:
            x = last.loc[k]
            if x.ts > r.ts and pd.notna(x.dk_fair_over):
                clv.append((x.dk_fair_over if r.side == "over" else 1 - x.dk_fair_over) - r.imp)
                continue
        clv.append(np.nan)
    return d.assign(clv=clv)


def ci(d):
    if len(d) < 2:
        return np.nan, np.nan
    g = d.groupby(["day", "game"]).profit.agg(["sum", "size"]).to_numpy()
    i = rng.integers(0, len(g), (4000, len(g)))
    s = g[i].sum(axis=1)
    return tuple(np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5]))


def line(name, d):
    if d.empty:
        return dict(test=name, n=0)
    lo, hi = ci(d)
    return dict(test=name, n=len(d), games=d.groupby(["day", "game"]).ngroups, hit=d.win.mean(), need=d.imp.mean(),
                fair=d.fair_p.mean(), units=d.profit.sum(), roi=d.profit.mean(), lo=lo, hi=hi,
                clv=d.clv.mean(), clv_n=int(d.clv.notna().sum()))


if __name__ == "__main__":
    pd.set_option("display.width", 220, "display.max_columns", 30)
    c = load()
    n0 = len(c)
    c = c[c.ts.notna() & c.start.notna() & (c.ts < c.start) & (c.stat != "anytime_td")]
    c = results(c)
    print(f"rows {n0}, pregame non-TD {len(c)}, with a result {int(c.actual.notna().sum())}")
    print("no result by sport:", c[c.actual.isna()].groupby("sport").size().to_dict())
    out = []
    for lab, col, sub in (("A Pinnacle", "sharp_over", c), ("B 3+ books", "cons_over", c[c.n_books >= 3])):
        for t in (0.0, 0.01, 0.02, 0.03):
            d = add_close(bets(sub, col, t), c)
            out.append(line(f"{lab} {t:.0%}+", d))
            for sp in ("nba", "nfl"):
                out.append(line(f"   {lab} {t:.0%}+ {sp}", d[d.sport == sp]))
            if lab[0] == "A" and t == 0.01:
                d.to_csv(f"{HERE}/main_test_bets.csv", index=False)
                main = d
        base = add_close(bets(sub, col, -1.0), c)
        out.append(line(f"{lab} better side of every prop", base))
    r = pd.DataFrame(out)
    r.to_csv(f"{HERE}/summary.csv", index=False)
    print(r.round(3).to_string(index=False))
    print("\nMain test by side, stat and half of the period:")
    half = main.day.median() if False else sorted(main.day)[len(main) // 2] if len(main) else ""
    for k, g in list(main.groupby("side")) + list(main.groupby("stat")) + \
            [("first half", main[main.day < half]), (f"from {half}", main[main.day >= half])]:
        print(line(str(k), g).__repr__() if len(g) < 2 else
              "{test:14s} n={n:4d} hit={hit:.3f} need={need:.3f} roi={roi:+.3f} [{lo:+.2f},{hi:+.2f}]".format(**line(str(k), g)))
