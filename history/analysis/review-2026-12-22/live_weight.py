"""Dec 22 review: what the learned weight 0.10 does to halftime stakes. staking.single(live=True) blends the live model with
DK's no-vig live price at the learned weight, so at 0.10 a playbook over needs about twice the model edge it needed at 0.20.
(1) Dec 21's four playbook overs (coded $0) at 0.20 and 0.10, with DK's other side from the snapshot.
(2) Every logged NBA live pick since Dec 10 (the halftime era), at 0.20 and 0.10, with DK's other side where the pick's
    snapshot row can be found (data/nba_live_<date>_*.csv, same player / stat / line / over price), else the typical
    margin (staking.OVERROUND). Record by whether 0.10 would still stake it.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/live_weight.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import staking, props

key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))


def stake(mp, price, other, w):
    p = w * mp + (1 - w) * staking.fair_prob(price, other)
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), staking.CAP_LIVE) * staking.BANKROLL)


s = pd.concat([pd.read_csv(f"data/nba_live_2026-12-21_{t}.csv") for t in ("r1", "r4")])
for p, st, ln in [("Grayson Allen", "pts", 15.5), ("LeBron James", "3pm", 4.5), ("LeBron James", "pts", 23.5),
                  ("Walker Kessler", "reb", 13.5)]:
    r = s[(s.player == p) & (s.stat == st) & (s.line == ln)].iloc[0]
    print(f"{p} {st} o{ln} ({r.over:+.0f}/{r.under:+.0f}, model {r.model_over:.3f}): $ at 0.20 {stake(r.model_over, r.over, r.under, .2)}, "
          f"at 0.10 {stake(r.model_over, r.over, r.under, .1)}")
P = pd.read_csv("history/prop_picks.csv")
P = P[(P.sport == "nba") & (P.kind == "live") & (P.date >= "2026-12-10") & P.result.isin(["W", "L"])].copy()
snaps = {}
for f in Path("data").glob("nba_live_2026-12-*.csv"):
    d = f.name[9:19]
    try:
        x = pd.read_csv(f, usecols=["player", "stat", "line", "over", "under"])
    except ValueError:
        continue
    snaps.setdefault(d, []).append(x.assign(k=x.player.map(key)))
rows = []
for r in P.itertuples():
    other = None
    for x in snaps.get(r.date, []):
        q = x[(x.k == key(r.player)) & (x.stat == r.stat) & (x.line == r.line) & (x.over == r.price)]
        if len(q) and pd.notna(q.iloc[0].under):
            other = float(q.iloc[0].under)
            break
    if r.side != "over" or pd.isna(r.model_p):
        continue
    rows.append(dict(date=r.date, player=r.player, stat=r.stat, line=r.line, price=r.price, model_p=r.model_p,
                     other=other, s20=stake(r.model_p, r.price, other, .2), s10=stake(r.model_p, r.price, other, .1),
                     result=r.result, profit=r.profit))
L = pd.DataFrame(rows)


def rec(x):
    return f"{int((x.result == 'W').sum())}-{int((x.result == 'L').sum())}, {x.profit.sum():+.2f}u (n {len(x)})"


print(f"\nlogged NBA live overs since Dec 10 with a model_p: {rec(L)}; DK other side found for {int(L.other.notna().sum())}")
print("  staked at 0.20:", rec(L[L.s20 > 0]), "| staked at 0.10:", rec(L[L.s10 > 0]), "| $0 at 0.10:", rec(L[L.s10 == 0]))
k = L[L.date >= "2026-12-17"]
print("  Dec 17 on:", rec(k), "| staked at 0.10:", rec(k[k.s10 > 0]))
print(L[L.date >= "2026-12-17"].to_string(index=False))
