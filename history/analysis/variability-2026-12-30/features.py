"""Pre-tip features for every player-game (see PLAN.md). Usage: python -I features.py <dir with box3.csv.gz, games3.csv.gz>
Every feature uses earlier games only, except who starts, who sits and the closing spread/total (known at the tip)."""
import sys

import numpy as np
import pandas as pd

D = sys.argv[1]
b = pd.read_csv(f"{D}/box3.csv.gz", dtype={"pid": str, "game_id": str})
g = pd.read_csv(f"{D}/games3.csv.gz", dtype={"game_id": str})
g = g[g.stype.isin([2, 3, 5]) & (g.stype != 3)]                       # regular season (and play-in); playoffs left out
b = b[b.game_id.isin(g.game_id) & (b["min"] > 0)].copy()
b["pra"] = b.pts + b.reb + b.ast
STATS = ["pts", "reb", "ast", "tpm", "stl", "blk", "tov", "pra"]
b = b.merge(g[["game_id", "home", "spread_home", "total"]].rename(columns={"home": "home_team"}), on="game_id")
b["spread"] = np.where(b.home == 1, b.spread_home, -b.spread_home)     # negative = favorite
b["posg"] = b.pos.fillna("").str[-1:].map({"G": "G", "F": "F", "C": "C"}).fillna("F")
b["date"] = pd.to_datetime(b.game_date)
b = b.sort_values(["pid", "season", "date", "game_id"]).reset_index(drop=True)

# last season's per-minute rate and minutes as the prior for the season-to-date average
last = b.groupby(["pid", "season"]).agg(n=("min", "size"), m=("min", "mean"), **{s: (s, "mean") for s in STATS}).reset_index()
last["season"] += 1
lg = b.groupby("season")[STATS + ["min"]].mean()
K = 6.0                                                               # games of weight on the prior
gp = b.groupby(["pid", "season"], sort=False)
b["gn"] = gp.cumcount()                                               # earlier games this season
b = b.merge(last.rename(columns={**{s: f"ly_{s}" for s in STATS}, "m": "ly_min", "n": "ly_n"}), on=["pid", "season"], how="left")
gp = b.groupby(["pid", "season"], sort=False)


def prev_mean(col, w):
    return gp[col].transform(lambda x: x.shift().rolling(w, min_periods=min(w, 3)).mean())


def prev_cum(col):
    return gp[col].transform(lambda x: x.shift().expanding().mean())


b["min_avg"] = prev_cum("min")
b["min_l5"] = prev_mean("min", 5)
b["min_l1"] = gp["min"].shift()
b["fga_avg"], b["fga_l5"] = prev_cum("fga"), prev_mean("fga", 5)
b["tpa_avg"], b["tpa_l5"] = prev_cum("tpa"), prev_mean("tpa", 5)
for a, m in (("fgm", "fga"), ("tpm", "tpa")):                         # shooting against his own norm, last 5
    s5, a5 = (gp[c].transform(lambda x: x.shift().rolling(5, min_periods=3).sum()) for c in (a, m))
    sc, ac = (gp[c].transform(lambda x: x.shift().expanding().sum()) for c in (a, m))
    lgp = b[a].sum() / b[m].sum()
    norm = (sc + lgp * 40) / (ac + 40)
    b[f"luck_{m}"] = (s5 - norm * a5) / np.maximum(a5, 5)
b["start_l10"] = gp["starter"].transform(lambda x: x.shift().rolling(10, min_periods=3).mean())
b["start_chg"] = b.starter - b.start_l10
b["rest"] = gp["date"].diff().dt.days
tg = b[["game_id", "team", "opp", "season", "date"]].drop_duplicates(["game_id", "team"]).sort_values(["team", "date"])
tg["trest"] = tg.groupby(["team", "season"]).date.diff().dt.days
b = b.merge(tg[["game_id", "team", "trest"]], on=["game_id", "team"], how="left")
b = b.merge(tg[["game_id", "team", "trest"]].rename(columns={"team": "opp", "trest": "orest"}), on=["game_id", "opp"], how="left")
b["b2b"], b["ob2b"] = (b.trest == 1).astype(int), (b.orest == 1).astype(int)
b["rust"] = (b.rest - b.trest.fillna(b.rest) >= 3).astype(int)        # he missed at least a game or two

