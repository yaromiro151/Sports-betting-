"""Dec 25 review: every side the gate judged on Thu Dec 24 (TNF HOU @ PHI, no NBA), graded as if bet (1 unit at the DK
price on the board each file was run against):
  - history/preflight/2026-12-24-extra-daily1224.csv (11:47, data/nfl_priced_2026-12-24.csv; 12 sides, all BLOCK)
  - history/preflight/2026-12-24-extra-pretip1224.csv (pre-kick, data/nfl_priced_2026-12-24-pretip.csv; 15, all BLOCK)
One row per side (player, stat, side, line): the first verdict (11:47 first) and that file's price, as in the Dec 21-22
reviews. Finals from the ESPN summary (nfl_box_phi_dec24.csv, written by nfl_phi.py; it matches nflverse week 16).
Kayshon Boutte has no ESPN box line but played 21 offensive snaps (nflverse snap counts), so his sides are action (0).
Also: the record by BLOCK flag, and the running NFL BLOCK tally (Dec 19-21 from the Dec 22 review, plus Dec 24).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-25/gate_sides.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-25"
NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
PLAYED_NO_TOUCH = {"kayshonboutte"}          # 21 offensive snaps, no target (nflverse snap counts, week 16)
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
box = pd.read_csv(f"{A}/nfl_box_phi_dec24.csv")
box["k"] = box.player.map(key)
box = box.drop_duplicates("k").set_index("k")


def final(player, stat):
    k = key(player)
    if k in box.index:
        return float(box.loc[k][NFLMAP[stat]])
    return 0.0 if k in PLAYED_NO_TOUCH else np.nan


def board(path):
    b = pd.read_csv(path)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"])


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


FILES = [("daily1224", "data/nfl_priced_2026-12-24.csv"), ("pretip1224", "data/nfl_priced_2026-12-24-pretip.csv")]
rows = []
for pri, (tag, bp) in enumerate(FILES):
    b = board(bp)
    f = pd.read_csv(f"history/preflight/2026-12-24-extra-{tag}.csv")
    assert set(f.board) == {bp.split("/")[1]}, f"{tag} was gated on {set(f.board)}"
    for r in f.itertuples():
        q = b[(b.k == key(r.player)) & (b.stat == r.stat) & (b.line == r.line)]
        q = q.iloc[0] if len(q) else None
        price = np.nan if q is None else q[r.side]
        mp = np.nan if q is None else (q.model_over if r.side == "over" else 1 - q.model_over)
        other = np.nan if q is None else q["under" if r.side == "over" else "over"]
        dk = (implied_prob(price) / (implied_prob(price) + implied_prob(other)) if price == price and other == other
              else (implied_prob(price) if price == price else np.nan))
        fin = final(r.player, r.stat)
        res = "VOID" if np.isnan(fin) else ("W" if (fin > r.line) == (r.side == "over") else "L")
        rows.append(dict(file=tag, pri=pri, player=r.player, team=r.team, stat=r.stat, side=r.side, line=r.line,
                         price=price, model_p=mp, dk_nv=dk, mu=None if q is None else q.mu, verdict=r.verdict,
                         final=fin, result=res, profit=np.nan if res == "VOID" else profit(price, res == "W"),
                         imp=implied_prob(price) if price == price else np.nan, reasons=str(r.reasons)))
g = pd.DataFrame(rows)
g["k"] = g.player.map(key)
g.to_csv(f"{A}/gate_sides_graded.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_colwidth", 60)


def rec(x):
    x = x[x.result != "VOID"]
    return pd.Series({"n": len(x), "W": int((x.result == "W").sum()), "L": int((x.result == "L").sum()),
                      "units": round(x.profit.sum(), 2), "exp_W_DK": round(x.dk_nv.sum(), 2),
                      "exp_W_model": round(x.model_p.sum(), 2)})


for tag, x in g.groupby("file", sort=False):
    print(f"\n== {tag}: {rec(x).to_dict()}; without TDs: {rec(x[x.stat != 'anytime_td']).to_dict()}")
    print(x[["player", "stat", "side", "line", "price", "mu", "model_p", "dk_nv", "final", "result", "profit"]]
          .round(3).to_string(index=False))
u = g.sort_values("pri", kind="stable").drop_duplicates(["k", "stat", "side", "line"], keep="first")
u.to_csv(f"{A}/gate_sides_unique.csv", index=False)
print(f"\n== distinct sides (first verdict, 11:47 first): {len(u)}: {rec(u).to_dict()}")
print("   without TDs:", rec(u[u.stat != "anytime_td"]).to_dict(), " TDs:", rec(u[u.stat == "anytime_td"]).to_dict())
FLAGS = {"weather (any)": r"BLOCK: weather at", "weather: pass/rec overs": r"BLOCK: weather at PHI: no passing",
         "weather: rushing unders": r"BLOCK: weather at PHI: no rushing", "QB change": r"BLOCK: QB change",
         "market check": r"BLOCK: market check", "raw edge (BLOCK)": r"BLOCK: raw edge",
         "raw edge (WARN, unders)": r"WARN: raw edge", "line vs season": r"BLOCK: line .* vs season",
         "model vs line": r"BLOCK: model .* vs line", "TD single only": r"TD = single only",
         "rule: low volume / edge too big": r"BLOCK: rule: (?:low volume|edge too big)",
         "receiver-room WARN": r"WARN: receiver room"}
for lab0, x0 in [("both boards, every row", g), ("distinct sides", u)]:
    print(f"\nby flag ({lab0}; a side can carry several):")
    for lab, pat in FLAGS.items():
        x = x0[x0.reasons.str.contains(pat, regex=True)]
        print(f"  {lab}: {rec(x).to_dict()}")
# running NFL BLOCK tally (one row per side, first verdict): Dec 19-21 from the Dec 22 review's blocked.py lines
prev = dict(W=83, L=108, units=3.35, tdW=9, tdL=40, tdu=4.45, xW=74, xL=68, xu=-1.10)
nt, td = u[u.stat != "anytime_td"], u[u.stat == "anytime_td"]
a, b_ = rec(nt), rec(td)
print(f"\nNFL BLOCKs, Dec 19-24: {prev['W'] + a.W + b_.W}-{prev['L'] + a.L + b_.L}, "
      f"{prev['units'] + a.units + b_.units:+.2f}u ({prev['W'] + prev['L'] + a.n + b_.n}); "
      f"TDs {prev['tdW'] + b_.W}-{prev['tdL'] + b_.L}, {prev['tdu'] + b_.units:+.2f}u; "
      f"without TDs {prev['xW'] + a.W}-{prev['xL'] + a.L}, {prev['xu'] + a.units:+.2f}u")
