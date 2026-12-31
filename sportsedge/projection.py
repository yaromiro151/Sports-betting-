"""NBA pregame projections (user OK Dec 30, 2026; history/analysis/projection-2026-12-31, from the Dec 30 variability study).

Replaces 0.6 x season + 0.4 x last 5. A player's average (with last season as a prior) is the base; small fitted weights move
it for recent form, minutes and shot trends, shooting luck, the opponent, rest, teammates out and starting or not.
It is more honest than the old one, not an edge: DK's price is still the better guess, and the model weight stays 0.10.

Training and tonight use the same `features` function: tonight's games go in as rows without stats.
Weights: history/projection/weights.json (fitted on 2024-25 and 2025-26). Prior: history/projection/last_season_<season>.csv.
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from . import config

STATS = ["pts", "reb", "ast", "3pm"]
DIR = config.HISTORY_DIR / "projection"
PRIOR_K, PRIOR_K_THIN = 6.0, 2.0     # games of weight on last season (15+ games) or on the league rate for his minutes
OPP_K = 8.0                          # games of league average mixed into what an opponent allows
ROTATION = 18.0                      # a teammate counts as missing when he averages this many minutes ...
GONE = 12                            # ... and played one of the team's last 12 games
SHOT_K = 40.0                        # league attempts mixed into his shooting percentages
OUT_FEATURES = ("dvac", "nout")


def names(s: str) -> list[str]:
    return ["f1", "f3", "f5", "min_tr", "fga_tr", "tpa_tr", "luck_fga", "luck_tpa", "opp", "b2b", "ob2b", "rust", "home",
            "dvac", "nout", "start_chg", "starter"]


def _vacated(b: pd.DataFrame) -> pd.DataFrame:
    """Per team and game: how many rotation teammates sit, and the averages that sit with them."""
    rows = []
    cols = ["min_avg"] + [f"base_{s}" for s in STATS]
    for team, x in b.groupby("team", sort=False):
        x = x.sort_values(["game_date", "game_id"])
        state, seen = {}, {}
        for i, (gid, g) in enumerate(x.groupby("game_id", sort=False)):
            here = set(g.pid)
            out = [p for p, v in state.items() if p not in here and i - seen[p] <= GONE and v[0] >= ROTATION]
            tot = np.sum([state[p][1:] for p in out], axis=0) if out else np.zeros(len(STATS))
            rows.append((gid, team, len(out), *tot))
            for p, gn, v in zip(g.pid, g.gn, g[cols].to_numpy(float)):
                if gn >= 3:
                    state[p] = v
                if p in state:
                    seen[p] = i
    return pd.DataFrame(rows, columns=["game_id", "team", "nout"] + [f"vac_{s}" for s in STATS])


def features(box: pd.DataFrame, prior: pd.DataFrame) -> pd.DataFrame:
    """One season of box scores (rows without stats = tonight) -> the box plus features known before each game.
    `prior`: last season's averages by pid (n, min and the four stats)."""
    b = box.copy()
    b["pid"] = b.pid.astype(str)
    b["game_id"] = b.game_id.astype(str)
    b["tonight"] = b.pts.isna()
    b = b[(b["min"] > 0) | b.tonight].copy()
    b["_d"] = pd.to_datetime(b.game_date)
    b = b.sort_values(["pid", "_d", "game_id"]).reset_index(drop=True)
    played = b[~b.tonight]
    # league averages as they stood that morning (opening night borrows the next day's), so no game sees its own future
    dates = sorted(b._d.unique())
    before = lambda x: (x.reindex(dates, fill_value=0).cumsum().shift())
    lsum = before(played.groupby("_d")[STATS + ["min", "fgm", "fga", "tpa"]].sum())
    lplayers = before(played.groupby("_d").size())
    lteams = before(played.drop_duplicates(["game_id", "team"]).groupby("_d").size())
    lsum, lplayers, lteams = (x.where(lplayers > 0).bfill() for x in (lsum, lplayers, lteams))
    lg = lsum.reindex(b._d).reset_index(drop=True)
    gp = b.groupby("pid", sort=False)
    key = b.pid

    def cum(col):
        return b[col].fillna(0).groupby(key, sort=False).cumsum() - b[col].fillna(0)

    def last(col, w):
        r = gp[col].shift().groupby(key, sort=False).rolling(w, min_periods=min(w, 3)).mean()
        return r.reset_index(level=0, drop=True).reindex(b.index)
    b["gn"] = gp.cumcount()
    n = b.gn.replace(0, np.nan)
    b["min_avg"] = cum("min") / n
    b["min_tr"] = last("min", 5) / b.min_avg - 1
    for c, t in (("fga", "fga_tr"), ("tpa", "tpa_tr")):
        a = cum(c) / n
        b[t] = (last(c, 5) - a) / np.sqrt(a + 1)
    for a, m in (("fgm", "fga"), ("3pm", "tpa")):            # last-5 shooting against his own percentage
        k = np.minimum(b.gn, 5)
        s5, a5 = last(a, 5) * k, last(m, 5) * k
        norm = (cum(a) + lg[a] / lg[m] * SHOT_K) / (cum(m) + SHOT_K)
        b[f"luck_{m}"] = (s5 - norm * a5) / np.maximum(a5, 5)
    st10 = gp["starter"].shift().groupby(key, sort=False).rolling(10, min_periods=3).mean().reset_index(level=0, drop=True)
    b["start_chg"] = b.starter - st10.reindex(b.index)
    # rest: his own, his team's, the opponent's
    tg = b[["game_id", "team", "_d"]].drop_duplicates(["game_id", "team"]).sort_values(["team", "_d"])
    tg["trest"] = tg.groupby("team")._d.diff().dt.days
    rest = tg.set_index(["game_id", "team"]).trest
    b["trest"] = rest.reindex(pd.MultiIndex.from_frame(b[["game_id", "team"]])).to_numpy()
    b["orest"] = rest.reindex(pd.MultiIndex.from_frame(b[["game_id", "opp"]])).to_numpy()
    own = b.groupby("pid")._d.diff().dt.days
    b["b2b"], b["ob2b"] = (b.trest == 1).astype(float), (b.orest == 1).astype(float)
    b["rust"] = (own - b.trest.fillna(own) >= 3).astype(float)
    pr = prior.set_index(prior.pid.astype(str))
    ly_n = b.pid.map(pr.n).fillna(0)
    wt = np.where(ly_n >= 15, PRIOR_K, PRIOR_K_THIN)
    for s in STATS:
        league_rate = b.min_avg / lg["min"] * lg[s]
        b[f"base_{s}"] = (cum(s) + wt * b.pid.map(pr[s]).fillna(league_rate)) / (b.gn + wt)
        q = np.sqrt(np.maximum(b[f"base_{s}"], 0.2))
        for w in (1, 3, 5):
            prev = gp[s].shift() if w == 1 else last(s, w)
            b[f"f{w}_{s}"] = (prev - b[f"base_{s}"]) / q
        t = b.groupby(["opp", "game_id", "_d", "tonight"])[s].sum().reset_index().sort_values(["opp", "_d", "game_id"])
        lgm = t._d.map(lsum[s] / lteams)
        c = t.groupby("opp")[s].cumsum() - t[s]
        t["v"] = (c + OPP_K * lgm) / (t.groupby("opp").cumcount() + OPP_K) / lgm - 1
        b[f"opp_{s}"] = t.set_index(["game_id", "opp"]).v.reindex(pd.MultiIndex.from_frame(b[["game_id", "opp"]])).to_numpy()
    b = b.merge(_vacated(b), on=["game_id", "team"], how="left").sort_values(["pid", "_d", "game_id"]).reset_index(drop=True)
    key = b.pid
    for s in STATS:
        v = b[f"vac_{s}"]
        usual = (v.groupby(key, sort=False).cumsum() - v) / b.gn.replace(0, np.nan)
        b[f"dvac_{s}"] = (v - usual) * np.sqrt(np.maximum(b[f"base_{s}"], 0.2))      # x base / sqrt(base)
    return b.drop(columns=["_d", "trest", "orest"])


