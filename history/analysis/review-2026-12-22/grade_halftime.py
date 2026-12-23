"""Dec 22 review: grade the Dec 21 halftime snapshots against the final ESPN box. One snapshot per game for calibration
(the last one): r1 (PHI @ CHA 3:45 2nd), r1b (NY @ CLE 5:06, SAC @ ORL 4:49; r1 had them at 5:06 / 4:51), r2 (CHI @ MIA
3:53, POR @ BKN 5:17), r3 (MIL @ SA 3:52, PHX @ MIN 4:21, MEM @ NO 5:11), r4 (IND @ LAL 3:56), r5 (DEN @ LAC 3:29).
Brier (live model vs DK no-vig), claimed vs hit, 10%+ edge overs and unders, the coded playbook and props-anyway lists
(each judged on the snapshot the live gate used: playbook on r1 / r4, props anyway on r1b / r2 / r3 / r5), the score
filter split up 6+ / down 6+, rest of game / projection, minutes left, and the snapshot clock against the trigger's
4-minute window (MISTAKES #73). Pools Dec 16-21 (the earlier reviews' halftime_graded.csv) for the weight check, and
compares the snapshot clock of Dec 16-20 with Dec 21 (Brier by minutes left in the half).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/grade_halftime.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props, live
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-22"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-21"].copy()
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


snaps = {t: prep(pd.read_csv(f"data/nba_live_2026-12-21_{t}.csv").assign(file=t)) for t in
         ["r1", "r1b", "r2", "r3", "r4", "r5"]}
for t, s in snaps.items():
    print(t, {g: f"{x.q2_left.iloc[0]:.2f} min left" for g, x in s.groupby("gname")})
cal = pd.concat([snaps["r1"][snaps["r1"].gname == "PHI @ CHA"], snaps["r1b"], snaps["r2"], snaps["r3"], snaps["r4"],
                 snaps["r5"]], ignore_index=True)
cal.to_csv(f"{OUT}/halftime_graded.csv", index=False)
ns = cal[~cal.stale.astype(bool)].copy()
print(f"\n{cal.gname.nunique()} games, {len(cal)} lines, {len(ns)} not stale")


def brier(x):
    return ((x.model_over - x.over_won) ** 2).mean(), ((x.dk_over - x.over_won) ** 2).mean()


bm, bd = brier(ns)
print(f"Brier model {bm:.4f} DK {bd:.4f}; claimed model {ns.model_over.mean():.3f} DK {ns.dk_over.mean():.3f} "
      f"actual {ns.over_won.mean():.3f}")
wins = 0
for g, x in ns.groupby("gname"):
    a, b = brier(x)
    wins += a < b
    print(f"  {g:10s} n {len(x):3d} model {a:.4f} DK {b:.4f}")
print(f"  model better in {wins} of {ns.gname.nunique()} games")
for st, x in ns.groupby("stat"):
    a, b = brier(x)
    print(f"  stat {st:4s} n {len(x):3d} model {a:.4f} DK {b:.4f}")
for k in [0, .1, .2, .3, .5]:
    blend = k * ns.model_over + (1 - k) * ns.dk_over
    print(f"  weight {k:.2f}: Brier {((blend - ns.over_won) ** 2).mean():.4f}")
for lo, hi in [(0, .4), (.4, .55), (.55, .7), (.7, 1.01)]:
    x = ns[(ns.model_over >= lo) & (ns.model_over < hi)]
    print(f"  model {lo:.2f}-{hi:.2f}: n {len(x)}, model {x.model_over.mean():.3f}, DK {x.dk_over.mean():.3f}, hit {x.over_won.mean():.3f}")
e = ns[ns.edge_over >= 0.10]
print(f"\n10%+ edge overs: {len(e)}, {int(e.over_won.sum())}-{int((~e.over_won).sum())}, units {e.over_profit.sum():+.2f}")
u = ns[ns.edge_under >= 0.10]
print(f"10%+ edge unders: {len(u)}, {int((~u.over_won).sum())}-{int(u.over_won.sum())}, units {u.under_profit.sum():+.2f}, ROI {u.under_profit.mean():+.3f}")

# the coded playbook (r1, r4) and props anyway (r1b, r2, r3, r5), on the snapshot the live gate judged
pbs = []
for t in ["r1", "r4"]:
    pb = live.halftime_playbook(snaps[t][~snaps[t].stale.astype(bool)])
    pbs.append(pb[pb.ht_ok].assign(file=t))
pb = pd.concat(pbs, ignore_index=True)
print(f"\nplaybook overs (coded filter): {len(pb)}, {int(pb.over_won.sum())}-{int((~pb.over_won).sum())}, units {pb.over_profit.sum():+.2f}")
print(pb[["file", "gname", "player", "stat", "line", "over", "under", "now", "need", "exp_left", "final", "model_over",
          "dk_over", "edge_over", "team_lead", "mins", "final_min"]].to_string(index=False))
pas = []
for t in ["r1b", "r2", "r3", "r5"]:
    b = live.halftime_playbook(snaps[t][~snaps[t].stale.astype(bool)])
    pas.append(live.props_anyway(b).assign(file=t))
pa = pd.concat(pas, ignore_index=True)
pa = pa.assign(filt=np.where(pa.team_lead > 0, "up 6+", "down 6+"))
pa.to_csv(f"{OUT}/props_anyway_graded.csv", index=False)
print(f"\nprops anyway (coded; fail only the score filter): {len(pa)}, {int(pa.over_won.sum())}-{int((~pa.over_won).sum())}, "
      f"units {pa.over_profit.sum():+.2f}")
for f, x in pa.groupby("filt"):
    print(f"  {f}: {len(x)}, {int(x.over_won.sum())}-{int((~x.over_won).sum())}, units {x.over_profit.sum():+.2f}")
print(pa[["file", "gname", "player", "stat", "line", "over", "now", "need", "exp_left", "final", "model_over", "edge_over",
          "team_lead", "filt"]].to_string(index=False))

r = ns.drop_duplicates(["player", "stat"]).copy()
r["rest"] = r.final - r.now
print("\nrest of game / projection (not stale, one per player-stat)")
for st, x in r.groupby("stat"):
    print(f"  {st}: n {len(x)}, actual {x.rest.sum():.0f} / projected {x.exp_left.sum():.1f} = {x.rest.sum() / x.exp_left.sum():.2f}")
m = cal.drop_duplicates("player")[["gname", "player", "team", "mins", "mins_left", "starter", "final_min", "q2_left"]].copy()
m["act_left"] = m.final_min - m.mins
m["err"] = m.act_left - m.mins_left
for st_, x in m.groupby("starter"):
    print(f"minutes left, starter={st_}: n {len(x)}, bias {x.err.mean():+.1f}, MAE {x.err.abs().mean():.1f}")
m.to_csv(f"{OUT}/halftime_minutes.csv", index=False)

# pooled Dec 16-21 weight check, and the snapshot clock: Dec 16-20 vs Dec 21 (minutes left in the 2nd at the snapshot)
prev = []
for d in (17, 18, 19, 20, 21):
    p = pd.read_csv(f"history/analysis/review-2026-12-{d}/halftime_graded.csv")
    if "q2_left" not in p:
        p["q2_left"] = p.game.map(clock_left)
        p.loc[p.game.str.contains("Halftime", na=False), "q2_left"] = 0.0
    prev.append(p.assign(night=f"Dec {d - 1}"))
P = pd.concat(prev + [cal.assign(night="Dec 21")], ignore_index=True)
P = P[~P.stale.astype(bool)]
print(f"\npooled Dec 16-21: {len(P)} lines")
grid = [(k, ((k * P.model_over + (1 - k) * P.dk_over - P.over_won) ** 2).mean()) for k in np.arange(0, 1.001, 0.05)]
for k, b in grid:
    if round(k, 2) in (0, .1, .2, .3):
        print(f"  weight {k:.2f}: Brier {b:.5f}")
best = min(grid, key=lambda t: t[1])
print(f"  best weight (0.05 grid): {best[0]:.2f} ({best[1]:.5f})")
lo = P[P.model_over < .4]
print(f"  model under 40%: n {len(lo)}, model {lo.model_over.mean():.3f}, DK {lo.dk_over.mean():.3f}, hit {lo.over_won.mean():.3f}")
P["clock"] = pd.cut(P.q2_left, [-0.01, 1.0, 2.0, 3.0, 4.0, 6.0], labels=["0-1", "1-2", "2-3", "3-4", "4-6"])
print("\nby minutes left in the 2nd at the snapshot (Dec 16-21):")
for c, x in P.groupby("clock", observed=True):
    a, b = brier(x)
    print(f"  {c} min left: n {len(x)}, games {x.groupby('night').gname.nunique().sum()}, model {a:.4f}, DK {b:.4f}, "
          f"gap {a - b:+.4f}, nights {sorted(x.night.unique())}")
print("snapshot minutes left by night:", P.groupby("night").q2_left.agg(["min", "median", "max"]).round(2).to_dict("index"))
