"""Dec 26 review (pending decision 7): what the learned weight (0.10) did on the Dec 25 boards, NBA and NFL.
Counts the sides staking.single would stake ($1+) at 0.20 and at 0.10 on the 11:47 boards (data/priced_2026-12-25.csv,
data/nfl_priced_2026-12-25.csv) and the 19:00Z pre-tip boards (-pretip; later games only), grades them as if bet (NBA:
props.load_boxscores; NFL: the ESPN box from nfl_box.py, a player with a snap but no box line = 0, no snap = VOID), then
re-runs the gate on the 0.20-staked sides at a real 0.20 weight: MODEL_WEIGHT=0.2 and preflight.run(date, {"CHI"}, csv,
board=..., nfl_board=...), which returns the verdicts without writing any preflight record. The news checks read ESPN as of
this morning, not yesterday, and the NBA roster check reads today's rosters. Same blend, Kelly fraction, caps and $500
bankroll as staking.single.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/weight_effect.py"""
import os
import re
import subprocess
import sys
import numpy as np
import pandas as pd

A = "history/analysis/review-2026-12-26"
SCR = os.environ.get("SCRATCH", "/tmp")
if os.environ.get("REGATE"):                  # child process: the gate at MODEL_WEIGHT=0.2
    from sportsedge import preflight
    csv, nba_b, nfl_b = sys.argv[1], sys.argv[2], sys.argv[3]
    df = preflight.run("2026-12-25", {"CHI"}, csv, board=nba_b, nfl_board=nfl_b)
    df = df[df.source == "extra"]
    df[["player", "stat", "side", "line", "verdict", "reasons"]].to_csv(csv.replace(".csv", "_gated.csv"), index=False)
    sys.exit(0)

import nflreadpy as nfl
from sportsedge import staking, props

NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
nb = pd.read_csv(f"{A}/nfl_box_dec25.csv")
nb["k"] = nb.player.map(key)
nb = nb.drop_duplicates("k").set_index("k")
sn = nfl.load_snap_counts([2026]).to_pandas()
sn = sn[sn.game_id.isin(["2026_16_GB_CHI", "2026_16_BUF_DEN", "2026_16_LA_SEA"])]
ON = set(sn[(sn.offense_snaps.fillna(0) + sn.st_snaps.fillna(0)) > 0].player.map(key))
bx = props.load_boxscores(2027)
bx = bx[bx.game_date.astype(str) == "2026-12-25"].copy()
bx["k"] = bx.player.map(key)
bx = bx.drop_duplicates("k").set_index("k")


def final(sport, player, stat):
    k = key(player)
    if sport == "nba":
        if k not in bx.index or bx.loc[k]["min"] == 0:
            return np.nan
        return float(sum(float(bx.loc[k][s]) for s in stat.split("+")))
    if k in nb.index:
        return float(nb.loc[k][NFLMAP[stat]])
    return 0.0 if k in ON else np.nan


def stake(model_p, price, other, side, w):
    p = w * model_p + (1 - w) * staking.fair_prob(price, other if other == other else None)
    cap = staking.CAP_PREGAME_UNDER if side == "under" else staking.CAP_SINGLE
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), cap) * staking.BANKROLL)


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


