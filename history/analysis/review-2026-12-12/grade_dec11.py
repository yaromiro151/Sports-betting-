"""Dec 11 (Cup final, SA @ BOS): grade both first-half snapshots against the final box, with the halftime playbook,
and rebuild each line's projection two ways: the halftime minutes blend (live.HT_MINUTES_BLEND, in use since Dec 11)
and the old method (usual minutes, or 0.9x tonight's pace when bigger, plus the starters' 3-foul cut).

Run from the repo root:  python history/analysis/review-2026-12-12/grade_dec11.py
Writes history/analysis/review-2026-12-12/dec11_graded.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV, props as P                     # noqa: E402
from sportsedge.pricing import implied_prob, decimal               # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 40)
OUT = Path(__file__).resolve().parent

SNAPS = {  # file -> (label, minutes played in the game, margin)
    "data/nba_live_2026-12-11_half.csv": ("2:50 Q2 (BOS +6)", 12 + (12 - (2 + 50 / 60)), 6.0),
    "data/nba_live_2026-12-11_cupfinal.csv": ("Half (BOS +13)", 24.0, 13.0),
}

box = P.load_boxscores(2027)
box["_n"] = box.player.map(P._norm)
season = box[box.game_date < "2026-12-11"].copy()
tonight = box[box.game_date == "2026-12-11"].set_index("_n")


def p_over(exp_left, need, stat):
    if need <= 0:
        return 1.0
    if exp_left <= 0:
        return 0.0
    rr = 1 / (P.DISPERSION[stat] * 2.0)
    return float(nbinom.sf(need - 1, rr, rr / (rr + exp_left)))


def rebuild(r, played, lead, blend):
    LV.HT_MINUTES_BLEND = blend
    row = pd.Series({"_n": P._norm(r.player), "min": r.mins, r.stat: r.now, "starter": r.starter, "fouls": r.pf,
                     "team": r.team})
    game = {"played": played, "lead": lead}
    exp_left, mins_left = LV.project(row, season, game, r.stat)
    heat = LV.heat_ratio(pd.Series({"_n": row._n, "min": r.mins, "pts": tonight_now.get((row._n, "pts"), 0)}), season)
    if r.stat == "ast" and heat >= LV.HOT:
        exp_left *= LV.HOT_AST
    return exp_left, mins_left


frames = []
for f, (label, played, lead) in SNAPS.items():
    d = pd.read_csv(ROOT / f)
    pb = LV.halftime_playbook(d)
    pb["snap"] = label
    tonight_now = {(P._norm(r.player), r.stat): r.now for r in d.itertuples()}
    # points so far, for the heat check on assists
    for r in d[d.stat == "pts"].itertuples():
        tonight_now[(P._norm(r.player), "pts")] = r.now
    new, old = [], []
    for r in pb.itertuples():
        new.append(rebuild(r, played, lead, True))
        old.append(rebuild(r, played, lead, False))
    LV.HT_MINUTES_BLEND = True
    pb["exp_new"], pb["mins_new"] = [x[0] for x in new], [x[1] for x in new]
    pb["exp_old"], pb["mins_old"] = [x[0] for x in old], [x[1] for x in old]
    pb["p_new"] = [p_over(e, n, s) for e, n, s in zip(pb.exp_new, pb.need, pb.stat)]
    pb["p_old"] = [p_over(e, n, s) for e, n, s in zip(pb.exp_old, pb.need, pb.stat)]
    frames.append(pb)
L = pd.concat(frames, ignore_index=True)
L["pn"] = L.player.map(P._norm)
L["final"] = [tonight.loc[n, s] if n in tonight.index else np.nan for n, s in zip(L.pn, L.stat)]
L["final_min"] = [tonight.loc[n, "min"] if n in tonight.index else np.nan for n in L.pn]
assert L.final.notna().all(), L[L.final.isna()]


def other_filters(r, edge):
    """Playbook reasons other than the team-lead filter (edge=None skips the 10% edge check)."""
    return [w for w in LV.halftime_why(r, edge) if not w.startswith(("team up", "team down"))]


L["other_ok"] = [not other_filters(r, LV.LIVE_MIN_EDGE) for _, r in L.iterrows()]
L["other_ok_noedge"] = [not other_filters(r, None) for _, r in L.iterrows()]
L["over_win"] = (L.final > L.line).astype(int)
L["under_win"] = (L.final < L.line).astype(int)
L["ret_over"] = np.where(L.over_win == 1, [decimal(p) - 1 for p in L.over], -1.0)
L["ret_under"] = np.where(L.under_win == 1, [decimal(p) - 1 for p in L.under], -1.0)
L["imp_over"] = [implied_prob(p) for p in L.over]
L["imp_under"] = [implied_prob(p) for p in L.under]
L["fair_over"] = L.imp_over / (L.imp_over + L.imp_under)
L["actual_left"] = L.final - L.now
L["mins_actual_left"] = L.final_min - L.mins
L["lead_group"] = np.where(L.team_lead >= 6, "team up 6+", np.where(L.team_lead <= -6, "team down 6+", "within 5"))
L.to_csv(OUT / "dec11_graded.csv", index=False)

print("rebuild check (blend vs saved): mins max diff %.2f, exp max diff %.2f" % (
    (L.mins_new - L.mins_left).abs().max(), (L.exp_new - L.exp_left).abs().max()))
G = L[~L.stale]
print("\nlines graded:", len(L), "non-stale:", len(G))
for s, g in G.groupby("snap", sort=False):
    print(f"\n== {s}: {len(g)} lines; overs hit {g.over_win.mean():.0%}; over ROI {g.ret_over.mean():+.1%}; "
          f"under ROI {g.ret_under.mean():+.1%}; playbook passes {int(g.ht_ok.sum())}")
    for lg, gg in g.groupby("lead_group"):
        print(f"   {lg}: {len(gg)} overs {gg.over_win.sum()}-{len(gg) - gg.over_win.sum()} ROI {gg.ret_over.mean():+.1%}"
              f" | inside other filters (no edge) {int(gg.other_ok_noedge.sum())}: "
              f"{gg[gg.other_ok_noedge].over_win.sum()}-{int(gg.other_ok_noedge.sum()) - gg[gg.other_ok_noedge].over_win.sum()}"
              f" ROI {gg[gg.other_ok_noedge].ret_over.mean():+.1%}"
              f" | + 10% edge {int(gg.other_ok.sum())}: ROI {gg[gg.other_ok].ret_over.mean():+.1%}")
    print(g[g.other_ok_noedge][["player", "team", "stat", "line", "over", "now", "need", "exp_left", "model_over",
                                "edge_over", "final", "over_win", "ret_over"]].to_string())

print("\n== Brier (non-stale lines), model blend vs old method vs DK no-vig")
for s, g in G.groupby("snap", sort=False):
    b = lambda p: ((p - g.over_win) ** 2).mean()
    print(f"   {s}: blend {b(g.p_new):.4f}  old {b(g.p_old):.4f}  DK {b(g.fair_over):.4f}  (n={len(g)})")
b = lambda p: ((p - G.over_win) ** 2).mean()
print(f"   both: blend {b(G.p_new):.4f}  old {b(G.p_old):.4f}  DK {b(G.fair_over):.4f}  (n={len(G)})")

print("\n== Drift: actual rest of game / projected rest (non-stale), blend and old")
for s, g in G.groupby("snap", sort=False):
    t = g.groupby("stat").apply(lambda x: pd.Series({"n": len(x), "actual": x.actual_left.sum(),
                                                      "blend": x.exp_new.sum(), "old": x.exp_old.sum()}),
                                include_groups=False)
    t["act/blend"] = (t.actual / t.blend).round(2); t["act/old"] = (t.actual / t.old).round(2)
    print(s); print(t.round(1).to_string())

print("\n== Minutes left, one row per player per snapshot")
M = L.drop_duplicates(["snap", "pn"])[["snap", "player", "team", "starter", "mins", "pf", "mins_new", "mins_old",
                                         "final_min", "mins_actual_left"]].copy()
M["err_new"] = M.mins_actual_left - M.mins_new
M["err_old"] = M.mins_actual_left - M.mins_old
print(M.round(1).to_string())
for s, g in M.groupby("snap", sort=False):
    for st, gg in g.groupby("starter"):
        print(f"   {s} {'starters' if st == 1 else 'bench'} n={len(gg)}: blend bias {gg.err_new.mean():+.1f} MAE "
              f"{gg.err_new.abs().mean():.1f} | old bias {gg.err_old.mean():+.1f} MAE {gg.err_old.abs().mean():.1f}")
    print(f"   {s} all n={len(g)}: blend bias {g.err_new.mean():+.1f} MAE {g.err_new.abs().mean():.1f} | "
          f"old bias {g.err_old.mean():+.1f} MAE {g.err_old.abs().mean():.1f}")
nf = M[M.player != "De'Aaron Fox"]
print(f"   without Fox (left with a hamstring injury, 3:33 into Q3): blend MAE {nf.err_new.abs().mean():.1f} "
      f"old MAE {nf.err_old.abs().mean():.1f} (n={len(nf)})")
M.to_csv(OUT / "dec11_minutes.csv", index=False)
