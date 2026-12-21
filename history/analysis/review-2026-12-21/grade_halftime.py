"""Dec 21 review: grade the Dec 20 late-Q2 snapshots against the final ESPN box, the last snapshot of each game:
- w1b (HOU @ TOR, 2:21 2nd; w1 at 2:35 is the same game)   - w2 (PHX @ MEM, 2:38 2nd)
- w3 (UTAH @ CLE 2:41, SAC @ MIA 1:20)   - w4 (OKC @ ATL 2.7s, SA @ NO 2:44)   - w5 (DET @ BOS 2:46, GS @ MIL halftime)
- w6b (IND @ LAC, 1:29 2nd; w6 at 2:11 is the same game)
WSH @ BKN has no snapshot (wave 1 fired at 9:01 of its 3rd; MISTAKES #73). Also pools Dec 16-20 (the earlier reviews'
halftime_graded.csv) for the weight check. Brier (live model vs DK no-vig), claimed vs hit, 10%+ edge overs and unders, the coded
playbook and props-anyway lists (with the score-filter lines split up 6+ / down 6+), the named counterfactuals,
rest of game / projection, minutes left.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-20/grade_halftime.py"""
import numpy as np
import pandas as pd
from sportsedge import props, live
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-21"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-20"].copy()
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


frames = []
for tag in ["w1b", "w2", "w3", "w4", "w5", "w6b"]:
    s = pd.read_csv(f"data/nba_live_2026-12-20_{tag}.csv")
    s["file"] = tag
    frames.append(s)
s = pd.concat(frames, ignore_index=True)
s["gname"] = s.game.str.split(" \\(").str[0]
s["final"] = [final(p, st) for p, st in zip(s.player, s.stat)]
miss = s[s.final.isna()]
if len(miss):
    print("no final for:", miss.player.unique().tolist())
s = s[s.final.notna()].copy()
s["over_won"] = s.final > s.line
s["dk_over"] = [novig(o, u) for o, u in zip(s.over, s.under)]
s["over_profit"] = [profit(o, w) for o, w in zip(s.over, s.over_won)]
s["under_profit"] = [profit(u, not w) for u, w in zip(s.under, s.over_won)]
s["final_min"] = s.player.map(lambda p: FINAL.get(props._norm(p), {}).get("min", np.nan))
s.to_csv(f"{OUT}/halftime_graded.csv", index=False)
ns = s[~s.stale.astype(bool)].copy()
print(f"{s.gname.nunique()} games, {len(s)} lines, {len(ns)} not stale")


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
for f, x in ns.groupby("file"):
    a, b = brier(x)
    print(f"  file {f:5s} n {len(x):3d} model {a:.4f} DK {b:.4f}")
for st, x in ns.groupby("stat"):
    a, b = brier(x)
    print(f"  stat {st:4s} n {len(x):3d} model {a:.4f} DK {b:.4f}")
for k in [0, .1, .2, .25, .3, .5]:
    blend = k * ns.model_over + (1 - k) * ns.dk_over
    print(f"  weight {k:.2f}: Brier {((blend - ns.over_won) ** 2).mean():.4f}")
for lo, hi in [(0, .4), (.4, .55), (.55, .7), (.7, 1.01)]:
    x = ns[(ns.model_over >= lo) & (ns.model_over < hi)]
    print(f"  model {lo:.2f}-{hi:.2f}: n {len(x)}, model {x.model_over.mean():.3f}, DK {x.dk_over.mean():.3f}, hit {x.over_won.mean():.3f}")
e = ns[ns.edge_over >= 0.10]
print(f"\n10%+ edge overs: {len(e)}, {int(e.over_won.sum())}-{int((~e.over_won).sum())}, units {e.over_profit.sum():+.2f}, ROI {e.over_profit.mean():+.3f}")
pb = live.halftime_playbook(ns)
ok = pb[pb.ht_ok]
print(f"\nplaybook overs (coded filter): {len(ok)}, {int(ok.over_won.sum())}-{int((~ok.over_won).sum())}, "
      f"units {ok.over_profit.sum():+.2f}")
print(ok[["gname", "player", "stat", "line", "over", "now", "need", "exp_left", "final", "model_over", "dk_over",
          "edge_over", "team_lead", "ht_tier"]].to_string(index=False))
pa = live.props_anyway(pb)
pa = pa.assign(filt=np.where(pa.team_lead > 0, "up 6+", "down 6+"))
print(f"\nprops anyway (coded; fail only the score filter): {len(pa)}, {int(pa.over_won.sum())}-{int((~pa.over_won).sum())}, "
      f"units {pa.over_profit.sum():+.2f}, ROI {pa.over_profit.mean():+.3f}")
