"""Dec 26 review: every side the gate judged on Fri Dec 25 (5 NBA, 3 NFL), graded as if bet (1 unit at the DK price on
the board each file was run against):
  - history/preflight/2026-12-25-extra-daily1225.csv (11:47: data/nfl_priced_2026-12-25.csv and data/priced_2026-12-25.csv;
    20 sides, all BLOCK)
  - history/preflight/2026-12-25-extra-pretip1225.csv (19:00Z, later games: the -pretip boards; 9 sides, all BLOCK)
One row per side (player, stat, side, line): the first verdict (11:47 first) and that file's price, as in the Dec 21-25
reviews. NFL finals from the ESPN summaries (nfl_box_dec25.csv, written by nfl_box.py). A board player with no ESPN box
line who has a snap (offense or special teams) in nflverse week 16 snap counts is action at 0; no snap = VOID (DK voids a
player who doesn't play). NBA finals from props.load_boxscores(2027).
Also: the ESPN box checked against nflverse week 16, the record by BLOCK flag, and the running NFL BLOCK tally
(Dec 19-24 from the Dec 25 review, plus Dec 25).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/gate_sides.py"""
import re
import numpy as np
import pandas as pd
import nflreadpy as nfl
from sportsedge import props, nflprops
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-26"
NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
GAMES = ["2026_16_GB_CHI", "2026_16_BUF_DEN", "2026_16_LA_SEA"]
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
box = pd.read_csv(f"{A}/nfl_box_dec25.csv")
box["k"] = box.player.map(key)
box = box.drop_duplicates("k").set_index("k")
snaps = nfl.load_snap_counts([2026]).to_pandas()
snaps = snaps[snaps.game_id.isin(GAMES)].copy()
snaps["k"] = snaps.player.map(key)
ON_FIELD = set(snaps[(snaps.offense_snaps.fillna(0) + snaps.st_snaps.fillna(0)) > 0].k)
OFF_SNAPS = dict(zip(snaps.k, snaps.offense_snaps))
nba = props.load_boxscores(2027)
nba = nba[nba.game_date.astype(str) == "2026-12-25"].copy()
nba["k"] = nba.player.map(key)
nba = nba.drop_duplicates("k").set_index("k")

# the ESPN box against nflverse week 16 (the three Christmas games)
w = nflprops.load(2026)
w = w[(w.week == 16) & ~w.team.isin(["HOU", "PHI"])].copy()
w["k"] = w.player.map(key)
cols = ["attempts", "completions", "pass_yds", "pass_tds", "ints", "carries", "rush_yds", "rec", "rec_yds", "tds"]
bb = box.reset_index()
bb = bb[(bb[cols].abs().sum(axis=1) > 0) | (bb.targets > 0)]
j = bb.merge(w[["k"] + [c for c in cols if c in w]], on="k", how="outer", suffixes=("_espn", "_nflverse"))
diffs = []
for c in cols:
    if f"{c}_nflverse" not in j:
        continue
    bad = j[(j[f"{c}_espn"].fillna(0) - j[f"{c}_nflverse"].fillna(0)).abs() > 0.01]
    diffs += [(r.k, c, getattr(r, f"{c}_espn"), getattr(r, f"{c}_nflverse")) for r in bad.itertuples()]
print(f"ESPN box vs nflverse week 16 (3 games): {len(bb)} ESPN players with a stat, {len(w)} nflverse rows; "
      f"stat differences: {len(diffs)}")
for x in diffs:
    print("  ", x)


def final(sport, player, stat):
    k = key(player)
    if sport == "nba":
        return float(sum(nba.loc[k][s] for s in stat.split("+"))) if k in nba.index else np.nan
    if k in box.index:
        return float(box.loc[k][NFLMAP[stat]])
    return 0.0 if k in ON_FIELD else np.nan


def board(path):
    b = pd.read_csv(path)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"])


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


