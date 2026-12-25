"""Dec 25 review (proposal 7): what the learned weight (0.10) did on the two Dec 24 NFL boards (TNF HOU @ PHI).
Counts the sides staking.single would stake ($1+) at 0.20 and at 0.10 on the 11:47 board and the pre-kick board, grades
them as if bet from the ESPN box (nfl_box_phi_dec24.csv; Boutte played 21 snaps with no target = 0), then re-runs the
gate on the 0.20-staked sides at a real 0.20 weight: MODEL_WEIGHT=0.2 and preflight.run(date, {"PHI"}, csv,
nfl_board=...), which returns the verdicts without writing any preflight record. The news checks read ESPN as of this
morning, not last night. Same blend, Kelly fraction, caps and $500 bankroll as staking.single.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-25/weight_effect.py"""
import os
import re
import subprocess
import sys
import numpy as np
import pandas as pd

A = "history/analysis/review-2026-12-25"
SCR = os.environ.get("SCRATCH", "/tmp")
if os.environ.get("REGATE"):                  # child process: the gate at MODEL_WEIGHT=0.2
    from sportsedge import preflight
    csv, nb = sys.argv[1], sys.argv[2]
    df = preflight.run("2026-12-24", {"PHI"}, csv, nfl_board=nb)
    df = df[df.source == "extra"]
    df[["player", "stat", "side", "line", "verdict", "reasons"]].to_csv(csv.replace(".csv", "_gated.csv"), index=False)
    sys.exit(0)

from sportsedge import staking, props
from sportsedge.pricing import implied_prob

NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
box = pd.read_csv(f"{A}/nfl_box_phi_dec24.csv")
box["k"] = box.player.map(key)
box = box.drop_duplicates("k").set_index("k")


def final(player, stat):
    k = key(player)
    if k in box.index:
        return float(box.loc[k][NFLMAP[stat]])
    return 0.0 if k == "kayshonboutte" else np.nan


def stake(model_p, price, other, side, w):
    p = w * model_p + (1 - w) * staking.fair_prob(price, other if other == other else None)
    cap = staking.CAP_PREGAME_UNDER if side == "under" else staking.CAP_SINGLE
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), cap) * staking.BANKROLL)


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_colwidth", 110)
for tag, f in [("11:47", "data/nfl_priced_2026-12-24.csv"), ("pre-kick", "data/nfl_priced_2026-12-24-pretip.csv")]:
    b = pd.read_csv(f)
    rows = []
    for r in b.itertuples():
        for side in ("over", "under"):
            price, other = getattr(r, side), (r.under if side == "over" else r.over)
            if pd.isna(price) or (r.stat == "anytime_td" and side == "under"):
                continue
            mp = r.model_over if side == "over" else 1 - r.model_over
            v = final(r.player, r.stat)
            won = np.nan if v != v or v == r.line else ((v > r.line) if side == "over" else (v < r.line))
            rows.append(dict(game=r.game, team=r.team, player=r.player, stat=r.stat, side=side, line=r.line,
                             price=price, model_p=mp, raw_edge=mp - staking.fair_prob(price, other if other == other else None),
                             s20=stake(mp, price, other, side, .2), s10=stake(mp, price, other, side, .1),
                             final=v, won=won, units=np.nan if won != won else profit(price, bool(won))))
    s = pd.DataFrame(rows)
    x = s[s.s20 > 0].sort_values("raw_edge", ascending=False).copy()
    g = x[x.won.notna()]
    print(f"\n{tag} ({f}): {len(b)} props, {len(s)} sides; staked at 0.20: {len(x)} (${int(x.s20.sum())}), "
          f"at 0.10: {int((s.s10 > 0).sum())} (${int(s.s10.sum())})")
    print(f"  0.20-staked sides as if bet (1u each): {int(g.won.sum())}-{int((1 - g.won).sum())}, {g.units.sum():+.2f}u; "
          f"in $ at the 0.20 stakes: {(g.units * g.s20).sum():+.2f} on ${int(g.s20.sum())}")
    y = s[s.s10 > 0]
    gy = y[y.won.notna()]
    print(f"  0.10-staked sides: {int(gy.won.sum())}-{int((1 - gy.won).sum())}, {gy.units.sum():+.2f}u, "
          f"{(gy.units * gy.s10).sum():+.2f} $ on ${int(gy.s10.sum())}")
    csv = f"{SCR}/w20_{tag.replace(':', '').replace('-', '')}.csv"
    x.assign(sport="nfl")[["sport", "game", "team", "player", "stat", "side", "line"]].to_csv(csv, index=False)
    subprocess.run([sys.executable, __file__, csv, f], check=True,
                   env={**os.environ, "REGATE": "1", "MODEL_WEIGHT": "0.2"})
    gt = pd.read_csv(csv.replace(".csv", "_gated.csv"))
    x = x.merge(gt, on=["player", "stat", "side", "line"], how="left")
    x["blocks"] = x.reasons.fillna("").map(lambda t: "; ".join(re.sub(r"BLOCK: ", "", p).split(":")[0]
                                                               for p in t.split(" | ") if p.startswith("BLOCK")))
    print(f"  re-gated at 0.20: {x.verdict.value_counts().to_dict()}")
    ok = x[x.verdict != "BLOCK"]
    go = ok[ok.won.notna()]
    print(f"  sides a 0.20 gate passes (not BLOCK): {len(ok)}: {int(go.won.sum())}-{int((1 - go.won).sum())}, "
          f"{go.units.sum():+.2f}u, {(go.units * go.s20).sum():+.2f} $ on ${int(go.s20.sum())}")
    for lab, pat in [("weather", r"BLOCK: weather at"), ("QB change", r"BLOCK: (?:QB change|rule: QB change)"),
                     ("TD single", r"TD = single only"), ("raw edge", r"BLOCK: raw edge"),
                     ("market check", r"BLOCK: market check"), ("line vs season", r"BLOCK: line .* vs season"),
                     ("model vs line", r"BLOCK: model .* vs line"), ("bet type off", r"bet type is off"),
                     ("player Out", r"BLOCK: player is Out")]:
        z = x[x.reasons.fillna("").str.contains(pat, regex=True)]
        zg = z[z.won.notna()]
        print(f"    carrying {lab}: {len(z)}, {int(zg.won.sum())}-{int((1 - zg.won).sum())}, {zg.units.sum():+.2f}u")
    print(x[["player", "stat", "side", "line", "price", "model_p", "raw_edge", "s20", "s10", "final", "won", "units",
             "verdict", "blocks"]].round(3).to_string(index=False))
