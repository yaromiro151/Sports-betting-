"""Dec 26 review: three running NFL records, built from the saved boards and preflight files (Nov 29 - Dec 25).
1. Weather homes, board-wide: two-sided passing and receiving props (pass att / cmp / yds, rec, rec yds) in games whose
   home team was on that day's --wx list, over hit rate against DK's no-vig price and the model. Rows come from
   nfl_calibration.csv (nfl_calibration.py: last board of each date, graded from nflverse weekly). Weather homes:
   Dec 6 TEN, CHI, CLE, PIT (2026-12-06-audit.md, forecast rain / storms / wind); Dec 13 CLE, CIN, SEA (--wx in
   2026-12-13-audit.md); Dec 20 GB (rain); Dec 21 KC (wind 17-20 mph); Dec 24 PHI (rain); Dec 25 CHI (wind 20 mph at kick, --wx CHI in the 11:47 run). Rushing overs and every other
   game are shown for comparison.
2. The gate's weather BLOCK sides (`BLOCK: weather at ...` in any pregame preflight file), graded as if bet.
3. The gate's QB-change sides (`BLOCK: QB change` / `rule: QB change` in any pregame preflight file), graded as if bet.
For 2 and 3: one row per (date, player, stat, side, line), first file of the day (11:47 before pre-tip, the day's file
before a re-run), 1 unit at the DK price on the board the file was run against (its `board` column, else
data/nfl_priced_<date>.csv). Finals from nflverse weekly (player, team, opponent, week of the game). A player with no
row that week (no snaps) is VOID.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/nfl_records.py"""
import glob
import re
import numpy as np
import pandas as pd
from sportsedge import props, nflprops, store
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-26"
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
WX = {"2026-12-06": {"TEN", "CHI", "CLE", "PIT"}, "2026-12-13": {"CLE", "CIN", "SEA"}, "2026-12-20": {"GB"},
      "2026-12-21": {"KC"}, "2026-12-24": {"PHI"}, "2026-12-25": {"CHI"}}
PR = ["pass_att", "pass_cmp", "pass_yds", "rec", "rec_yds"]

# 1. board-wide
c = pd.read_csv(f"{A}/nfl_calibration.csv")
c["home"] = c.game.str.split(" @ ").str[1].str.strip()
c["wx"] = [h in WX.get(d, set()) for d, h in zip(c.date, c.home)]
c["grp"] = np.where(c.stat.isin(["pass_att", "pass_cmp", "pass_yds"]), "QB volume / yards",
                    np.where(c.stat.isin(["rec", "rec_yds"]), "receiving", "rushing"))


def hit(x):
    return f"{int(x.won.sum())} of {len(x)} ({x.won.mean():.1%}); DK {x.dk.mean():.1%}, model {x.model_over.mean():.1%}"


print("1. Passing + receiving overs, weather homes, by game:")
for (d, g), x in c[c.wx & c.stat.isin(PR)].groupby(["date", "game"]):
    print(f"   {d} {g}: {hit(x)}")
w = c[c.wx & c.stat.isin(PR)]
print(f"   ALL weather homes ({w.game.nunique()} games): {hit(w)}")
print(f"     QB volume / yards: {hit(w[w.grp == 'QB volume / yards'])}")
print(f"     receiving: {hit(w[w.grp == 'receiving'])}")
print(f"     before Dec 25: {hit(w[w.date < '2026-12-25'])}")
games = w.groupby(["date", "game"]).won.mean()
print(f"     games where passing / receiving overs hit under DK's price: {int((games < w.groupby(['date', 'game']).dk.mean()).sum())} "
      f"of {len(games)}")
o = c[~c.wx & c.stat.isin(PR)]
print(f"   every other game ({o.groupby(['date', 'game']).ngroups} games): {hit(o)}")
r = c[c.wx & (c.grp == "rushing")]
print(f"   rushing overs, weather homes: {hit(r)}; other games: {hit(c[~c.wx & (c.grp == 'rushing')])}")
# a 2x2 test of the hit-rate difference (weather vs other), as a rough check
from math import sqrt
p1, n1, p2, n2 = w.won.mean(), len(w), o.won.mean(), len(o)
p = (w.won.sum() + o.won.sum()) / (n1 + n2)
z = (p1 - p2) / sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
print(f"   weather minus other: {p1 - p2:+.1%} (z {z:.2f}); DK priced the difference at {w.dk.mean() - o.dk.mean():+.1%}")

