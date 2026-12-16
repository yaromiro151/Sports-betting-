"""Dec 16 review: would-have grades for every Dec 15 pregame lean, sim angle and parlay leg (none were bet), at
DK's morning board (16:41Z), the 18:37Z alt ladder and the pre-tip board (00:31Z, Harper out), plus the whole
pre-tip board as a model check. Run from the repo root:
PYTHONPATH=. python history/analysis/review-2026-12-16/grade_pregame.py"""
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

OUT = "history/analysis/review-2026-12-16"
box = props.load_boxscores(2027)
box = box[box.game_date.astype(str) == "2026-12-15"]
FIN = {r["player"]: r for r in box[["player", "min", "pts", "reb", "ast", "3pm"]].to_dict("records")}
MKT = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "3pm": "player_threes"}


def profit(price, won):
    if won is None:
        return np.nan
    return (price / 100 if price > 0 else 100 / -price) if won else -1.0


def result(player, stat, side, line):
    r = FIN.get(player)
    if r is None:
        return None, np.nan  # DNP: void
    v = float(r[stat])
    return (v > line) if side == "over" else (v < line), v


morning = pd.read_csv(f"{OUT}/priced_2026-12-15_morning.csv")
pretip = pd.read_csv("data/priced_2026-12-15.csv")
alt = pd.read_csv("history/analysis/sim-2026-12-15/dk_alt_lines_1215.csv")


def board_price(b, player, stat, side, line):
    x = b[(b.player == player) & (b.stat == stat)]
    if not len(x):
        return np.nan, np.nan
    r = x.iloc[0]
    return r.line, (r.over if side == "over" else r.under)


def alt_price(player, stat, side, line):
    x = alt[(alt.player == player) & (alt.market.str.startswith(MKT[stat])) & (alt.side.str.lower() == side)
            & (alt.line == line)]
    return float(x.price.iloc[0]) if len(x) else np.nan


files = {"leans (16:41Z)": "2026-12-15-extra-leans1215.csv", "sim angles (16:49Z)": "2026-12-15-extra-sim_angles.csv",
         "parlay legs (18:58Z)": "2026-12-15-extra-parlay1215.csv", "pre-tip (00:31Z)": "2026-12-15-extra-pretip1215.csv"}
rows = []
for src, f in files.items():
    d = pd.read_csv(f"history/preflight/{f}")
    for r in d.itertuples():
        won, v = result(r.player, r.stat, r.side, r.line)
        ml, mp = board_price(morning, r.player, r.stat, r.side, r.line)
        pl, pp = board_price(pretip, r.player, r.stat, r.side, r.line)
        ap = alt_price(r.player, r.stat, r.side, r.line)
        won_pt, _ = result(r.player, r.stat, r.side, pl) if not np.isnan(pl) else (None, np.nan)
        rows.append(dict(src=src, team=r.team, player=r.player, stat=r.stat, side=r.side, line=r.line,
                         verdict=r.verdict, final=v, result={True: "W", False: "L", None: "VOID"}[won],
                         morning_line=ml, morning_price=mp, alt_1837_price=ap, pretip_line=pl, pretip_price=pp,
                         result_at_pretip_line={True: "W", False: "L", None: "-"}[won_pt],
                         u_morning=profit(mp, won) if ml == r.line else np.nan,
                         u_alt=profit(ap, won) if not np.isnan(ap) else np.nan,
                         u_pretip_line=profit(pp, won_pt) if won_pt is not None else np.nan))
g = pd.DataFrame(rows)
g.to_csv(f"{OUT}/pregame_leans_graded.csv", index=False)
pd.set_option("display.width", 250)
print(g.drop(columns=["src"]).drop_duplicates(["player", "stat", "side", "line"]).to_string(index=False))
u = g.drop_duplicates(["player", "stat", "side", "line"])
u = u[u.result != "VOID"]
print("\nunique leans:", len(u), (u.result == "W").sum(), "-", (u.result == "L").sum())
for side, x in u.groupby("side"):
    print(f"  {side}: {(x.result == 'W').sum()}-{(x.result == 'L').sum()}")
for v, x in u.groupby("verdict"):
    print(f"  last verdict {v}: {(x.result == 'W').sum()}-{(x.result == 'L').sum()}")
pt = g[g.src == "pre-tip (00:31Z)"]
pt = pt[pt.result != "VOID"]
print("pre-tip 17:", (pt.result == "W").sum(), "-", (pt.result == "L").sum(), "units at pre-tip line/price %+.2f" % pt.u_pretip_line.sum(),
      "| at DK's pre-tip line:", (pt.result_at_pretip_line == "W").sum(), "-", (pt.result_at_pretip_line == "L").sum())

# the whole pre-tip board as a model check (both games)
b = pretip.copy()
b["final"] = [FIN[p][s] if p in FIN else np.nan for p, s in zip(b.player, b.stat)]
b = b[b.final.notna()]
b["over_won"] = b.final > b.line
b["dk_over"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u_)) for o, u_ in zip(b.over, b.under)]
b["pnl_over"] = [profit(o, w) for o, w in zip(b.over, b.over_won)]
b["pnl_under"] = [profit(u_, not w) for u_, w in zip(b.under, b.over_won)]
print(f"\npre-tip board: {len(b)} props. Brier model {((b.model_over - b.over_won) ** 2).mean():.4f} "
      f"DK {((b.dk_over - b.over_won) ** 2).mean():.4f}; claimed model {b.model_over.mean():.3f} DK {b.dk_over.mean():.3f} "
      f"actual {b.over_won.mean():.3f}")
for lo, hi in [(0.10, 1), (0.05, 0.10)]:
    x = b[(b.edge_over >= lo) & (b.edge_over < hi)]
    y = b[(b.edge_under >= lo) & (b.edge_under < hi)]
    print(f"  edge {lo:.2f}-{hi:.2f}: overs {int(x.over_won.sum())}/{len(x)} ROI {x.pnl_over.mean():+.3f}; "
          f"unders {int((~y.over_won).sum())}/{len(y)} ROI {y.pnl_under.mean():+.3f}")
print("  by team (overs hit):", b.groupby("team").over_won.mean().round(2).to_dict())