def matrix(f: pd.DataFrame, s: str) -> pd.DataFrame:
    return pd.DataFrame({n: f[f"{n}_{s}" if n in ("f1", "f3", "f5", "opp", "dvac") else n].astype(float) for n in names(s)},
                        index=f.index)


@lru_cache(maxsize=1)
def weights() -> dict:
    return json.loads((DIR / "weights.json").read_text())


def spread(s: str) -> float:
    """How much a night swings around the projection: variance = mean + k x mean^2."""
    return float(weights()[s]["k"])


def predict(f: pd.DataFrame, s: str, w: dict | None = None) -> tuple[pd.Series, pd.Series]:
    """(projection, the part of it that comes from teammates being out, as a multiplier)."""
    w = (w or weights())[s]
    base = f[f"base_{s}"]
    q = np.sqrt(np.maximum(base, 0.2))
    X = ((matrix(f, s) - pd.Series(w["mean"])) / pd.Series(w["sd"])).clip(-5, 5).fillna(0)
    coef = pd.Series(w["coef"])[list(X.columns)]
    mu = w["avg"][0] * base + w["avg"][1] * f.min_avg.fillna(0) + w["avg"][2] + (X @ coef + w["intercept"]) * q
    mu = mu.clip(lower=0.05)
    zero = ((0 - pd.Series(w["mean"])) / pd.Series(w["sd"]))[list(OUT_FEATURES)]
    part = ((X[list(OUT_FEATURES)] - zero) @ coef[list(OUT_FEATURES)]) * q
    return mu, (mu / (mu - part).clip(lower=0.05)).clip(0.5, 2.0)


