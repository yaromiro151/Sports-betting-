"""Dec 31 review: grade the Dec 30 halftime snapshots, one per game: the last one (row1, 3, 4 and 5 have an earlier look too)
against the final ESPN box. Brier (live model vs DK no-vig), the coded playbook (on every row), props anyway (the
score-filter list), the $0 stakes at 0.10 and 0.20, rest of game / projection and minutes left. Pools Dec 16-30 (the
earlier reviews' halftime_graded.csv) for the live weight check.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-31/grade_halftime.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props, live, staking
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-31"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-30"].copy()
box["3pm"] = box["3pm"].astype(float)
FINAL = {props._norm(r["player"]): r for r in box[["player", "pts", "reb", "ast", "3pm", "min"]].to_dict("records")}


def final(player, stat):
    r = FINAL.get(props._norm(player))
    return np.nan if r is None else float(sum(r[s] for s in stat.split("+")))


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


def novig(o, u):
    a, b = implied_prob(o), implied_prob(u)
    return a / (a + b)


def clock_left(game):
    m = re.search(r"\((\d+):(\d+) - 2nd", game)
    return np.nan if not m else int(m.group(1)) + int(m.group(2)) / 60


def stake(mp, price, other, w):
    p = w * mp + (1 - w) * staking.fair_prob(price, other)
    return round(min(staking.KELLY * staking.kelly_fraction(p, price), staking.CAP_LIVE) * staking.BANKROLL)


def prep(s):
    s["gname"] = s.game.str.split(" \\(").str[0]
    s["final"] = [final(p, st) for p, st in zip(s.player, s.stat)]
    s = s[s.final.notna()].copy()
    s["over_won"] = s.final > s.line
    s["dk_over"] = [novig(o, u) for o, u in zip(s.over, s.under)]
    s["over_profit"] = [profit(o, w) for o, w in zip(s.over, s.over_won)]
    s["under_profit"] = [profit(u, not w) for u, w in zip(s.under, s.over_won)]
    s["final_min"] = s.player.map(lambda p: FINAL.get(props._norm(p), {}).get("min", np.nan))
    s["q2_left"] = s.game.map(clock_left)
    return s


def keep(x, t):        # row4_late also has NY @ UTAH at 3:54 of the 2nd; its halftime look is row4_nyutah_ht
    return x[x.game.str.startswith("PHI @ PHX")] if t == "row4_late" else x


snaps = {t: prep(keep(pd.read_csv(f"data/nba_live_2026-12-30_{t}.csv").assign(file=t), t)) for t in
         ["row1_nodet_ht", "row2_wshtor", "row3_boschi_ht", "row4_late", "row4_nyutah_ht", "row5_hougs_ht"]}
for t, s in snaps.items():
    for g, x in s.groupby("game"):
        print(t, g, f"{x.q2_left.iloc[0]:.2f} min left")
cal = pd.concat(snaps.values(), ignore_index=True)
cal.to_csv(f"{OUT}/halftime_graded.csv", index=False)
ns = cal[~cal.stale.astype(bool)].copy()
print(f"\n{cal.gname.nunique()} games, {len(cal)} lines, {len(ns)} not stale")


def brier(x):
    return ((x.model_over - x.over_won) ** 2).mean(), ((x.dk_over - x.over_won) ** 2).mean()


bm, bd = brier(ns)
print(f"Brier model {bm:.4f} DK {bd:.4f}; claimed model {ns.model_over.mean():.3f} DK {ns.dk_over.mean():.3f} "
      f"actual {ns.over_won.mean():.3f}")
for g, x in ns.groupby("gname"):
    a, b = brier(x)
    print(f"  {g:10s} n {len(x):3d} model {a:.4f} DK {b:.4f} {'model better' if a < b else 'DK better'}")
for k in [0, .1, .2, .3, .5]:
    blend = k * ns.model_over + (1 - k) * ns.dk_over
    print(f"  weight {k:.2f}: Brier {((blend - ns.over_won) ** 2).mean():.4f}")
lo = ns[ns.model_over < .4]
print(f"  model under 40%: n {len(lo)}, model {lo.model_over.mean():.3f}, DK {lo.dk_over.mean():.3f}, hit {lo.over_won.mean():.3f}")
e = ns[ns.edge_over >= 0.10]
print(f"\n10%+ edge overs: {len(e)}, {int(e.over_won.sum())}-{int((~e.over_won).sum())}, units {e.over_profit.sum():+.2f}")
u = ns[ns.edge_under >= 0.10]
print(f"10%+ edge unders: {len(u)}, {int((~u.over_won).sum())}-{int(u.over_won.sum())}, units {u.under_profit.sum():+.2f}")

pbs, pas = [], []
for t, s in snaps.items():
    b = live.halftime_playbook(s[~s.stale.astype(bool)])
    pbs.append(b[b.ht_ok].assign(file=t))
    pas.append(live.props_anyway(b).assign(file=t))
pb = pd.concat(pbs, ignore_index=True)
pb["stake_010"] = [stake(m, o, u_, .10) for m, o, u_ in zip(pb.model_over, pb.over, pb.under)]
pb["stake_020"] = [stake(m, o, u_, .20) for m, o, u_ in zip(pb.model_over, pb.over, pb.under)]
print(f"\nplaybook overs (coded): {len(pb)}, {int(pb.over_won.sum())}-{int((~pb.over_won).sum())}, units {pb.over_profit.sum():+.2f}")
print(pb[["file", "gname", "player", "stat", "line", "over", "under", "now", "need", "exp_left", "final", "model_over",
          "dk_over", "edge_over", "team_lead", "mins", "final_min", "stake_010", "stake_020"]].to_string(index=False))
pa = pd.concat(pas, ignore_index=True)
pa = pa.assign(filt=np.where(pa.team_lead > 0, "up 6+", "down 6+"))
pa["stake_010"] = [stake(m, o, u_, .10) for m, o, u_ in zip(pa.model_over, pa.over, pa.under)]
pa["stake_020"] = [stake(m, o, u_, .20) for m, o, u_ in zip(pa.model_over, pa.over, pa.under)]
pa.to_csv(f"{OUT}/props_anyway_graded.csv", index=False)
print(f"\nprops anyway (fail only the score filter): {len(pa)}, {int(pa.over_won.sum())}-{int((~pa.over_won).sum())}, "
      f"units {pa.over_profit.sum():+.2f}")
print(pa[["file", "gname", "player", "stat", "line", "over", "now", "need", "exp_left", "final", "model_over", "edge_over",
          "team_lead", "filt", "over_profit", "stake_010", "stake_020", "final_min"]].to_string(index=False))
for f_, x in pa.groupby("filt"):
    print(f"  {f_}: {len(x)}, {int(x.over_won.sum())}-{int((~x.over_won).sum())}, units {x.over_profit.sum():+.2f}")

r = ns.drop_duplicates(["player", "stat"]).copy()
r["rest"] = r.final - r.now
print("\nrest of game / projection (not stale, one per player-stat)")
for st, x in r.groupby("stat"):
    print(f"  {st}: n {len(x)}, actual {x.rest.sum():.0f} / projected {x.exp_left.sum():.1f} = {x.rest.sum() / x.exp_left.sum():.2f}")
m = cal.drop_duplicates("player")[["gname", "player", "team", "mins", "mins_left", "starter", "final_min"]].copy()
m["err"] = (m.final_min - m.mins) - m.mins_left
for st_, x in m.groupby("starter"):
    print(f"minutes left, starter={st_}: n {len(x)}, bias {x.err.mean():+.1f}, MAE {x.err.abs().mean():.1f}")

prev = [pd.read_csv(f"history/analysis/review-2026-12-{d}/halftime_graded.csv").assign(night=f"Dec {d - 1}")
        for d in (17, 18, 19, 20, 21, 22, 23, 24, 26, 27, 28, 29, 30)]
P = pd.concat(prev + [cal.assign(night="Dec 30")], ignore_index=True)
P = P[~P.stale.astype(bool)]
print(f"\npooled Dec 16-30 (no NBA Dec 24): {len(P)} lines")
grid = [(k, ((k * P.model_over + (1 - k) * P.dk_over - P.over_won) ** 2).mean()) for k in np.arange(0, 1.001, 0.05)]
for k, b in grid:
    if round(k, 2) in (0, .1, .2, .3):
        print(f"  weight {k:.2f}: Brier {b:.5f}")
best = min(grid, key=lambda t: t[1])
print(f"  best weight (0.05 grid): {best[0]:.2f} ({best[1]:.5f})")
lo = P[P.model_over < .4]
print(f"  model under 40%: n {len(lo)}, model {lo.model_over.mean():.3f}, DK {lo.dk_over.mean():.3f}, hit {lo.over_won.mean():.3f}")
