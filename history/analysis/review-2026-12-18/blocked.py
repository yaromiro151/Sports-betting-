"""Dec 18 review: the blocked-picks record for Thu Dec 17. Every side in the two Dec 17 preflight files graded as if bet
(1 unit at the DK price on the board the file was run against):
  - history/preflight/2026-12-17-extra-daily1217.csv (16:48Z boards: 30 BLOCK, 6 WARN; NBA 3 games + TNF)
  - history/preflight/2026-12-17-extra-sf1217.csv (23:31Z board: the 49ers props, 10 BLOCK, 2 WARN)
NBA finals from the ESPN box (props.load_boxscores), NFL from the TNF ESPN box (tnf_box.csv; Purdy 1 INT, Herbert 0).
A side with no box line (DNP, or played without a stat) is VOID and kept out of the record.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-18/blocked.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-18"
INTS = {"brockpurdy": 1.0, "justinherbert": 0.0}           # ESPN passing line (the box parser skips INT)
NFLMAP = {"pass_att": "attempts", "pass_yds": "pass_yds", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries",
          "rush_yds": "rush_yds"}
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))

nba = props.load_boxscores(2027)
nba = nba[nba.game_date.astype(str) == "2026-12-17"].copy()
nba["k"] = nba.player.map(key)
nba = nba.set_index("k")
nfl = pd.read_csv(f"{A}/tnf_box.csv")
nfl["k"] = nfl.player.map(key)
nfl = nfl.set_index("k")


def final(sport, player, stat):
    k = key(player)
    if sport == "nba":
        if k not in nba.index:
            return np.nan
        r = nba.loc[k]
        return float(sum(float(r[s]) for s in stat.split("+")))
    if stat == "pass_int":
        return INTS.get(k, np.nan)
    if k not in nfl.index:
        return np.nan
    r = nfl.loc[k]
    if stat == "anytime_td":
        return float(r.tds)
    return float(r[NFLMAP[stat]])


def board(path):
    b = pd.read_csv(path)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"]).set_index(["k", "stat", "line"])


BOARDS = {"daily1217": (board(f"{A}/priced_1648.csv"), board(f"{A}/nfl_priced_1649.csv")),
          "sf1217": (None, board("data/nfl_priced_2026-12-17.csv"))}


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


rows = []
for tag, (bnba, bnfl) in BOARDS.items():
    f = pd.read_csv(f"history/preflight/2026-12-17-extra-{tag}.csv")
    for r in f.itertuples():
        b = bnba if r.sport == "nba" else bnfl
        try:
            q = b.loc[(key(r.player), r.stat, r.line)]
        except KeyError:
            q = None
        price = np.nan if q is None else q[r.side]
        mp = np.nan if q is None else (q.model_over if r.side == "over" else 1 - q.model_over)
        fin = final(r.sport, r.player, r.stat)
        res = "VOID" if np.isnan(fin) else ("W" if (fin > r.line) == (r.side == "over") else "L")
        flags = "; ".join(sorted(set(re.findall(r"BLOCK: ([a-z ]+?)(?::| \d|$)", str(r.reasons)))))
        rows.append(dict(file=tag, sport=r.sport, game=r.game, player=r.player, stat=r.stat, side=r.side, line=r.line,
                         price=price, model_p=mp, verdict=r.verdict, final=fin, result=res,
                         profit=np.nan if res == "VOID" else profit(price, res == "W"),
                         imp=implied_prob(price) if price == price else np.nan, flags=flags, reasons=r.reasons))
g = pd.DataFrame(rows)
g.to_csv(f"{A}/blocked_graded.csv", index=False)
pd.set_option("display.width", 250)
print(g[["file", "sport", "player", "stat", "side", "line", "price", "model_p", "verdict", "final", "result", "profit"]].to_string())


def rec(x):
    x = x[x.result != "VOID"]
    return pd.Series({"n": len(x), "W": int((x.result == "W").sum()), "L": int((x.result == "L").sum()),
                      "units": round(x.profit.sum(), 2), "exp_W_at_price": round(x.imp.sum(), 1),
                      "model_exp_W": round(x.model_p.sum(), 1)})


u = g.sort_values("file", ascending=False).drop_duplicates(["player", "stat", "side"])   # one row per side (the 23:31Z SF price where both)
u2 = g[g.file == "sf1217"]
print("\ndaily1217 by sport/verdict:"); print(g[g.file == "daily1217"].groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
print("\nsf1217 by verdict:"); print(u2.groupby("verdict").apply(rec, include_groups=False).to_string())
print("\nall unique sides (a side in both files counted once):"); print(u.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
print("\nunique by sport/side:"); print(u.groupby(["sport", "side"]).apply(rec, include_groups=False).to_string())
nt = u[u.stat != "anytime_td"]
print("\nunique, without anytime TDs:"); print(nt.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
print("\nTDs:"); print(rec(u[u.stat == "anytime_td"]).to_dict())
for pat, lab in [("raw edge", "raw edge"), ("role or news changed", "line vs season (role/news changed)"),
                 ("data error or news", "model vs line gap"), ("market check", "market check"),
                 ("bet type is off", "bet type off"), ("role changed: ", "role changed (minutes)"),
                 ("rule: low volume", "low volume"), ("QUESTIONABLE", "questionable")]:
    x = u[u.reasons.str.contains(pat, regex=False) & (u.verdict == "BLOCK")]
    print(f"BLOCK flag '{lab}': {rec(x).to_dict()}")
