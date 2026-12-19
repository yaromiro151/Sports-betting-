"""Dec 19 review: the 28 Dec 18 user overrides ("all the NBA props for each game, no blocks"), logged placed=False at
11:47 (history/prop_picks.csv, kind pregame). Graded at the logged line and price (1 unit; $ at the coded stake), and
split by:
- the pre-tip advice: 9 dropped (Scheierman, Curry, LaMelo, Sanders, Champagnie, Hartenstein, Porter Jr., Raynaud,
  da Silva) vs 19 kept;
- the main session's labels: warning (information BLOCK) vs check (cleanest) vs unlabelled;
- the coded 11:47 gate reasons (history/preflight/2026-12-18-extra-daily1218.csv): information BLOCK (role changed,
  line vs season, model vs line, Out) vs policy BLOCK (bet type off, rule, points-over 60%) vs market BLOCK only (raw
  edge, market check) vs WARN/WAIT only;
- the DK line move from the 11:47 board (priced_1649.csv, restored from f7bb517) to the pre-tip board (data/priced_2026-12-18.csv,
  734c342), and the result at the pre-tip line (the number still available to an unplaced pick).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-19/overrides.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-19"
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
P = pd.read_csv("history/prop_picks.csv")
o = P[(P.date == "2026-12-18") & (P.kind == "pregame")].copy()
o["k"] = o.player.map(key)
DROPPED = {"Baylor Scheierman", "Stephen Curry", "LaMelo Ball", "Kobe Sanders", "Julian Champagnie",
           "Isaiah Hartenstein", "Kevin Porter Jr.", "Maxime Raynaud", "Tristan da Silva"}
WARN_LBL = {"Dennis Schroder", "Christian Anderson", "Allen Graves", "Kobe Sanders", "Sam Hauser", "Jaxson Hayes",
            "Jaren Jackson Jr", "Goga Bitadze", "Meleek Thomas", "Kris Murray", "Caris LeVert", "Kel'el Ware"}
CLEAN_LBL = {"Moussa Diabate", "Bennett Stirtz", "Max Strus", "Brice Sensabaugh", "Tristan da Silva", "LaMelo Ball",
             "Ryan Rollins", "Zach LaVine"}
assert len(o) == 28 and DROPPED <= set(o.player) and WARN_LBL <= set(o.player) and CLEAN_LBL <= set(o.player)
o["advice"] = np.where(o.player.isin(DROPPED), "dropped", "kept")
o["label"] = np.where(o.player.isin(WARN_LBL), "warning", np.where(o.player.isin(CLEAN_LBL), "clean", "none"))

g = pd.read_csv("history/preflight/2026-12-18-extra-daily1218.csv")
g["k"] = g.player.map(key)
g = g.drop_duplicates(["k", "stat", "side", "line"])
o = o.merge(g[["k", "stat", "side", "line", "verdict", "reasons"]], on=["k", "stat", "side", "line"], how="left")
INFO = r"BLOCK: (?:role changed|line [\d.]+ vs season|model [\d.]+ vs line|player is Out)"
POLICY = r"BLOCK: (?:pregame points under: this bet type is off|rule:|pregame points over:)"
MARKET = r"BLOCK: (?:raw edge|market check)"


def gate_class(r):
    s = str(r)
    if re.search(INFO, s):
        return "info"
    if re.search(POLICY, s):
        return "policy"
    if re.search(MARKET, s):
        return "market"
    return "warn/wait"


o["gate"] = o.reasons.map(gate_class)
o["usd"] = o.profit * o.stake
o["imp"] = o.price.map(implied_prob)

b1 = pd.read_csv(f"{A}/priced_1649.csv").assign(k=lambda d: d.player.map(key))
b2 = pd.read_csv("data/priced_2026-12-18.csv").assign(k=lambda d: d.player.map(key))     # pre-tip board (734c342)
m1 = b1.set_index(["k", "stat"])[["line", "over", "under"]]
m2 = b2.set_index(["k", "stat"])[["line", "over", "under"]]
o["line_1147"] = [m1.line.get((k, s), np.nan) for k, s in zip(o.k, o.stat)]
o["line_pretip"] = [m2.line.get((k, s), np.nan) for k, s in zip(o.k, o.stat)]
o["pretip_price"] = [m2[sd].get((k, s), np.nan) for k, s, sd in zip(o.k, o.stat, o.side)]
# points the DK line moved against the pick's side (under: up; over: down)
o["move_against"] = np.where(o.side == "under", o.line_pretip - o.line, o.line - o.line_pretip)
gr = o[o.result.isin(["W", "L"])]


def won_at(r, line):
    if pd.isna(line) or pd.isna(r.final):
        return np.nan
    return float(r.final < line) if r.side == "under" else float(r.final > line)


o["won_pretip"] = [won_at(r, r.line_pretip) for r in o.itertuples()]
o.drop(columns=["reasons"]).to_csv(f"{A}/overrides_graded.csv", index=False)
gr = o[o.result.isin(["W", "L"])]


def agg(x):
    w, l = int((x.result == "W").sum()), int((x.result == "L").sum())
    return pd.Series({"n": len(x), "rec": f"{w}-{l}", "units": round(x.profit.sum(), 2), "usd": round(x.usd.sum(), 2),
                      "stake": x.stake.sum(), "exp_wins_dk": round(x.imp.sum(), 1),
                      "model_wins": round(x.model_p.sum(), 1)})


pd.set_option("display.width", 250)
print("all 28:", agg(gr).to_dict(), "| VOID:", o[o.result == "VOID"].player.tolist())
for col in ["advice", "label", "gate", "side", "stat"]:
    print(f"\nby {col}"); print(gr.groupby(col).apply(agg, include_groups=False).to_string())
print("\nlabel x gate (graded)"); print(pd.crosstab(gr.label, gr.gate))
print("\nlabel x advice"); print(gr.groupby(["advice", "label"]).apply(agg, include_groups=False).to_string())
print("\nby 11:47 verdict"); print(gr.groupby("verdict").apply(agg, include_groups=False).to_string())
cols = ["player", "stat", "side", "line", "price", "stake", "final", "result", "advice", "label", "gate", "verdict",
        "line_1147", "line_pretip", "pretip_price", "move_against", "won_pretip"]
print(o[cols].to_string(index=False))
mv = o[o.move_against.abs() >= 1]
print("\nDK line moved 1+ between 11:47 and pre-tip:")
print(mv[cols].to_string(index=False))
# what the pre-tip drops did: kept-19 record vs all-28 record, at coded stakes
k = gr[gr.advice == "kept"]
d = gr[gr.advice == "dropped"]
print(f"\nkept {agg(k).to_dict()}\ndropped {agg(d).to_dict()}")
print("drops at stake > 0:", agg(d[d.stake > 0]).to_dict(), "| $0-stake drops:", agg(d[d.stake == 0]).to_dict())
# Fisher exact on label (warning vs clean) and gate (info vs non-info), a sanity check of how little 19-21 bets say
from math import comb


def fisher(a, b, c, d_):
    n = a + b + c + d_
    def p(x):
        return comb(a + b, x) * comb(c + d_, a + c - x) / comb(n, a + c)
    obs = p(a)
    lo, hi = max(0, a + c - (c + d_)), min(a + b, a + c)
    return sum(p(x) for x in range(lo, hi + 1) if p(x) <= obs + 1e-12)


for col, x1, x2 in [("label", "warning", "clean"), ("gate", "info", None)]:
    g1 = gr[gr[col] == x1]
    g2 = gr[gr[col] == x2] if x2 else gr[gr[col] != x1]
    a, b = int((g1.result == "W").sum()), int((g1.result == "L").sum())
    c, d_ = int((g2.result == "W").sum()), int((g2.result == "L").sum())
    print(f"{col}: {x1} {a}-{b} vs {x2 or 'rest'} {c}-{d_}; Fisher two-sided p = {fisher(a, b, c, d_):.2f}")