# 2 and 3: the gate's sides
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
wk = nflprops.load(2026)
wk["k"] = wk.player.map(key)
wk = wk.drop_duplicates(["k", "team", "opp", "week"]).set_index(["k", "team", "opp", "week"]).sort_index()
g = store.load_games("nfl")
g = g[g.game_id.astype(str).str.startswith("2026_")].copy()
g["d"] = g.game_date.astype(str).str[:10]
WEEK = {}
for x in g.itertuples():
    a, h = x.game_id.split("_")[2:4]
    WEEK[(x.d, a)] = WEEK[(x.d, h)] = int(x.game_id.split("_")[1])
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
     "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
     "anytime_td": "tds"}
BOARDS = {}


def board(name):
    if name not in BOARDS:
        b = pd.read_csv(f"data/{name}")
        b["k"] = b.player.map(key)
        BOARDS[name] = b.drop_duplicates(["k", "stat", "line"])
    return BOARDS[name]


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


def file_rank(f):
    n = f.split("/")[-1]
    return (n[:10], 0 if re.match(r"\d{4}-\d\d-\d\d\.csv", n) else 1 if "daily" in n else 2 if "pretip" in n else
            3 if "rerun" in n else 1, n)


rows = []
for f in sorted(glob.glob("history/preflight/2026-*.csv"), key=file_rank):
    if "-live-" in f or "-ht-" in f:
        continue
    try:
        p = pd.read_csv(f)
    except Exception:
        continue
    if not {"sport", "reasons", "player", "stat", "side", "line"} <= set(p.columns):
        continue
    p = p[(p.sport == "nfl") & p.reasons.astype(str).str.contains(r"BLOCK: weather at|QB change", regex=True)]
    d = f.split("/")[-1][:10]
    for x in p.itertuples():
        bn = getattr(x, "board", None)
        bn = bn if isinstance(bn, str) and bn.startswith("nfl_") else f"nfl_priced_{d}.csv"
        b = board(bn)
        q = b[(b.k == key(x.player)) & (b.stat == x.stat) & (b.line == x.line)]
        q = q.iloc[0] if len(q) else None
        price = np.nan if q is None else q[x.side]
        other = np.nan if q is None else q["under" if x.side == "over" else "over"]
        dk = (implied_prob(price) / (implied_prob(price) + implied_prob(other)) if price == price and other == other
              else (implied_prob(price) if price == price else np.nan))
        team = x.team
        opp = [t.strip() for t in x.game.split("@") if t.strip() != team][0]
        try:
            fin = float(wk.loc[(key(x.player), team, opp, WEEK.get((d, team)))][M[x.stat]])
        except KeyError:
            fin = np.nan
        res = "VOID" if fin != fin else ("W" if (fin > x.line) == (x.side == "over") else "L")
        rows.append(dict(date=d, file=f.split("/")[-1], player=x.player, team=team, stat=x.stat, side=x.side,
                         line=x.line, verdict=x.verdict, price=price, dk_nv=dk,
                         model_p=np.nan if q is None else (q.model_over if x.side == "over" else 1 - q.model_over),
                         final=fin, result=res,
                         profit=np.nan if res == "VOID" or price != price else profit(price, res == "W"),
                         weather="BLOCK: weather at" in x.reasons, qb=("QB change" in x.reasons),
                         reasons=x.reasons))
S = pd.DataFrame(rows)
S["k"] = S.player.map(key)
S = S.drop_duplicates(["date", "k", "stat", "side", "line"], keep="first")
S.to_csv(f"{A}/nfl_records_sides.csv", index=False)


def rec(x):
    x = x[x.result != "VOID"]
    pr = x[x.price.notna()]
    return (f"{int((x.result == 'W').sum())}-{int((x.result == 'L').sum())}, {pr.profit.sum():+.2f}u "
            f"({len(x)} graded, {len(pr)} priced; DK expected {pr.dk_nv.sum():.1f} wins, model {pr.model_p.sum():.1f})")


for lab, col in [("2. Weather BLOCK sides", "weather"), ("3. QB-change sides", "qb")]:
    x = S[S[col]]
    print(f"\n{lab}: {rec(x)}")
    for d, y in x.groupby("date"):
        print(f"   {d}: {rec(y)}")
    if col == "weather":
        for lab2, pat in [("passing / receiving overs", "no passing"), ("rushing unders", "no rushing")]:
            print(f"   {lab2}: {rec(x[x.reasons.str.contains(pat)])}")
    else:
        for lab2, sel in [("overs", x.side == "over"), ("unders", x.side == "under"),
                          ("the QB's own lines", x.stat.str.startswith("pass_")),
                          ("receivers / backs", ~x.stat.str.startswith("pass_"))]:
            print(f"   {lab2}: {rec(x[sel])}")
    print(x[["date", "player", "stat", "side", "line", "price", "model_p", "final", "result", "profit"]].round(3)
          .to_string(index=False))
