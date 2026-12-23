"""Dec 17 review: grade the Dec 16 late-Q2 / halftime live snapshots (13 games, one snapshot per game) against the final
ESPN box scores: Brier (live model vs DK no-vig), claimed vs hit, 10%+ edge overs and unders, the playbook and
props-anyway lists, rest-of-game / projection by stat, and minutes-left bias for starters and bench.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-17/grade_halftime.py"""
import numpy as np
import pandas as pd
from sportsedge import props, live
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-17"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-16"].copy()
box["3pm"] = box["3pm"].astype(float)
FINAL = {r["player"]: r for r in box[["player", "pts", "reb", "ast", "3pm", "min"]].to_dict("records")}
# one snapshot per game: the latest late-Q2 / halftime file for it (ht7pm holds CLE@ORL and DAL@BKN earlier in Q2)
FILES = {"ht7pm": ["WSH @ BOS", "LAC @ CHA", "PHX @ DET"], "g810": None, "cleorl": None, "dalbkn": None,
         "gsind": None, "satorh": None, "milhou": None, "lalmin": None}


def final(player, stat):
    r = FINAL.get(player)
    return np.nan if r is None else float(sum(r[s] for s in stat.split("+")))


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


def novig(o, u):
    a, b = implied_prob(o), implied_prob(u)
    return a / (a + b)


frames = []
for tag, games in FILES.items():
    s = pd.read_csv(f"data/nba_live_2026-12-16_{tag}.csv")
    s["gname"] = s.game.str.split(" \\(").str[0]
    if games:
        s = s[s.gname.isin(games)]
    s["file"] = tag
    frames.append(s)
s = pd.concat(frames, ignore_index=True)
s["final"] = [final(p, st) for p, st in zip(s.player, s.stat)]
s = s[s.final.notna()].copy()
s["over_won"] = s.final > s.line
s["dk_over"] = [novig(o, u) for o, u in zip(s.over, s.under)]
s["over_profit"] = [profit(o, w) for o, w in zip(s.over, s.over_won)]
s["under_profit"] = [profit(u, not w) for u, w in zip(s.under, s.over_won)]
s["final_min"] = s.player.map({k: v["min"] for k, v in FINAL.items()})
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
    print(f"  {g:10s} n {len(x):3d} model {a:.4f} DK {b:.4f} lead(home-ish) {x.team_lead.abs().max():.0f}")
print(f"  model better in {wins} of {ns.gname.nunique()} games")
for lo, hi in [(0, .4), (.4, .55), (.55, .7), (.7, 1.01)]:
    x = ns[(ns.model_over >= lo) & (ns.model_over < hi)]
    print(f"  model {lo:.2f}-{hi:.2f}: n {len(x)}, model {x.model_over.mean():.3f}, DK {x.dk_over.mean():.3f}, hit {x.over_won.mean():.3f}")
e = ns[ns.edge_over >= 0.10]
print(f"\n10%+ edge overs: {len(e)}, {int(e.over_won.sum())}-{int((~e.over_won).sum())}, ROI {e.over_profit.mean():+.3f}")
pb = live.halftime_playbook(ns)
ok = pb[pb.ht_ok]
print(f"playbook overs (coded filter): {len(ok)}, {int(ok.over_won.sum())}-{int((~ok.over_won).sum())}, ROI {ok.over_profit.mean():+.3f}")
print(ok[["gname", "player", "stat", "line", "over", "now", "final", "model_over", "dk_over", "edge_over", "team_lead"]].to_string(index=False))
pa = live.props_anyway(ns)
print(f"props anyway (coded): {len(pa)}, {int(pa.over_won.sum())}-{int((~pa.over_won).sum())}, ROI {pa.over_profit.mean():+.3f}")
print(pa[["gname", "player", "stat", "line", "over", "now", "final", "model_over", "edge_over", "team_lead"]].to_string(index=False))
u = ns[ns.edge_under >= 0.10]
print(f"\n10%+ edge unders: {len(u)}, {int((~u.over_won).sum())}-{int(u.over_won.sum())}, ROI {u.under_profit.mean():+.3f}")
print(u[["gname", "player", "stat", "line", "under", "now", "final", "model_over", "dk_over", "edge_under"]].to_string(index=False))
for st, x in e.groupby("stat"):
    print(f"  10%+ overs {st}: n {len(x)}, hit {x.over_won.mean():.3f}, ROI {x.over_profit.mean():+.3f}")
# leads
ns["lead_abs"] = ns.team_lead.abs()
for lo, hi in [(0, 6), (6, 11), (11, 99)]:
    x = e[(e.team_lead.abs() >= lo) & (e.team_lead.abs() < hi)]
    print(f"  10%+ overs |lead| {lo}-{hi}: n {len(x)}, hit {x.over_won.mean() if len(x) else float('nan'):.3f}, ROI {x.over_profit.mean() if len(x) else float('nan'):+.3f}")
# rest of game vs projection
r = ns.drop_duplicates(["player", "stat"]).copy()
r["rest"] = r.final - r.now
print("\nrest of game / projection (not stale, one per player-stat)")
for st, x in r.groupby("stat"):
    print(f"  {st}: n {len(x)}, actual {x.rest.sum():.0f} / projected {x.exp_left.sum():.1f} = {x.rest.sum() / x.exp_left.sum():.2f}")
# minutes
m = s.drop_duplicates("player")[["gname", "player", "team", "mins", "mins_left", "starter", "pf", "team_lead", "final_min"]].copy()
m["act_left"] = m.final_min - m.mins
m["err"] = m.act_left - m.mins_left
for st_, x in m.groupby("starter"):
    print(f"minutes left, starter={st_}: n {len(x)}, bias {x.err.mean():+.1f}, MAE {x.err.abs().mean():.1f}")
m["lead_abs"] = m.team_lead.abs()
for lo, hi in [(0, 6), (6, 11), (11, 99)]:
    for st_ in (1, 0):
        x = m[(m.lead_abs >= lo) & (m.lead_abs < hi) & (m.starter == st_)]
        if len(x):
            print(f"  |lead| {lo}-{hi} starter={st_}: n {len(x)}, games {x.gname.nunique()}, bias {x.err.mean():+.1f}")
m.to_csv(f"{OUT}/halftime_minutes.csv", index=False)
