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


def gate_live(picks: pd.DataFrame, snapshot: str, gate=None) -> pd.DataFrame:
    """Run the live gate on live picks priced from `snapshot` and add the verdicts to
    history/preflight/<date>-live-<snapshot>.csv (appended to an earlier run on the same snapshot).

    MISTAKES #48 (Dec 13): the user asked for halftime props with "no blocks", and all 20 NFL live picks were logged
    with `ungated_ok`, so the gate never ran. Its verdicts (a stale row under Bijan's under, a questionable Deebo,
    Keenan Allen's shrunken role, Darnold's and Kaleb Johnson's tiny rushing lines) were neither named to the user nor on the record. "No
    blocks" overrides the verdicts; it doesn't skip the record. `gate(date, wx, extra_csv, live_csv)` defaults to
    `preflight.run`."""
    import tempfile
    from pathlib import Path
    from . import preflight as PF
    gate = gate or PF.run
    picks = pd.DataFrame(picks)
    out = []
    for d, g in picks.groupby("date"):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "picks.csv"
            g[["sport", "game", "player", "stat", "side", "line"]].to_csv(f, index=False)
            r = gate(d, None, str(f), snapshot)
        if "source" in r.columns:
            r = r[r.source == "extra"]
        path = PF.out_path(d, live_csv=snapshot)
        if path.exists():
            r = pd.concat([pd.read_csv(path), r], ignore_index=True).drop_duplicates(
                ["player", "stat", "side", "line"], keep="last")
        path.parent.mkdir(parents=True, exist_ok=True)
        r.to_csv(path, index=False)
        out.append(r)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def log(rows: list[dict] | pd.DataFrame, ungated_ok: bool | str = False, live_snapshot: str | None = None,
        gate=None) -> pd.DataFrame:
    """Add picks (skips exact duplicates of date/sport/kind/player/stat/side/line).

    Live picks must have gone through the live gate first (`preflight --live <snapshot> --csv <picks>`, which writes
    history/preflight/<date>-live-*.csv). MISTAKES #39 (Dec 12): a halftime parlay was sent "with a manual check only";
    the gate would have BLOCKed both legs. A gated pick logs whatever its verdict (a BLOCK the user overrides is his
    call); an ungated one raises.

    `live_snapshot`: the snapshot the live picks were priced from. They are gated here first (`gate_live`) and the
    verdicts printed, so a user override ("no blocks") goes on the record with the BLOCKs it overrides (MISTAKES #48).
    `ungated_ok`: only when there is no snapshot to gate against. Give the reason as a string; it is saved to
    history/preflight/<date>-ungated.csv, and the morning re-run still lists the picks as UNGATED."""
    df = load()
    new = pd.DataFrame(rows).reindex(columns=COLS)
    if ungated_ok is True or (ungated_ok is not False and not str(ungated_ok).strip()):
        raise ValueError("ungated_ok needs the reason as a string (MISTAKES #48), e.g. ungated_ok='no live snapshot "
                         "saved'. A user override isn't a reason to skip the gate: pass live_snapshot=<snapshot csv> "
                         "and the verdicts are recorded and printed")
    if live_snapshot is not None and (new.kind == "live").any():
        v = gate_live(new[new.kind == "live"], live_snapshot, gate)
        for r in v.itertuples(index=False):
            print(f"GATE {r.verdict}: {r.player} {r.side} {r.line:g} {r.stat} | {r.reasons}")
    if ungated_ok and (new.kind == "live").any():
        from . import preflight as PF
        lv = new[new.kind == "live"]
        for d, g in lv.groupby("date"):
            path = PF.ROOT / f"history/preflight/{d}-ungated.csv"
            rec = g[["date", "sport", "game", "player", "stat", "side", "line"]].assign(reason=str(ungated_ok))
            if path.exists():
                rec = pd.concat([pd.read_csv(path), rec], ignore_index=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            rec.to_csv(path, index=False)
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
    # MISTAKES #47 (Dec 13): an NFL VOID graded from ESPN's box can be a player who played without a stat (Kaleb
    # Johnson, 2 offensive snaps, O2.5 rush yds: DK settles that as a loss). ESPN lists only players with a stat; once
    # nflverse posts the week, its snap counts add a zero row for him (`nflprops.weekly`), so NFL VOIDs are re-checked.
    todo = df[df.result.isna() | ((df.sport == "nfl") & (df.result == "VOID"))]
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