def expected_starters(tb: pd.DataFrame, playing: set) -> set:
    """Tonight's likely five: whoever started his own last game for the team; if that is more than five (a starter is back),
    the ones who start most often."""
    x = tb[tb.pid.isin(playing)].sort_values(["game_date", "game_id"])
    lastg = x.groupby("pid").starter.last()
    c = lastg[lastg == 1].index
    share = x[x.pid.isin(c)].groupby("pid").starter.apply(lambda v: v.tail(10).mean())
    mins = x[x.pid.isin(c)].groupby("pid")["min"].apply(lambda v: v.tail(10).mean())
    return set(pd.DataFrame(dict(a=share, m=mins)).sort_values(["a", "m"], ascending=False).index[:5])


def tonight_rows(box: pd.DataFrame, games: list[tuple[str, str]], date: str, out_pids: set,
                 listed: set | None = None) -> pd.DataFrame:
    """Rows without stats for everyone expected to play: on the team now, played one of its last 12 games, not out.
    `listed`: players DK has props for. They count as playing even after a longer absence; one whose last team isn't in
    tonight's games (just traded) gets a row with no team ("?"), so he is projected from his average alone."""
    listed = {x for x in (listed or set()) if x not in out_pids}
    b = box[box["min"] > 0].assign(pid=lambda d: d.pid.astype(str)).sort_values(["game_date", "game_id"])
    now = b.groupby("pid").team.last()
    rows = []
    for away, home in games:
        for team, opp in ((away, home), (home, away)):
            tb = b[b.team == team]
            recent = list(dict.fromkeys(tb.game_id))[-GONE:]
            p = {x for x in tb[tb.game_id.isin(recent)].pid.unique() if now[x] == team and x not in out_pids}
            p |= {x for x in listed if now.get(x) == team}
            st = expected_starters(tb, p)
            who = tb.groupby("pid").player.last()
            rows += [dict(game_id=f"tonight-{away}-{home}", game_date=date, team=team, opp=opp, home=int(team == home), pid=x,
                          player=who[x], starter=int(x in st)) for x in sorted(p)]
    here = {t for g in games for t in g}
    for x in sorted(listed):
        if x in now.index and now[x] not in here:
            me = b[b.pid == x].iloc[-1]
            rows.append(dict(game_id="tonight-?", game_date=date, team="?", opp="?", home=np.nan, pid=x, player=me.player,
                             starter=int(me.starter)))
    return pd.DataFrame(rows)


def season_of(date: str) -> int:
    return int(date[:4]) + (date[5:7] >= "08")


def load_prior(season: int) -> pd.DataFrame:
    """Last season's averages. A new season needs a new file: history/analysis/projection-2026-12-31/fit.py writes it."""
    return pd.read_csv(DIR / f"last_season_{season - 1}.csv", dtype={"pid": str})


def project(box: pd.DataFrame, games: list[tuple[str, str]], date: str, out_pids: set, prior: pd.DataFrame | None = None,
            w: dict | None = None, listed: set | None = None) -> pd.DataFrame:
    """Tonight's projections: pid, player, team, then <stat> and <stat>_out (the teammates-out multiplier) for each stat."""
    t = tonight_rows(box, games, date, out_pids, listed)
    if t.empty:
        return pd.DataFrame(columns=["pid", "player", "team"])
    prior = load_prior(season_of(date)) if prior is None else prior
    f = features(pd.concat([box, t], ignore_index=True), prior)
    f = f[f.tonight].copy()
    f.loc[f.team == "?", ["nout", "b2b", "ob2b", "rust"] + [f"{k}_{s}" for s in STATS for k in ("dvac", "opp")]] = np.nan
    res = f[["pid", "player", "team", "starter", "nout", "gn"]].copy()
    for s in STATS:
        res[s], res[f"{s}_out"] = predict(f, s, w)
    return res.reset_index(drop=True)
