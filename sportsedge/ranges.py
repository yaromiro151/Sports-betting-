"""Floors and ceilings for tonight's players (Dec 30 variability study; history/analysis/variability-2026-12-30/findings.md).

DK's line is the best single guess of the middle of a player's night, so each range is centered on DK's own line and no-vig
price. The width is the game-to-game swing measured on real results. Fitted on the DK lines of Nov 25 - Dec 12, checked on
Dec 13-29 (5,341 lines): results landed under the 10 / 25 / 50 / 75 / 90% marks 10 / 25 / 51 / 76 / 91% of the time.

It describes how much a player swings. It doesn't find an edge: nothing in the study beat DK's price. For information only:
no pick, stake or gate reads this file. High rungs run a little rich: said 24-25%, happened 21-23%.

    python -m sportsedge.ranges 2026-12-30              # newest board of the day: floor (80%+), DK line, ceiling (20%)
    python -m sportsedge.ranges 2026-12-30 PHI,PHX      # some teams only
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy.stats import nbinom

from . import config
from .pricing import implied_prob

SPREAD = {"pts": 0.133, "reb": 0.051, "ast": 0.043, "3pm": 0.062}      # variance = mean + k * mean^2
FLOOR_P, CEIL_P = 0.80, 0.20
_MU = np.concatenate([np.arange(0.05, 12, 0.02), np.arange(12, 60, 0.05)])


def chance(mean: float, stat: str, rung: int) -> float:
    """Chance of `rung` or more."""
    r = 1 / SPREAD[stat]
    return float(nbinom.sf(rung - 1, r, r / (r + mean)))


def center(line: float, over: float, under: float, stat: str) -> float:
    """The average that makes his chance of clearing DK's line equal to DK's no-vig price."""
    po, pu = implied_prob(over), implied_prob(under)
    r = 1 / SPREAD[stat]
    return float(np.interp(po / (po + pu), nbinom.sf(np.floor(line), r, r / (r + _MU)), _MU))


def player_range(line: float, over: float, under: float, stat: str) -> dict:
    """floor = the most he reaches at least 80% of the time (0 = no floor); ceiling = the first number he reaches 20% of
    the time or less."""
    m = center(line, over, under, stat)
    ks = np.arange(1, int(m * 3) + 8)
    p = np.array([chance(m, stat, int(k)) for k in ks])
    fl = ks[p >= FLOOR_P]
    cl = ks[p <= CEIL_P]
    return dict(mean=round(m, 1), floor=int(fl[-1]) if len(fl) else 0, floor_p=float(p[p >= FLOOR_P][-1]) if len(fl) else 1.0,
                ceiling=int(cl[0]), ceiling_p=float(p[p <= CEIL_P][0]))


def table(board: pd.DataFrame) -> pd.DataFrame:
    b = board.dropna(subset=["line", "over", "under"])
    b = b[b.stat.isin(SPREAD)]
    r = pd.DataFrame([player_range(x.line, x.over, x.under, x.stat) for x in b.itertuples()], index=b.index)
    out = pd.concat([b.assign(game=b.away + " @ " + b.home)[["commence", "game", "player", "stat", "line", "over", "under"]], r], axis=1)
    return out.sort_values(["commence", "game", "player", "stat"]).reset_index(drop=True)


def newest_board(day: str):
    """The day's latest saved DK board: the newest pre-tip one, else the morning one (as in MISTAKES #74 / #76)."""
    pre = sorted(config.DATA_DIR.glob(f"props_{day}-pretip*.csv"), key=lambda f: (len(f.stem), f.stem))
    f = pre[-1] if pre else config.DATA_DIR / f"props_{day}.csv"
    return f if f.exists() else None


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    f = newest_board(argv[0])
    if f is None:
        raise SystemExit(f"no DK board saved for {argv[0]}")
    b = pd.read_csv(f)
    if len(argv) > 1:
        t = {x.strip().upper() for x in argv[1].split(",")}
        b = b[b.home.isin(t) | b.away.isin(t)]
    t = table(b)
    print(f"{f.name}: floor = reaches it 80%+ of the time, ceiling = 20% or less. Information only, no edge claimed.")
    for g, x in t.groupby("game", sort=False):
        print("\n" + g)
        for r in x.itertuples():
            print(f"  {r.player:26s} {r.stat:4s} floor {r.floor:>2} ({r.floor_p:.0%})  line {r.line:>4}  ceiling {r.ceiling:>2} ({r.ceiling_p:.0%})")


if __name__ == "__main__":
    main()
