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
        "result", "final", "profit", "placed", "logged_at"]
# placed: True when the pick was kept (bet), False when it was dropped at the pre-tip check, blank before
# Dec 4 (not recorded). logged_at: UTC time the pick was logged (blank before Dec 6).
NFL_STAT = {"pass_yds": "pass_yds", "rush_yds": "rush_yds", "rec_yds": "rec_yds", "rec": "rec",
            "anytime_td": "tds", "pass_att": "attempts", "pass_cmp": "completions", "pass_int": "ints",
            "pass_tds": "pass_tds", "rush_att": "carries"}


def load() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(PATH).reindex(columns=COLS)
    df["placed"] = df["placed"].astype(object)
    df["logged_at"] = df["logged_at"].astype(object)
    return df


def save(df: pd.DataFrame) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    df[COLS].to_csv(PATH, index=False)


def log(rows: list[dict] | pd.DataFrame, ungated_ok: bool = False) -> pd.DataFrame:
    """Add picks (skips exact duplicates of date/sport/kind/player/stat/side/line).

    Live picks must have gone through the live gate first (`preflight --live <snapshot> --csv <picks>`, which writes
    history/preflight/<date>-live-*.csv). MISTAKES #39 (Dec 12): a halftime parlay was sent "with a manual check only";
    the gate would have BLOCKed both legs. A gated pick logs whatever its verdict (a BLOCK the user overrides is his
    call); an ungated one raises unless `ungated_ok=True` (say why in the commit)."""
    df = load()
    new = pd.DataFrame(rows).reindex(columns=COLS)
    if not ungated_ok and (new.kind == "live").any():
        from .preflight import ungated_live
        for d in new[new.kind == "live"].date.unique():
            ug = ungated_live(d, new)
            if not ug.empty:
                names = ", ".join(f"{r.player} {r.side} {r.line:g} {r.stat}" for r in ug.itertuples(index=False))
                raise ValueError(f"live pick(s) not gated: {names}. Run `python -m sportsedge.preflight {d} --live "
                                 "<snapshot> --csv <picks>` first (MISTAKES #39)")
    from datetime import datetime, timezone
    new["placed"] = new["placed"].fillna(True)
    new["logged_at"] = new["logged_at"].fillna(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
    key = ["date", "sport", "kind", "player", "stat", "side", "line"]
    if not df.empty:
        seen = set(map(tuple, df[key].astype(str).values))
        new = new[[tuple(map(str, r)) not in seen for r in new[key].values]]
    df = pd.concat([df, new], ignore_index=True)
    save(df)
    return df


def set_placed(date: str, player: str, stat: str, placed: bool) -> None:
    """Mark a logged pick as kept (True) or dropped at the pre-tip check (False)."""
    df = load()
    m = (df.date == date) & (df.player.map(_norm) == _norm(player)) & (df.stat == stat) & (df.kind != "live")
    df.loc[m, "placed"] = placed
    save(df)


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
    # nflverse lags a day: fill finished games from ESPN's box scores
    from .nfllive import live_state
    live_cols = {"pass_cmp": "completions", "pass_att": "attempts", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
                 "pass_int": "ints", "rush_att": "carries", "rush_yds": "rush_yds", "rec": "rec",
                 "rec_yds": "rec_yds", "anytime_td": "tds"}
    for g in games[(games.game_date == date) & games.espn_id.notna()].itertuples(index=False):
        try:
            game, now = live_state(str(g.espn_id))
        except Exception:
            continue
        if "Final" not in str(game.get("detail", "")):
            continue
        for r in now.itertuples(index=False):
            for k, col in live_cols.items():
                key = (_norm(r.player), k)
                if key not in out and hasattr(r, col):
                    v = float(getattr(r, col))
                    out[key] = (1.0 if v > 0 else 0.0) if k == "anytime_td" else v
    return out


ESPN_FIX = {"WSH": "WAS", "LAR": "LA"}    # NFL only: nflverse names; NBA picks keep ESPN's (WSH @ NY)


def final_games(sport: str, date: str) -> set:
    """Games ("AWAY @ HOME") that ESPN lists as finished on that date. Picks from other games wait."""
    from .sources.espn import get_json
    path = "basketball/nba" if sport == "nba" else "football/nfl"
    try:
        data = get_json(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={date.replace('-', '')}")
    except Exception:
        return set()
    out = set()
    for e in data.get("events", []):
        if not e.get("status", {}).get("type", {}).get("completed"):
            continue
        fix = ESPN_FIX if sport == "nfl" else {}
        t = {c["homeAway"]: fix.get(c["team"]["abbreviation"], c["team"]["abbreviation"])
             for c in e["competitions"][0]["competitors"]}
        out.add(f"{t['away']} @ {t['home']}")
    return out


def grade() -> pd.DataFrame:
    df = load()
    df["result"] = df["result"].astype(object)
    df["final"] = pd.to_numeric(df["final"], errors="coerce")
    df["profit"] = pd.to_numeric(df["profit"], errors="coerce")
    todo = df[df.result.isna()]
    cache, done = {}, {}
    for i, r in todo.iterrows():
        k = (r.sport, r.date)
        if k not in done:
            done[k] = final_games(r.sport, r.date)
        if isinstance(r.game, str) and r.game.split(" (")[0] not in done[k]:
            continue                                   # game not finished: never void it early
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
