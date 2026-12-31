"""The final check: every saved DK board re-priced by the real `props.price_board`, as of that morning, against what was saved then.
PYTHONPATH=. python history/analysis/projection-2026-12-31/served.py <dir with dk.pkl, box3.csv.gz>"""
import glob
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from sportsedge import projection as J, props as P

D = sys.argv[1]
box = P.load_boxscores(2027)
news = pd.read_csv("history/shadow_news.csv", low_memory=False)
news = news[news.source.isin(["official", "espn"]) & (news.status == "Out")]


def night(f):
    day = os.path.basename(f)[7:17]
    old = pd.read_csv(f)
    if "mu" not in old or "matchup" not in old:
        return None
    b = box[box.game_date < day]
    board = old[["matchup", "player", "stat", "line", "over", "under"]].copy()
    board[["away", "home"]] = board.matchup.str.split(" @ ", expand=True)
    board["commence"] = day + "T23:00:00Z"
    known = set(news[news.day == day].player)
    src = "news" if known else "who sat"
    if not known:
        today = set(box[(box.game_date == day) & (box["min"] > 0)].pid.astype(str))
        t = J.tonight_rows(b, list(board[["away", "home"]].drop_duplicates().itertuples(index=False, name=None)), day, set())
        known = set(t[~t.pid.isin(today)].player)
    new = P.price_board(board, b, P.team_defense(b), known, set(), set())
    k = ["player", "stat", "line"]
    return new.merge(old[k + ["mu", "model_over"]].drop_duplicates(k).rename(columns={"mu": "mu_was", "model_over": "p_was"}), on=k).assign(day=day, src=src)


if __name__ == "__main__":
    files = {}
    for f in sorted(glob.glob("data/priced_2026-1*.csv")):
        files[os.path.basename(f)[7:17]] = f                      # the last board of each night
    with ProcessPoolExecutor(4) as ex:
        N = pd.concat([x for x in ex.map(night, files.values()) if x is not None], ignore_index=True)
    N["n"] = N.player.map(P._norm)
    A = pd.read_pickle(f"{D}/dk.pkl")
    A["stat"] = A.S.replace({"tpm": "3pm"})
    act = A.drop_duplicates(["day", "n", "stat"])[["day", "n", "stat", "y"]]
    T = N.merge(act, on=["day", "n", "stat"]).dropna(subset=["over", "under"])
    from sportsedge.pricing import implied_prob as ip
    o, u = T.over.map(ip), T.under.map(ip)
    T["fair"], T["won"] = o / (o + u), (T.y > T.line).astype(float)
    T = T[T.y != T.line].reset_index(drop=True)
    ll = lambda p, w: -(w * np.log(np.clip(p, .01, .99)) + (1 - w) * np.log(np.clip(1 - p, .01, .99)))
    print("lines", len(T), "nights", T.day.nunique())
    for lab, sub in (("all", T), ("Dec 14+, absences from the saved news", T[T.src == "news"])):
        print(lab)
        for s, x in sub.groupby("stat"):
            e0, e1 = (x.y - x.mu_was) ** 2, (x.y - x.mu) ** 2
            gg = pd.DataFrame(dict(d=x.day, a=e0, b=e1)).groupby("d").sum().to_numpy()
            i = np.random.default_rng(1).integers(0, len(gg), (4000, len(gg)))
            bs = 100 * (1 - gg[i, 1].sum(1) / gg[i, 0].sum(1))
            ws = np.arange(0, .51, .05)
            best = [ws[np.argmin([ll(w * p + (1 - w) * x.fair, x.won).mean() for w in ws])] for p in (x.p_was, x.model_over)]
            print(f"  {s:3s} n {len(x)} squared error cut {100 * (1 - e1.sum() / e0.sum()):+.1f}% ({np.percentile(bs, 2.5):+.1f} to {np.percentile(bs, 97.5):+.1f})"
                  f" | log loss old {ll(x.p_was, x.won).mean():.4f} new {ll(x.model_over, x.won).mean():.4f} DK {ll(x.fair, x.won).mean():.4f} | best weight v DK old {best[0]:.2f} new {best[1]:.2f}")
    print("65%+ sure, by side: said / hit / DK's fair price / lines")
    for s, x in T.groupby("stat"):
        for c in ("p_was", "model_over"):
            a, b_ = x[x[c] >= .65], x[x[c] <= .35]
            print(f"  {s:3s} {'old' if c == 'p_was' else 'new'} overs {a[c].mean():.0%}/{a.won.mean():.0%}/{a.fair.mean():.0%}/{len(a)}  unders {1 - b_[c].mean():.0%}/{1 - b_.won.mean():.0%}/{1 - b_.fair.mean():.0%}/{len(b_)}")
    x = T[T.stat == "pts"]
    print("points, calibration of the new one:", {f"{lo:.2f}-{lo + .1:.2f}": (round(float(z.won.mean()), 2), len(z)) for lo in np.arange(.2, .8, .1) for z in [x[(x.model_over >= lo) & (x.model_over < lo + .1)]] if len(z)})
    T.to_pickle(f"{D}/served.pkl")
