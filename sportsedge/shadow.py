"""Shadow log: NBA assists and rebounds overs where the model is 20%+ above DK's line (no bets).

Dec 14 (user OK; history/analysis/market-gap-2026-12-14): on 17 slates the market was calibrated and our model was
not, except possibly here. Assists overs with the model 20%+ above the line hit 58% (market 53%, +2% at DK, 288
props); rebounds overs with a 20%+ gap and no hot run or injury boost hit 61% (+8%, 75 props). Too few to bet on.
This logs every such over from the daily priced board, grades it from box scores the next morning, and reports the
record. Nothing here is a bet: revisit after 100 more graded rows.

    python -m sportsedge.shadow log 2026-12-15     # after the board is priced (data/priced_<date>.csv)
    python -m sportsedge.shadow grade              # morning review
    python -m sportsedge.shadow report
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "history" / "shadow_gap_overs.csv"
STATS = ("ast", "reb")
GAP = 1.2            # model mean at 1.2x+ the line
CLEAN_USAGE = 1.05   # "clean" = no big injury boost ...
CLEAN_HOT = 1.25     # ... and last 5 under 1.25x the season
REVISIT = 100        # graded rows before this is judged
CLOSED = "2026-12-27"  # user OK, decision 1: 286 graded, 50.0% against a 57.2% break-even, -12.5%. No new rows
COLS = ["date", "game", "player", "team", "stat", "line", "over", "under", "mu", "season", "l5", "usage",
        "model_over", "cons_over", "gap", "clean", "actual", "result", "profit"]


def select(priced: pd.DataFrame, day: str) -> pd.DataFrame:
    """The board's assists/rebounds overs with mu at GAP x the line or more."""
    d = priced[priced.stat.isin(STATS) & priced.line.gt(0) & priced.over.notna()].copy()
    d["gap"] = (d.mu / d.line).round(3)
    d = d[d.gap >= GAP]
    usage = d.get("usage_raw", d.get("usage", pd.Series(1.0, index=d.index))).fillna(1.0)
    hot = d.l5 / d.season.replace(0, np.nan)
    d["clean"] = (usage < CLEAN_USAGE) & ~(hot >= CLEAN_HOT)
    d["date"] = day
    d["game"] = d.get("matchup", "")
    d["usage"] = usage
    if "cons_over" not in d:
        d["cons_over"] = np.nan
    for c in ("actual", "result", "profit"):
        d[c] = np.nan
    return d[COLS].reset_index(drop=True)


def load() -> pd.DataFrame:
    d = pd.read_csv(PATH) if PATH.exists() else pd.DataFrame(columns=COLS)
    d["result"] = d["result"].astype(object)     # all-blank before grading reads back as float
    return d


def log(priced: pd.DataFrame, day: str) -> pd.DataFrame:
    """Append the day's rows (once per date, player and stat) and return them."""
    new = select(priced, day)
    old = load()
    allr = pd.concat([old, new], ignore_index=True) if len(old) else new
    allr = allr.drop_duplicates(["date", "player", "stat"], keep="first")
    PATH.parent.mkdir(parents=True, exist_ok=True)
    allr.to_csv(PATH, index=False)
    return new


def grade(box: pd.DataFrame) -> pd.DataFrame:
    """Fill actual / result (W, L, V for a DNP or a push) / profit per $1 at DK's over price."""
    from .pricing import decimal
    from .props import _norm
    d = load()
    if d.empty:
        return d
    b = box.assign(_n=box.player.map(_norm))
    for i, r in d[d.result.isna()].iterrows():
        g = b[(b._n == _norm(r.player)) & (b.game_date == r.date)]
        if g.empty:
            continue                      # not played yet, or the box isn't loaded
        if float(g["min"].sum()) <= 0:
            d.loc[i, ["result", "profit"]] = ["V", 0.0]
            continue
        a = float(g[r.stat].sum())
        res = "V" if a == r.line else ("W" if a > r.line else "L")
        d.loc[i, ["actual", "result", "profit"]] = [a, res, round(decimal(r.over) - 1, 3) if res == "W"
                                                     else (-1.0 if res == "L" else 0.0)]
    d.to_csv(PATH, index=False)
    return d


def report(d: pd.DataFrame | None = None) -> pd.DataFrame:
    """Hit rate, the market's and model's average chance, and return per $1, by stat and clean/not."""
    d = load() if d is None else d
    g = d[d.result.isin(["W", "L"])].copy()
    if g.empty:
        return pd.DataFrame()
    g["hit"] = (g.result == "W").astype(float)
    out = (g.groupby(["stat", "clean"]).agg(n=("hit", "size"), hit=("hit", "mean"), model=("model_over", "mean"),
                                             market=("cons_over", "mean"), roi=("profit", "mean"))
           .round(3).reset_index())
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "log":
        day = sys.argv[2]
        if CLOSED and day >= CLOSED:
            print(f"shadow: closed {CLOSED} (not a bet: 50.0% against a 57.2% break-even on 286); nothing logged")
            sys.exit(0)
        rows = log(pd.read_csv(ROOT / "data" / f"priced_{day}.csv"), day)
        print(f"shadow: {len(rows)} assists/rebounds overs at {GAP}x+ the line logged for {day}")
    elif cmd == "grade":
        from .props import load_boxscores
        d = grade(load_boxscores(2027))
        print(f"shadow: {d.result.isin(['W', 'L']).sum()} graded of {len(d)} (revisit at {REVISIT})")
    print(report().to_string(index=False))