pd.set_option("display.width", 260)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_colwidth", 100)
for tag, nba_f, nfl_f in [("11:47", "data/priced_2026-12-25.csv", "data/nfl_priced_2026-12-25.csv"),
                          ("pre-tip", "data/priced_2026-12-25-pretip.csv", "data/nfl_priced_2026-12-25-pretip.csv")]:
    rows = []
    for sport, f in (("nba", nba_f), ("nfl", nfl_f)):
        b = pd.read_csv(f)
        if sport == "nba":
            b = b.rename(columns={"matchup": "game"})
        for r in b.itertuples():
            for side in ("over", "under"):
                price, other = getattr(r, side), (r.under if side == "over" else r.over)
                if pd.isna(price) or (r.stat == "anytime_td" and side == "under"):
                    continue
                mp = r.model_over if side == "over" else 1 - r.model_over
                v = final(sport, r.player, r.stat)
                won = np.nan if v != v or v == r.line else ((v > r.line) if side == "over" else (v < r.line))
                rows.append(dict(sport=sport, game=r.game, team=r.team, player=r.player, stat=r.stat, side=side,
                                 line=r.line, price=price, model_p=mp,
                                 raw_edge=mp - staking.fair_prob(price, other if other == other else None),
                                 s20=stake(mp, price, other, side, .2), s10=stake(mp, price, other, side, .1),
                                 final=v, won=won, units=np.nan if won != won else profit(price, bool(won))))
    s = pd.DataFrame(rows)
    x = s[s.s20 > 0].sort_values(["sport", "raw_edge"], ascending=[True, False]).copy()
    csv = f"{SCR}/w20_{tag.replace(':', '').replace('-', '')}_1225.csv"
    x[["sport", "game", "team", "player", "stat", "side", "line"]].to_csv(csv, index=False)
    subprocess.run([sys.executable, __file__, csv, nba_f, nfl_f], check=True,
                   env={**os.environ, "REGATE": "1", "MODEL_WEIGHT": "0.2"})
    gt = pd.read_csv(csv.replace(".csv", "_gated.csv"))
    x = x.merge(gt, on=["player", "stat", "side", "line"], how="left")
    x["blocks"] = x.reasons.fillna("").map(lambda t: "; ".join(re.sub(r"BLOCK: ", "", p).split(":")[0]
                                                               for p in t.split(" | ") if p.startswith("BLOCK")))
    x.drop(columns=["reasons"]).to_csv(f"{A}/weight_effect_{tag.replace(':', '').replace('-', '')}.csv", index=False)
    print(f"\n== {tag} ({nba_f}, {nfl_f})")
    for sp in ("nba", "nfl"):
        ss, xx = s[s.sport == sp], x[x.sport == sp]
        g = xx[xx.won.notna()]
        y = ss[ss.s10 > 0]
        gy = y[y.won.notna()]
        ok = xx[xx.verdict != "BLOCK"]
        go = ok[ok.won.notna()]
        print(f"  {sp}: {len(ss)} sides; staked at 0.20: {len(xx)} (${int(xx.s20.sum())}), at 0.10: {len(y)} (${int(y.s10.sum())})")
        print(f"    0.20-staked as if bet: {int(g.won.sum())}-{int((1 - g.won).sum())}, {g.units.sum():+.2f}u, "
              f"{(g.units * g.s20).sum():+.2f} $ on ${int(g.s20.sum())}; without TDs: "
              f"{int(g[g.stat != 'anytime_td'].won.sum())}-{int((1 - g[g.stat != 'anytime_td'].won).sum())}, "
              f"{g[g.stat != 'anytime_td'].units.sum():+.2f}u")
        print(f"    0.10-staked as if bet: {int(gy.won.sum())}-{int((1 - gy.won).sum())}, {gy.units.sum():+.2f}u, "
              f"{(gy.units * gy.s10).sum():+.2f} $ on ${int(gy.s10.sum())}")
        print(f"    re-gated at 0.20: {xx.verdict.value_counts().to_dict()}; not BLOCK: {len(ok)}: "
              f"{int(go.won.sum())}-{int((1 - go.won).sum())}, {go.units.sum():+.2f}u, "
              f"{(go.units * go.s20).sum():+.2f} $ on ${int(go.s20.sum())}")
        if len(ok):
            print(ok[["game", "player", "stat", "side", "line", "price", "model_p", "raw_edge", "s20", "final", "won",
                      "units", "verdict"]].round(3).to_string(index=False))
    print(x[["sport", "player", "stat", "side", "line", "price", "model_p", "raw_edge", "s20", "s10", "final", "won",
             "units", "verdict", "blocks"]].round(3).to_string(index=False))
