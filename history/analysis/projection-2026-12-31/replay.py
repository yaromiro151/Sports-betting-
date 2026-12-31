"""Served as it would have been: each night's projection from the box as it was that morning, expected starters, and the players known
to be out. Against the live projection saved on those boards, on the same DK lines.
PYTHONPATH=. python history/analysis/projection-2026-12-31/replay.py <dir with box3.csv.gz, games3.csv.gz, dk.pkl>"""
import glob
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from sportsedge import projection as J
from sportsedge.props import DISPERSION, _norm, prob_at_least

D = sys.argv[1]
b = pd.read_csv(f"{D}/box3.csv.gz", dtype={"pid": str, "game_id": str}).rename(columns={"tpm": "3pm"})
b = b[(b.season == 2027) & (b["min"] > 0)]
prior = J.load_prior(2027)
A = pd.read_pickle(f"{D}/dk.pkl")
news = pd.read_csv("history/shadow_news.csv", low_memory=False)
news = news[news.source.isin(["official", "espn"]) & (news.status == "Out")]


def night(day):
    box, today = b[b.game_date < day], b[b.game_date == day]
    games = [(x.opp, x.team) for x in today[today.home == 1][["team", "opp"]].drop_duplicates().itertuples()]
    ids = box.assign(k=box.player.map(_norm)).groupby("k").pid.last()
    known = {ids[k] for k in news[news.day == day].player.map(_norm) if k in ids.index}
    sat = set(J.tonight_rows(box, games, day, set()).pid) - set(today.pid)        # who really sat
    out = known if known else sat
    p = J.project(box, games, day, out, prior)
    p0 = J.project(box, games, day, set(), prior)
    r = p.merge(p0[["pid"] + J.STATS].rename(columns={s: f"{s}_noout" for s in J.STATS}), on="pid", how="left")
    return r.assign(day=day, src="news snapshot" if known else "who sat")


if __name__ == "__main__":
    days = sorted(A.day.unique())
    with ProcessPoolExecutor(4) as ex:
        P = pd.concat(ex.map(night, days), ignore_index=True)
    fr = [pd.read_csv(f).assign(day=f.split("priced_")[1][:10]) for f in sorted(glob.glob("data/priced_2026-1*.csv"))]
    M = pd.concat([d[["day", "player", "stat", "mu"]] for d in fr if "mu" in d])
    M["n"] = M.player.map(_norm)
    M = M.drop_duplicates(["day", "n", "stat"], keep="last")[["day", "n", "stat", "mu"]]
    A["stat"] = A.S.replace({"tpm": "3pm"})
    A["pid"] = A.pid.astype(str)
    L = pd.concat([P[["day", "pid", "src", s, f"{s}_noout", f"{s}_out"]].set_axis(["day", "pid", "src", "new", "noout", "mult"], axis=1).assign(stat=s) for s in J.STATS])
    keep = ["day", "n", "stat", "pid", "game_id", "line", "over", "under", "fair", "won", "y"]
    T = A[keep].merge(M, on=["day", "n", "stat"]).merge(L, on=["day", "pid", "stat"], how="left")
    print("DK lines with a saved live projection:", len(T), "no new projection:", int(T.new.isna().sum()), "nights", T.day.nunique())
    T = T.dropna(subset=["new"])
    T["rung"] = np.floor(T.line).astype(int) + 1
    ll = lambda p, w: -(w * np.log(np.clip(p, .01, .99)) + (1 - w) * np.log(np.clip(1 - p, .01, .99)))
    P1 = lambda m, k, r: np.array([prob_at_least(a, k, c) for a, c in zip(m, r)])
    STUDY = {"pts": .133, "reb": .051, "ast": .043, "3pm": .062}
    T["p_old"] = np.nan; T["p_new"] = np.nan
    for (lab, sub) in (("all nights", T), ("Dec 14+ (absences from the saved news)", T[T.src == "news snapshot"])):
        print("\n" + lab, len(sub))
        for s, x in sub.groupby("stat"):
            po, pn = P1(x.mu, DISPERSION[s], x.rung), P1(x.new, J.spread(s), x.rung)
            ps = P1(x.new, STUDY[s], x.rung)
            T.loc[x.index, "p_old"], T.loc[x.index, "p_new"] = po, pn
            e = [((x.y - x[c]) ** 2).mean() for c in ("mu", "new", "noout")]
            g = pd.DataFrame(dict(d=x.day, a=(x.y - x.mu) ** 2, b=(x.y - x.new) ** 2)).groupby("d").sum()
            i = np.random.default_rng(1).integers(0, len(g), (4000, len(g)))
            bs = 100 * (1 - g.b.values[i].sum(1) / g.a.values[i].sum(1))
            print(f"  {s:3s} n {len(x)} squared error cut {100 * (1 - e[1] / e[0]):+.1f}% ({np.percentile(bs, 2.5):+.1f} to {np.percentile(bs, 97.5):+.1f}),"
                  f" ignoring absences {100 * (1 - e[2] / e[0]):+.1f}% | log loss old {ll(po, x.won).mean():.4f} new {ll(pn, x.won).mean():.4f}"
                  f" (narrower spread {ll(ps, x.won).mean():.4f}) DK {ll(x.fair, x.won).mean():.4f} | actual/projected old {x.y.sum() / x.mu.sum():.3f} new {x.y.sum() / x.new.sum():.3f}")
    print("\nwhen it was sure (65%+):")
    for s, x in T.groupby("stat"):
        for c in ("p_old", "p_new"):
            hi = np.maximum(x[c], 1 - x[c]) >= .65; sd = x[c] >= .5
            print(f"  {s:3s} {c}: {hi.sum():4d} lines, said {100 * np.where(sd, x[c], 1 - x[c])[hi].mean():.0f}%, hit {100 * np.where(sd, x.won, 1 - x.won)[hi].mean():.0f}%", end="")
        print()
    T.to_pickle(f"{D}/replay.pkl")