for f, x in pa.groupby("filt"):
    print(f"  {f}: {len(x)}, {int(x.over_won.sum())}-{int((~x.over_won).sum())}, units {x.over_profit.sum():+.2f}")
print(pa[["gname", "player", "stat", "line", "over", "now", "need", "exp_left", "final", "model_over", "edge_over",
          "team_lead", "filt"]].to_string(index=False))
pa.to_csv(f"{OUT}/props_anyway_graded.csv", index=False)
# the named counterfactuals (halftime BLOCKs, $0 stakes, skips)
NAMED = [("Obi Toppin", "pts", 12.5), ("Brook Lopez", "pts", 9.5), ("Brandon Ingram", "pts", 27.5), ("Obi Toppin", "reb", 7.5),
         ("Jerami Grant", "pts", 13.5), ("Brice Sensabaugh", "pts", 14.5), ("Jaren Jackson Jr", "pts", 12.5),
         ("Bam Adebayo", "pts", 23.5), ("Stephon Castle", "pts", 14.5), ("Jeremiah Fears", "pts", 4.5),
         ("Jeremiah Fears", "reb", 4.5), ("Devin Vassell", "reb", 5.5), ("Brandon Williams", "pts", 11.5),
         ("Brandon Williams", "reb", 3.5), ("Paul George", "pts", 26.5), ("John Collins", "pts", 18.5)]
rows = []
for p, st, ln in NAMED:
    x = pb[(pb.player == p) & (pb.stat == st) & (pb.line == ln)]
    if len(x):
        r = x.iloc[0]
        rows.append(dict(player=p, stat=st, line=ln, over=r.over, now=r.now, final=r.final, won=bool(r.over_won),
                         profit=round(r.over_profit, 3), model=round(r.model_over, 3), dk=round(r.dk_over, 3),
                         lead=r.team_lead, why=r.ht_why, final_min=r.final_min, mins=r.mins))
    else:
        rows.append(dict(player=p, stat=st, line=ln, why="not in snapshot"))
nm = pd.DataFrame(rows)
print("\nnamed halftime lines:"); print(nm.to_string(index=False))
u = ns[ns.edge_under >= 0.10]
print(f"\n10%+ edge unders: {len(u)}, {int((~u.over_won).sum())}-{int(u.over_won.sum())}, units {u.under_profit.sum():+.2f}, ROI {u.under_profit.mean():+.3f}")
r = ns.drop_duplicates(["player", "stat"]).copy()
r["rest"] = r.final - r.now
print("\nrest of game / projection (not stale, one per player-stat)")
for st, x in r.groupby("stat"):
    print(f"  {st}: n {len(x)}, actual {x.rest.sum():.0f} / projected {x.exp_left.sum():.1f} = {x.rest.sum() / x.exp_left.sum():.2f}")
m = s.drop_duplicates("player")[["gname", "player", "team", "mins", "mins_left", "starter", "pf", "team_lead", "final_min"]].copy()
m["act_left"] = m.final_min - m.mins
m["err"] = m.act_left - m.mins_left
for st_, x in m.groupby("starter"):
    print(f"minutes left, starter={st_}: n {len(x)}, bias {x.err.mean():+.1f}, MAE {x.err.abs().mean():.1f}")
print(m.sort_values("err").head(6).to_string(index=False))
print(m.sort_values("err").tail(6).to_string(index=False))
m.to_csv(f"{OUT}/halftime_minutes.csv", index=False)

# pooled weight check, Dec 16-20 (the earlier reviews' graded files + tonight)
P = [pd.read_csv(f"history/analysis/review-2026-12-{d}/halftime_graded.csv") for d in (17, 18, 19, 20)] + [s]
P = pd.concat([p[["model_over", "dk_over", "over_won", "stale", "stat"]] for p in P], ignore_index=True)
P = P[~P.stale.astype(bool)]
print(f"\npooled Dec 16-20: {len(P)} lines")
grid = [(k, ((k * P.model_over + (1 - k) * P.dk_over - P.over_won) ** 2).mean()) for k in np.arange(0, 1.001, 0.05)]
for k, b in grid:
    if round(k, 2) in (0, .1, .15, .2, .25, .3, .5):
        print(f"  weight {k:.2f}: Brier {b:.5f}")
best = min(grid, key=lambda t: t[1])
print(f"  best weight (0.05 grid): {best[0]:.2f} ({best[1]:.5f})")
lo = P[P.model_over < .4]
print(f"  model under 40%: n {len(lo)}, model {lo.model_over.mean():.3f}, DK {lo.dk_over.mean():.3f}, hit {lo.over_won.mean():.3f}")
