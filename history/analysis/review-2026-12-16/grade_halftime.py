"""Dec 16 review: grade the Dec 15 halftime snapshots (SA @ CLE, DEN @ POR) and the hand-priced SA @ CLE all-props
board against the final ESPN box scores.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-16/grade_halftime.py [allprops.csv]
The all-props file lives in the session scratchpad; it is copied next to this script as allprops_priced_sacle.csv."""
import sys
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-16"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-15"].copy()
box["3pm"] = box["3pm"].astype(float)
FINAL = {r["player"]: r for r in box[["player", "pts", "reb", "ast", "3pm"]].to_dict("records")}


def final(player, stat):
    r = FINAL.get(player)
    if r is None:
        return np.nan
    return float(sum(r[s] for s in stat.split("+")))


def profit(price, won):
    if not won:
        return -1.0
    return price / 100 if price > 0 else 100 / -price


def novig(o, u):
    a, b = implied_prob(o), implied_prob(u)
    return a / (a + b)


rows = []
for f in ["data/nba_live_2026-12-15_sacle.csv", "data/nba_live_2026-12-16_denpor.csv"]:
    s = pd.read_csv(f)
    for r in s.itertuples():
        fin = final(r.player, r.stat)
        over_won = fin > r.line
        p_dk = novig(r.over, r.under)
        rows.append(dict(file=f.split("/")[-1], game=r.game.split(" (")[0], player=r.player, team=r.team, stat=r.stat,
                         line=r.line, over=r.over, under=r.under, stale=r.stale, now=r.now, mins=r.mins,
                         mins_left=r.mins_left, final=fin, model_over=r.model_over, dk_over=round(p_dk, 3),
                         edge_over=r.edge_over, edge_under=r.edge_under, team_lead=r.team_lead, pf=r.pf,
                         starter=r.starter, over_won=over_won, over_profit=profit(r.over, over_won),
                         under_profit=profit(r.under, not over_won)))
g = pd.DataFrame(rows)
fm = box.set_index("player")["min"]
g["final_min"] = g.player.map(fm)
g.to_csv(f"{OUT}/halftime_graded.csv", index=False)
pd.set_option("display.width", 250)

for game, x in g.groupby("game"):
    ns = x[~x.stale]
    print(f"\n== {game}: {len(x)} lines, {len(ns)} not stale")
    print("  Brier model %.4f  DK %.4f" % (((ns.model_over - ns.over_won) ** 2).mean(), ((ns.dk_over - ns.over_won) ** 2).mean()))
    print("  claimed model %.3f DK %.3f actual %.3f" % (ns.model_over.mean(), ns.dk_over.mean(), ns.over_won.mean()))
    e = ns[ns.edge_over >= 0.10]
    print(f"  10%+ edge overs: {len(e)}, {int(e.over_won.sum())} won, ROI {e.over_profit.mean():+.3f}")
    print(e[["player", "stat", "line", "over", "now", "final", "model_over", "dk_over", "edge_over", "team_lead"]].to_string(index=False))
    u = ns[ns.edge_under >= 0.10]
    print(f"  10%+ edge unders: {len(u)}, {int((~u.over_won).sum())} won, ROI {u.under_profit.mean():+.3f}")
    print(u[["player", "stat", "line", "under", "now", "final", "model_over", "dk_over", "edge_under"]].to_string(index=False))
    # rest of game vs projection: need exp_left from the snapshot
    st = x.drop_duplicates(["player", "stat"])
    print("  stale rows:", x[x.stale][["player", "stat", "line", "now", "final"]].to_string(index=False))

# minutes: projected left vs actual left
s1 = pd.concat([pd.read_csv("data/nba_live_2026-12-15_sacle.csv"), pd.read_csv("data/nba_live_2026-12-16_denpor.csv")])
s1["game"] = s1.game.str.split(" \\(").str[0]
m = s1.drop_duplicates("player")[["game", "player", "team", "mins", "mins_left", "starter", "pf", "team_lead"]].copy()
m["final_min"] = m.player.map(fm)
m["act_left"] = m.final_min - m.mins
m["err"] = m.act_left - m.mins_left
print("\n== minutes left (one row per player)")
print(m.sort_values(["game", "err"]).to_string(index=False))
for st_, x in m.groupby("starter"):
    print(f"  starter={st_}: n {len(x)}, bias {x.err.mean():+.1f}, MAE {x.err.abs().mean():.1f}")
# rest of game vs projection
s1["final"] = [final(p, s) for p, s in zip(s1.player, s1.stat)]
s1["rest"] = s1.final - s1.now
r = s1[~s1.stale].drop_duplicates(["player", "stat"])
print("\n== rest of game / projection (not stale, one per player-stat)")
for stat, x in r.groupby("stat"):
    print(f"  {stat}: n {len(x)}, actual {x.rest.sum():.0f} / projected {x.exp_left.sum():.1f} = {x.rest.sum() / x.exp_left.sum():.2f}")

# the hand-priced all-props board (SA @ CLE)
ap = sys.argv[1] if len(sys.argv) > 1 else f"{OUT}/allprops_priced_sacle.csv"
a = pd.read_csv(ap)
a["final"] = [final(p, s) for p, s in zip(a.player, a.stat)]
a["won"] = np.where(a.side == "over", a.final > a.line, a.final < a.line)
a["profit"] = [profit(pr, w) for pr, w in zip(a.price, a.won)]
a.to_csv(f"{OUT}/allprops_graded_sacle.csv", index=False)
print(f"\n== SA @ CLE all props, hand model: {len(a)} sides, {a.player.nunique()} players")
ov = a[a.side == "over"]
print("  overs Brier hand %.4f  DK no-vig %.4f  (n %d)" % (((ov.p - ov.won) ** 2).mean(), ((ov.mkt - ov.won) ** 2).mean(), len(ov)))
print("  overs claimed hand %.3f DK %.3f actual %.3f" % (ov.p.mean(), ov.mkt.mean(), ov.won.mean()))
for lo, hi in [(-1, -0.05), (-0.05, 0.0), (0.0, 0.05), (0.05, 1)]:
    x = a[(a.raw >= lo) & (a.raw < hi)]
    print(f"  raw edge {lo:+.2f}..{hi:+.2f}: n {len(x)}, hit {x.won.mean():.3f}, model {x.p.mean():.3f}, mkt {x.mkt.mean():.3f}, ROI {x.profit.mean():+.3f}")
print("  stake>0 sides:", len(a[a.stake > 0]))
print(a[a.stake > 0][["player", "stat", "side", "line", "price", "now", "final", "p", "mkt", "shr_edge", "stake", "won"]].to_string(index=False))
top = a.sort_values("shr_edge", ascending=False).head(12)
print("  12 best shrunk edges:")
print(top[["player", "stat", "side", "line", "price", "now", "final", "p", "mkt", "shr_edge", "stake", "won"]].to_string(index=False))
