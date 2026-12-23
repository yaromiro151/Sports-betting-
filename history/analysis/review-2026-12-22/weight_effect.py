"""Dec 22 review: what the weekly learn's model weight cut (0.20 -> 0.10 on Dec 21) did to the number of staked sides.
For each 11:47 board (NBA + NFL), count the sides `staking.single` gives a stake of $1+ at weight 0.20 and at 0.10
(the same blend, Kelly fraction, caps and $500 bankroll as staking.single; explicit weight instead of learned.json).
The 11:47 boards: Dec 16-17 data/priced_<date>.csv; Dec 18-19 the review copies (priced_1649 / priced_1648; the data/
file is the pre-tip board); Dec 20-21 data/priced_<date>.csv. NFL: data/nfl_priced_<date>.csv where it exists.
Also the gate's own counts (history/preflight/<date>-extra-daily*.csv rows) and how the Dec 6-20 graded NBA BLOCK / WARN
sides (the Dec 21 review's blocked_alltime_nba.csv) would have fared had they been filtered at 0.10.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/weight_effect.py"""
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import staking
from sportsedge.pricing import implied_prob

NBA = {"2026-12-16": "data/priced_2026-12-16.csv", "2026-12-17": "data/priced_2026-12-17.csv",
       "2026-12-18": "history/analysis/review-2026-12-19/priced_1649.csv",
       "2026-12-19": "history/analysis/review-2026-12-20/priced_1648.csv",
       "2026-12-20": "data/priced_2026-12-20.csv", "2026-12-21": "data/priced_2026-12-21.csv"}


def stake(model_p, price, other, side, w):
    if price != price or model_p != model_p:
        return 0
    p = w * model_p + (1 - w) * staking.fair_prob(price, other if other == other else None)
    cap = staking.CAP_PREGAME_UNDER if side == "under" else staking.CAP_SINGLE
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), cap) * staking.BANKROLL)


def sides(b, sport):
    rows = []
    for r in b.itertuples():
        for side in ("over", "under"):
            price = getattr(r, side)
            if pd.isna(price):
                continue
            other = r.under if side == "over" else r.over
            mp = r.model_over if side == "over" else 1 - r.model_over
            rows.append(dict(sport=sport, player=r.player, stat=r.stat, line=r.line, side=side, price=price,
                             model_p=mp, s20=stake(mp, price, other, side, 0.20), s10=stake(mp, price, other, side, 0.10),
                             raw_edge=mp - (staking.fair_prob(price, other) if pd.notna(other) else implied_prob(price) / staking.OVERROUND)))
    return pd.DataFrame(rows)


out = []
for d, f in NBA.items():
    parts = []
    if Path(f).exists():
        parts.append(sides(pd.read_csv(f), "nba"))
    nf = Path(f"data/nfl_priced_{d}.csv")
    if nf.exists():
        parts.append(sides(pd.read_csv(nf), "nfl"))
    s = pd.concat(parts, ignore_index=True)
    gate = sorted(Path("history/preflight").glob(f"{d}-extra-daily*.csv"))
    g = pd.read_csv(gate[0]) if gate else pd.DataFrame()
    for sp in ("nba", "nfl"):
        x = s[s.sport == sp]
        if len(x):
            out.append(dict(date=d, sport=sp, sides=len(x), staked_020=int((x.s20 > 0).sum()), staked_010=int((x.s10 > 0).sum()),
                            gate_rows=int((g.sport == sp).sum()) if len(g) else np.nan))
    if d == "2026-12-21":
        print("Dec 21 staked at 0.10:")
        print(s[s.s10 > 0][["sport", "player", "stat", "side", "line", "price", "model_p", "raw_edge", "s10", "s20"]].to_string(index=False))
        print("Dec 21 staked at 0.20 but not 0.10:", int(((s.s20 > 0) & (s.s10 == 0)).sum()))
        print(s[(s.s20 > 0) & (s.s10 == 0)].groupby(["sport", "stat", "side"]).size().to_string())
T = pd.DataFrame(out)
print(T.to_string(index=False))
tot = T.groupby(T.date == "2026-12-21")[["sides", "staked_020", "staked_010"]].sum()
print(tot)
for d_, x in T.groupby("date"):
    a = x[["sides", "staked_020", "staked_010"]].sum()
    print(d_, f"staked share at 0.20 {a.staked_020 / a.sides:.1%}, at 0.10 {a.staked_010 / a.sides:.1%}, "
              f"cut {1 - a.staked_010 / max(a.staked_020, 1):.0%}")
# what the learn intended: the fit's best weight (0.10, the floor) says the model's edge is mostly noise, so a side needs
# about twice the raw edge to earn the same stake. The raw edge (model minus DK's no-vig price) a side needs for a $1 stake
# and for the 1.5% shrunk-edge bar, at a few two-way prices, against preflight's raw-edge BLOCKs (overs 15% vs no-vig;
# NBA unders 20% vs the vigged price, about 22% vs no-vig at -110)
from sportsedge.preflight import MIN_SHRUNK_EDGE
for o, u in [(-110, -110), (-125, -105), (+120, -150)]:
    fair = staking.fair_prob(o, u)
    for w in (0.20, 0.10):
        need1 = next(e for e in np.arange(0, 0.8, 0.001) if stake(fair + e, o, u, "over", w) > 0)
        needbar = next(e for e in np.arange(0, 0.8, 0.001) if w * (fair + e) + (1 - w) * fair - implied_prob(o) >= MIN_SHRUNK_EDGE)
        print(f"over at {o:+d}/{u:+d}, weight {w:.2f}: $1 stake needs raw edge {need1:.1%} (no-vig), the 1.5% bar {needbar:.1%}")
# every NBA side on the Dec 16-21 11:47 boards with a stake at 0.10: how many sit under the raw-edge BLOCKs?
allb = []
for d, f in NBA.items():
    x = sides(pd.read_csv(f), "nba").assign(date=d)
    allb.append(x)
A = pd.concat(allb)
A["vig_edge"] = A.model_p - A.price.map(implied_prob)
A["raw_block"] = np.where(A.side == "over", A.raw_edge >= 0.15, A.vig_edge >= 0.20)
for w, col in [(0.20, "s20"), (0.10, "s10")]:
    st = A[A[col] > 0]
    print(f"NBA sides staked at {w:.2f}, Dec 16-21: {len(st)}; raw-edge BLOCKed {int(st.raw_block.sum())}; "
          f"under the raw-edge BLOCKs {int((~st.raw_block).sum())}")
