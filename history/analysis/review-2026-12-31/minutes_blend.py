"""Dec 31 review: Rotowire's projected minutes miss by more than the last-10 average, but the average of the two misses by less.
Would it help the new projection (sportsedge/projection.py)? Every saved board Dec 15-30 (last board of the night) re-priced by the
real price_board as of that morning, with that day's Out list. Then mu x (blended minutes / last-10 minutes) ^ a, re-priced with the
same spread. Squared error, log loss against the line, intervals by night, and the power picked on the other nights.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-31/minutes_blend.py"""
import contextlib
import glob
import io
import os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from sportsedge import props as P
from sportsedge.newsfeed import name_key
from sportsedge.pricing import implied_prob as ip

box = P.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
news = pd.read_csv("history/shadow_news.csv", low_memory=False)
news = news[news.source.isin(["official", "espn"]) & (news.status == "Out")]
G = pd.read_csv("history/shadow_news_graded.csv")
G = G[(G.source == "minutes") & G.proj_min.notna() & G.l10_min.notna() & (G.l10_min > 5)]
MIN = {(d, k): (a, b) for d, k, a, b in zip(G.day, G.key, G.proj_min, G.l10_min)}
KEY = {P._norm(p): name_key(p) for p in box.player.unique()}


def night(f):
    day = os.path.basename(f)[7:17]
    old = pd.read_csv(f)
    b = box[box.game_date < day]
    bd = old[["matchup", "player", "stat", "line", "over", "under"]].drop_duplicates(["player", "stat", "line"]).copy()
    bd[["away", "home"]] = bd.matchup.str.split(" @ ", expand=True)
    bd["commence"] = day + "T23:00:00Z"
    with contextlib.redirect_stdout(io.StringIO()):
        x = P.price_board(bd, b, P.team_defense(b), set(news[news.day == day].player), set(), set())
    t = {P._norm(r["player"]): r for r in box[(box.game_date == day) & (box["min"] > 0)].to_dict("records")}
    x["y"] = [t.get(P._norm(p), {}).get(s, np.nan) for p, s in zip(x.player, x.stat)]
    m = [MIN.get((day, KEY.get(P._norm(p))), (np.nan, np.nan)) for p in x.player]
    x["rw"], x["l10"] = [a for a, _ in m], [b_ for _, b_ in m]
    return x.assign(day=day)


if __name__ == "__main__":
    files = {}
    for f in sorted(glob.glob("data/priced_2026-12-*.csv")):
        if os.path.basename(f)[7:17] >= "2026-12-15":
            files[os.path.basename(f)[7:17]] = f
    with ProcessPoolExecutor(4) as ex:
        X = pd.concat(ex.map(night, files.values()), ignore_index=True)
    n0 = len(X)
    X = X[X.y.notna() & X.rw.notna() & X.over.notna() & X.under.notna() & (X.y != X.line)].reset_index(drop=True)
    print(f"{n0} lines, {len(X)} graded with Rotowire minutes, {X.day.nunique()} nights, {X.groupby(['day', 'player']).ngroups} player-games")
    o, u = X.over.map(ip), X.under.map(ip)
    X["fair"], X["won"] = o / (o + u), (X.y > X.line).astype(float)
    rung = np.floor(X.line).astype(int) + 1
    ll = lambda p: -(X.won * np.log(np.clip(p, .01, .99)) + (1 - X.won) * np.log(np.clip(1 - p, .01, .99)))
    rng = np.random.default_rng(1)
    pows = (0, .25, .5, .75, 1)
    for lab, w in (("half Rotowire, half last 10", .5), ("Rotowire alone", 1.0)):
        r = (w * X.rw + (1 - w) * X.l10) / X.l10
        SE, L = {}, {}
        for a in pows:
            mu = X.mu * r ** a
            SE[a] = (X.y - mu) ** 2
            L[a] = ll(np.array([P.prob_at_least(m, k, int(g)) for m, k, g in zip(mu, X.k, rung)]))
        print(f"\n== {lab}")
        for s, i in [("all", X.index)] + [(s, g.index) for s, g in X.groupby("stat")]:
            print(f"{s:4s} n {len(i):4d} log loss: " + ", ".join(f"{a}: {L[a][i].mean():.4f}" for a in pows) + f" | DK {ll(X.fair)[i].mean():.4f} | squared error: "
                  + ", ".join(f"{a}: {SE[a][i].mean() / SE[0][i].mean() - 1:+.1%}" for a in pows[1:]))
        d = pd.DataFrame(dict(day=X.day, **{str(a): L[a] - L[0] for a in pows})).groupby("day").agg("sum")
        n = X.groupby("day").size().to_numpy()
        for a in (.5, 1):
            j = rng.integers(0, len(n), (8000, len(n)))
            z = d[str(a)].to_numpy()[j].sum(1) / n[j].sum(1)
            print(f"  power {a}: log loss change {d[str(a)].sum() / n.sum():+.4f} (95% by night {np.percentile(z, 2.5):+.4f} to {np.percentile(z, 97.5):+.4f}), better on {int((d[str(a)] < 0).sum())} of {len(n)} nights")
        loo = 0.0
        for q in range(len(n)):
            tot = d.drop(d.index[q]).sum()
            loo += d.iloc[q][tot.idxmin()]
        print(f"  power picked on the other nights: {loo / n.sum():+.4f}")
