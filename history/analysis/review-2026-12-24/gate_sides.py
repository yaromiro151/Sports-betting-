"""Dec 24 review: the Dec 23 pregame gate sides (11:47 and pre-tip preflight files), graded as if bet at the price on
the board each gate read, with the coded stake at 0.10 and 0.20 (same formula as weight_effect.py).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-24/gate_sides.py"""
import numpy as np
import pandas as pd
from sportsedge import props, staking

box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-23"]
FINAL = {props._norm(r["player"]): r for r in box.to_dict("records")}


def stake(mp, price, other, side, w):
    p = w * mp + (1 - w) * staking.fair_prob(price, other)
    cap = staking.CAP_PREGAME_UNDER if side == "under" else staking.CAP_SINGLE
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), cap) * staking.BANKROLL)


rows = []
for tag, f in [("11:47", "history/preflight/2026-12-23-extra-daily1223.csv"),
               ("pre-tip", "history/preflight/2026-12-23-extra-pretip1223.csv")]:
    g = pd.read_csv(f)
    for r in g.itertuples():
        b = pd.read_csv(f"data/{r.board}")
        q = b[(b.player == r.player) & (b.stat == r.stat) & (b.line == r.line)].iloc[0]
        price, other = (q.over, q.under) if r.side == "over" else (q.under, q.over)
        mp = q.model_over if r.side == "over" else 1 - q.model_over
        fin = FINAL.get(props._norm(r.player))
        v = float(fin[r.stat]) if fin is not None else np.nan
        won = (v > r.line) if r.side == "over" else (v < r.line)
        rows.append(dict(gate=tag, player=r.player, stat=r.stat, side=r.side, line=r.line, price=price,
                         model_p=round(mp, 3), s10=stake(mp, price, other, r.side, .1),
                         s20=stake(mp, price, other, r.side, .2), final=v, min=fin["min"] if fin is not None else np.nan,
                         won=won, units=-1.0 if not won else (price / 100 if price > 0 else 100 / -price)))
d = pd.DataFrame(rows)
d["dollars_010"] = d.s10 * d.units
print(d.round(2).to_string(index=False))
for t, x in d.groupby("gate", sort=False):
    print(f"{t}: {int(x.won.sum())}-{int((~x.won).sum())}, {x.units.sum():+.2f}u, at the 0.10 stakes ${x.dollars_010.sum():+.2f} "
          f"on ${x.s10.sum()}")