# season-to-date baseline, volatility, form, streak
for s in STATS:
    gp = b.groupby(["pid", "season"], sort=False)
    cum = gp[s].transform(lambda x: x.shift().expanding().sum()).fillna(0)
    prior = b[f"ly_{s}"].fillna(b["min_avg"] / b.season.map(lg["min"]) * b.season.map(lg[s]))
    wt = np.where(b.ly_n.fillna(0) >= 15, K, 2.0)
    b[f"base_{s}"] = (cum + wt * prior) / (b.gn + wt)
    b[f"l1_{s}"], b[f"l3_{s}"], b[f"l5_{s}"] = gp[s].shift(), prev_mean(s, 3), prev_mean(s, 5)
    sd = np.sqrt(np.maximum(b[f"base_{s}"], 0.2) * 1.3)
    b[f"z_{s}"] = (b[s] - b[f"base_{s}"]) / sd
    v = (b[s] - b[f"base_{s}"]) ** 2 / np.maximum(b[f"base_{s}"], 0.2)
    b["_v"] = v.where(b.gn >= 5)
    b[f"vol_{s}"] = b.groupby(["pid", "season"], sort=False)["_v"].transform(lambda x: x.shift().rolling(20, min_periods=5).mean())
    above = np.sign(b[s] - b[f"base_{s}"])
    st = np.zeros(len(b))
    pid, sea = b.pid.values, b.season.values
    a = above.values
    for i in range(1, len(b)):                                        # signed run of games above/below his own average
        if pid[i] == pid[i - 1] and sea[i] == sea[i - 1]:
            st[i] = st[i - 1] + a[i - 1] if a[i - 1] * st[i - 1] >= 0 else a[i - 1]
    b[f"streak_{s}"] = np.clip(st, -6, 6)

# opponent: what it allows, overall and to this position, season to date against the league (shrunk by 8 games)
for s in STATS:
    t = b.groupby(["season", "opp", "game_id", "date"])[s].sum().reset_index().sort_values(["opp", "season", "date"])
    lgm = t.groupby("season")[s].mean()
    q = t.groupby(["opp", "season"])[s]
    n = q.cumcount()
    c = q.transform(lambda x: x.shift().expanding().sum()).fillna(0)
    t[f"opp_{s}"] = (c + 8 * t.season.map(lgm)) / (n + 8) / t.season.map(lgm) - 1
    b = b.merge(t[["game_id", "opp", f"opp_{s}"]], on=["game_id", "opp"], how="left")
    # by position: actual over expected (his own base) summed over the opponent's earlier games
    e = b[b.gn >= 5].groupby(["season", "opp", "posg", "game_id", "date"]).agg(x=(s, "sum"), e=(f"base_{s}", "sum")).reset_index()
    e = e.sort_values(["opp", "season", "posg", "date"])
    q = e.groupby(["opp", "season", "posg"])
    cx, ce = q.x.transform(lambda x: x.shift().expanding().sum()).fillna(0), q.e.transform(lambda x: x.shift().expanding().sum()).fillna(0)
    lge = e.groupby(["season", "posg"]).e.mean()
    k = 8 * pd.Series(list(zip(e.season, e.posg)), index=e.index).map(lge)
    e[f"opos_{s}"] = (cx + k) / (ce + k) - 1
    b = b.merge(e[["game_id", "opp", "posg", f"opos_{s}"]], on=["game_id", "opp", "posg"], how="left")
    # his own earlier games against this opponent (any of the three seasons), against his average at the time, shrunk
    b = b.sort_values(["pid", "opp", "date"])
    r = (b[s] / np.maximum(b[f"base_{s}"], 0.3) - 1).clip(-1, 3).where(b.gn >= 5)
    q = r.groupby([b.pid, b.opp])
    cs, cn = q.transform(lambda x: x.shift().fillna(0).cumsum()), q.transform(lambda x: x.shift().notna().cumsum())
    b[f"vs_{s}"] = cs / (cn + 3)
    b = b.sort_values(["pid", "season", "date", "game_id"]).reset_index(drop=True)

# teammates out: average production of rotation teammates (18+ min) who sit, against how much sat in his own last 10 games
dates = {}
rot = b[["season", "team", "pid", "date", "game_id", "min_avg", "gn"] + [f"base_{s}" for s in STATS]]
rows = []
for (sea, team), x in rot.groupby(["season", "team"]):
    games = x[["game_id", "date"]].drop_duplicates().sort_values("date").reset_index(drop=True)
    state, seen = {}, {}
    for i, (gid, d) in enumerate(games.itertuples(index=False)):
        cur = x[x.game_id == gid].set_index("pid")
        out = [p for p in state if p not in cur.index and i - seen[p] <= 12 and state[p]["min_avg"] >= 18]
        rows.append(dict(game_id=gid, team=team, nout=len(out), **{f"vac_{s}": sum(state[p][f"base_{s}"] for p in out) for s in STATS}))
        for p, r in cur.iterrows():
            if r.gn >= 3:
                state[p] = r
            if p in state:
                seen[p] = i
vac = pd.DataFrame(rows)
b = b.merge(vac, on=["game_id", "team"], how="left")
gp = b.groupby(["pid", "season"], sort=False)
for s in STATS:
    b[f"dvac_{s}"] = b[f"vac_{s}"] - gp[f"vac_{s}"].transform(lambda x: x.shift().expanding().mean())
b = b.drop(columns=["_v"])
b.to_pickle(f"{D}/feat.pkl")
u = b[(b.gn >= 8) & (b.min_avg >= 18)]
print(b.shape, "usable", len(u), u.season.value_counts().to_dict(), "spread known", u.spread.notna().groupby(u.season).mean().round(3).to_dict())
print(u[["pts", "base_pts", "dvac_pts", "opos_pts", "vs_pts", "spread", "total"]].describe().round(2).to_string())