FILES = [("daily1225", 0), ("pretip1225", 1)]
rows = []
for tag, pri in FILES:
    f = pd.read_csv(f"history/preflight/2026-12-25-extra-{tag}.csv")
    for bp, x in f.groupby("board"):
        b = board(f"data/{bp}")
        for r in x.itertuples():
            q = b[(b.k == key(r.player)) & (b.stat == r.stat) & (b.line == r.line)]
            q = q.iloc[0] if len(q) else None
            price = np.nan if q is None else q[r.side]
            mp = np.nan if q is None else (q.model_over if r.side == "over" else 1 - q.model_over)
            other = np.nan if q is None else q["under" if r.side == "over" else "over"]
            dk = (implied_prob(price) / (implied_prob(price) + implied_prob(other)) if price == price and other == other
                  else (implied_prob(price) if price == price else np.nan))
            fin = final(r.sport, r.player, r.stat)
            res = "VOID" if np.isnan(fin) else ("W" if (fin > r.line) == (r.side == "over") else "L")
            rows.append(dict(file=tag, pri=pri, board=bp, sport=r.sport, game=r.game, player=r.player, team=r.team,
                             stat=r.stat, side=r.side, line=r.line, price=price, model_p=mp, dk_nv=dk,
                             mu=None if q is None else q.mu, verdict=r.verdict, final=fin, result=res,
                             off_snaps=OFF_SNAPS.get(key(r.player), np.nan),
                             profit=np.nan if res == "VOID" else profit(price, res == "W"),
                             imp=implied_prob(price) if price == price else np.nan, reasons=str(r.reasons)))
g = pd.DataFrame(rows)
g["k"] = g.player.map(key)
g.to_csv(f"{A}/gate_sides_graded.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)


def rec(x):
    x = x[x.result != "VOID"]
    return pd.Series({"n": len(x), "W": int((x.result == "W").sum()), "L": int((x.result == "L").sum()),
                      "units": round(x.profit.sum(), 2), "exp_W_DK": round(x.dk_nv.sum(), 2),
                      "exp_W_model": round(x.model_p.sum(), 2)})


for tag, x in g.groupby("file", sort=False):
    print(f"\n== {tag}: {rec(x).to_dict()}; without TDs: {rec(x[x.stat != 'anytime_td']).to_dict()}")
    print(x[["sport", "game", "player", "stat", "side", "line", "price", "mu", "model_p", "dk_nv", "final", "off_snaps",
             "result", "profit"]].round(3).to_string(index=False))
u = g.sort_values("pri", kind="stable").drop_duplicates(["k", "stat", "side", "line"], keep="first")
u.to_csv(f"{A}/gate_sides_unique.csv", index=False)
print(f"\n== distinct sides (first verdict, 11:47 first): {len(u)}: {rec(u).to_dict()}")
for sp, x in u.groupby("sport"):
    print(f"   {sp}: {rec(x).to_dict()}; without TDs {rec(x[x.stat != 'anytime_td']).to_dict()}; "
          f"TDs {rec(x[x.stat == 'anytime_td']).to_dict()}")
FLAGS = {"TD single only": r"TD = single only", "raw edge (BLOCK)": r"BLOCK: raw edge", "raw edge (WARN)": r"WARN: raw edge",
         "line vs season": r"BLOCK: line .* vs season", "model vs line": r"BLOCK: model .* vs line",
         "market check": r"BLOCK: market check", "rule: low volume / edge too big": r"BLOCK: rule: (?:low volume|edge too big)",
         "role changed": r"BLOCK: role changed", "bet type off": r"bet type is off", "weather": r"weather at"}
print("\nby flag (distinct sides; a side can carry several):")
for lab, pat in FLAGS.items():
    x = u[u.reasons.str.contains(pat, regex=True)]
    if len(x):
        print(f"  {lab}: {rec(x).to_dict()}")
# running NFL BLOCK tally (one row per side, first verdict): Dec 19-24 from the Dec 25 review's gate_sides.py
prev = dict(W=89, L=122, units=5.42, tdW=10, tdL=41, tdu=15.45, xW=79, xL=81, xu=-10.03)
nf = u[u.sport == "nfl"]
nt, td = nf[nf.stat != "anytime_td"], nf[nf.stat == "anytime_td"]
a, b_ = rec(nt), rec(td)
print(f"\nNFL BLOCKs, Dec 19-25: {prev['W'] + a.W + b_.W}-{prev['L'] + a.L + b_.L}, "
      f"{prev['units'] + a.units + b_.units:+.2f}u ({prev['W'] + prev['L'] + a.n + b_.n}); "
      f"TDs {prev['tdW'] + b_.W}-{prev['tdL'] + b_.L}, {prev['tdu'] + b_.units:+.2f}u ({prev['tdW'] + prev['tdL'] + b_.n}); "
      f"without TDs {prev['xW'] + a.W}-{prev['xL'] + a.L}, {prev['xu'] + a.units:+.2f}u ({prev['xW'] + prev['xL'] + a.n})")
