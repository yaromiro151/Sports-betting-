"""Dec 24 review: what the learned weight (0.10) did on the Dec 23 boards. Counts the sides `staking.single` would stake
($1+) at 0.20 and at 0.10 on the 11:47 board and the pre-tip board, grades them as if bet from the ESPN box, and flags
which of them preflight's raw-edge BLOCK would stop anyway (overs 15%+ against no-vig, NBA unders 20%+ against the
vigged price). Same blend, Kelly fraction, caps and $500 bankroll as staking.single, explicit weight.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-24/weight_effect.py"""
import numpy as np
import pandas as pd
from sportsedge import staking, props
from sportsedge.pricing import implied_prob
import json

OFF = json.load(open("history/learned.json"))["disabled"]

box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-23"]
FINAL = {props._norm(r["player"]): r for r in box.to_dict("records")}


def stake(model_p, price, other, side, w):
    p = w * model_p + (1 - w) * staking.fair_prob(price, other if other == other else None)
    cap = staking.CAP_PREGAME_UNDER if side == "under" else staking.CAP_SINGLE
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), cap) * staking.BANKROLL)


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


for f in ["data/priced_2026-12-23.csv", "data/priced_2026-12-23-pretip.csv"]:
    b = pd.read_csv(f)
    rows = []
    for r in b.itertuples():
        fin = FINAL.get(props._norm(r.player))
        for side in ("over", "under"):
            price, other = getattr(r, side), (r.under if side == "over" else r.over)
            if pd.isna(price):
                continue
            mp = r.model_over if side == "over" else 1 - r.model_over
            v = np.nan if fin is None or fin["min"] == 0 else float(fin[r.stat])
            won = np.nan if v != v else ((v > r.line) if side == "over" else (v < r.line))
            raw = mp - staking.fair_prob(price, other)
            rows.append(dict(player=r.player, stat=r.stat, side=side, line=r.line, price=price, model_p=mp, raw_edge=raw,
                             raw_block=(raw >= 0.15) if side == "over" else (mp - implied_prob(price) >= 0.20),
                             s20=stake(mp, price, other, side, .2), s10=stake(mp, price, other, side, .1), final=v, won=won,
                             units=np.nan if won != won else profit(price, bool(won))))
    s = pd.DataFrame(rows)
    print(f"\n{f}: {len(b)} props, {len(s)} sides; staked at 0.20: {int((s.s20 > 0).sum())}, at 0.10: {int((s.s10 > 0).sum())}")
    x = s[s.s20 > 0].sort_values("raw_edge", ascending=False)
    g = x[x.won.notna()]
    print(f"  0.20-staked sides as if bet (1u each): {int(g.won.sum())}-{int((1 - g.won).sum())}, {g.units.sum():+.2f}u; "
          f"raw-edge BLOCKed anyway: {int(x.raw_block.sum())} of {len(x)}")
    nb = g[~g.raw_block.astype(bool)]
    print(f"  of those, not raw-edge BLOCKed: {len(nb)}, {int(nb.won.sum())}-{int((1 - nb.won).sum())}, {nb.units.sum():+.2f}u")
    off = x.apply(lambda r: [ "nba", r.stat, r.side] in OFF, axis=1)
    c = x[~off & ~x.raw_block.astype(bool) & x.won.notna()]
    print(f"  clear both the raw-edge BLOCK and the bet-type switches ({OFF}): {len(c)}, "
          f"{int(c.won.sum())}-{int((1 - c.won).sum())}, {c.units.sum():+.2f}u: {list(zip(c.player, c.stat, c.side, c.line))}")
    print(x[["player", "stat", "side", "line", "price", "model_p", "raw_edge", "raw_block", "s20", "s10", "final", "won",
             "units"]].round(3).to_string(index=False))
