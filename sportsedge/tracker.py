"""Auto-grading & track record for player props (pregame cards, singles, unders and live bets).

Every pick is a row in history/prop_picks.csv:
    date, sport, kind (card / single / under / live), game, player, stat, side (over / under),
    line (over wins if final > line; under wins if final < line), price (American, blank if unknown),
    model_p, stake, result (W / L / P / VOID), final, profit (units of 1 at the price, blank if no price)

`grade()` fills results from box scores (NBA: ESPN box scores; NFL: nflverse weekly stats, ESPN for
the latest week). A player who didn't play is VOID, the way DraftKings settles it.
`report()` shows hit rate and units by kind, sport and stat, so we can see which rules make money.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .pricing import decimal
from .props import _norm

PATH = config.HISTORY_DIR / "prop_picks.csv"
COLS = ["date", "sport", "kind", "game", "player", "stat", "side", "line", "price", "model_p", "stake",
        "result", "final", "profit"]
NFL_STAT = {"pass_yds": "pass_yds", "rush_yds": "rush_yds", "rec_yds": "rec_yds", "rec": "rec",
            "anytime_td": "tds", "pass_att": "attempts", "pass_cmp": "completions", "pass_int": "ints",
            "pass_tds": "pass_tds", "rush_att": "carries"}


def load() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame(columns=COLS)
    return pd.read_csv(PATH)


def save(df: pd.DataFrame) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    df[COLS].to_csv(PATH, index=False)


def log(rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
    """Add picks (skips exact duplicates of date/sport/kind/player/stat/side/line)."""
    df = load()
    new = pd.DataFrame(rows).reindex(columns=COLS)
    key = ["date", "sport", "kind", "player", "stat", "side", "line"]
    if not df.empty:
        seen = set(map(tuple, df[key].astype(str).values))
        new = new[[tuple(map(str, r)) not in seen for r in new[key].values]]
    df = pd.concat([df, new], ignore_index=True)
    save(df)
    return df


def _nba_finals(date: str) -> dict:
    from .props import load_boxscores
    d = load_boxscores(2027)
    d = d[d.game_date == date]
    out = {}
    for p, g in d.groupby("player"):
        for s, v in g[["pts", "reb", "ast", "3pm"]].sum().items():
            out[(_norm(p), s)] = float(v)
    return out


def _nfl_finals(date: str) -> dict:
    from . import store, nflprops
    games = store.load_games("nfl")
    wk = games[games.game_date == date].game_id.str.split("_").str[1]
    if wk.empty:
        return {}
    week = int(wk.iloc[0])
    w = nflprops.weekly(2026)
    w = w[w.week == week]
    out = {}
    for r in w.itertuples(index=False):
        for k, col in NFL_STAT.items():
            out[(_norm(r.player), k)] = getattr(r, col)
    return out


def grade() -> pd.DataFrame:
    df = load()
    df["result"] = df["result"].astype(object)
    df["final"] = pd.to_numeric(df["final"], errors="coerce")
    df["profit"] = pd.to_numeric(df["profit"], errors="coerce")
    todo = df[df.result.isna()]
    cache = {}
    for i, r in todo.iterrows():
        k = (r.sport, r.date)
        if k not in cache:
            try:
                cache[k] = _nba_finals(r.date) if r.sport == "nba" else _nfl_finals(r.date)
            except Exception:
                cache[k] = {}
        finals = cache[k]
        if not finals:
            continue                                   # games not in yet
        v = finals.get((_norm(r.player), r.stat))
        if v is None or (isinstance(v, float) and np.isnan(v)):
            df.loc[i, ["result", "profit"]] = ["VOID", 0.0]
            continue
        line = float(r.line)
        won = v > line if r.side == "over" else v < line
        push = v == line
        res = "P" if push else ("W" if won else "L")
        profit = np.nan
        if pd.notna(r.price):
            profit = 0.0 if push else (decimal(float(r.price)) - 1 if won else -1.0)
        df.loc[i, ["result", "final", "profit"]] = [res, v, profit]
    save(df)
    return df


def report(df: pd.DataFrame | None = None) -> str:
    df = load() if df is None else df
    d = df[df.result.isin(["W", "L", "P"])]
    if d.empty:
        return "No graded picks yet."
    lines = []
    def block(title, by):
        g = d.groupby(by).agg(n=("result", "size"), w=("result", lambda s: (s == "W").sum()),
                              units=("profit", lambda s: s.sum(min_count=1)),
                              priced=("profit", lambda s: s.notna().sum()))
        g["hit%"] = (100 * g.w / g.n).round(0)
        g["roi%"] = (100 * g.units / g.priced.replace(0, np.nan)).round(1)
        lines.append(f"\n{title}\n" + g[["n", "w", "hit%", "units", "roi%"]].to_string())
    block("By kind", "kind")
    block("By sport", "sport")
    block("By stat", "stat")
    block("By kind and side", ["kind", "side"])
    voids = (df.result == "VOID").sum()
    lines.append(f"\nVoided (player didn't play): {voids}")
    return "\n".join(lines)
