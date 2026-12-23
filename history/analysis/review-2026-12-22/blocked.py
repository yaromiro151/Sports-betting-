"""Dec 22 review: the blocked-picks record for Mon Dec 21 (first day at the learned weight 0.10). Every side in the two
Dec 21 preflight files graded as if bet (1 unit at the DK price on the board the file was run against):
  - history/preflight/2026-12-21-extra-daily1221.csv (11:47 run, fd03fac: data/priced_2026-12-21.csv and
    data/nfl_priced_2026-12-21.csv; 9 sides, all BLOCK: the 9 sides staking.single staked at 0.10)
  - history/preflight/2026-12-21-extra-pretip1221.csv (pre-tip, dc8be00: data/priced_2026-12-21-pretip.csv; the NFL board
    was not re-priced, so its sides use data/nfl_priced_2026-12-21.csv; 20 sides, 19 BLOCK, 1 WAIT)
One row per side (sport, player, stat, side, line): the first verdict (11:47 first) and that file's price. A side whose
line is not on the board (an alt rung or a player missing from the board) is graded at the board's line for that stat
when it has one (hit rate only otherwise). NBA finals from the ESPN box, NFL from the ESPN summary (nfl_kc.py).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/blocked.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-22"
NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))

nba = props.load_boxscores(2027)
nba = nba[nba.game_date.astype(str) == "2026-12-21"].copy()
nba["k"] = nba.player.map(key)
nba = nba.drop_duplicates("k").set_index("k")
nfl = pd.read_csv(f"{A}/nfl_box_kc_dec21.csv")
nfl["k"] = nfl.player.map(key)
nfl = nfl.drop_duplicates("k").set_index("k")


def final(sport, player, stat):
    k = key(player)
    t = nba if sport == "nba" else nfl
    if k not in t.index:
        return np.nan, np.nan
    r = t.loc[k]
    if sport == "nba":
        return float(sum(float(r[s]) for s in stat.split("+"))), float(r["min"])
    return float(r[NFLMAP[stat]]), np.nan


def board(path):
    b = pd.read_csv(path)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"])


BOARDS = {"daily1221": (board("data/priced_2026-12-21.csv"), board("data/nfl_priced_2026-12-21.csv")),
          "pretip1221": (board("data/priced_2026-12-21-pretip.csv"), board("data/nfl_priced_2026-12-21.csv"))}


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


rows = []
for pri, (tag, (bnba, bnfl)) in enumerate(BOARDS.items()):
    f = pd.read_csv(f"history/preflight/2026-12-21-extra-{tag}.csv")
    for r in f.itertuples():
        b = bnba if r.sport == "nba" else bnfl
        q = b[(b.k == key(r.player)) & (b.stat == r.stat) & (b.line == r.line)]
        on_board = len(q) > 0
        if not on_board:                       # alt rung: the board's line for this stat (hit rate at the gate's line)
            q = b[(b.k == key(r.player)) & (b.stat == r.stat)]
        q = q.iloc[0] if len(q) else None
        price = np.nan if q is None or not on_board else q[r.side]
        mp = np.nan if q is None or not on_board else (q.model_over if r.side == "over" else 1 - q.model_over)
        fin, mins = final(r.sport, r.player, r.stat)
        res = "VOID" if np.isnan(fin) or (r.sport == "nba" and mins == 0) else (
            "W" if (fin > r.line) == (r.side == "over") else "L")
        rows.append(dict(file=tag, pri=pri, sport=r.sport, game=r.game, player=r.player, stat=r.stat, side=r.side,
                         line=r.line, board_line=None if q is None else q.line, price=price, model_p=mp,
                         verdict=r.verdict, final=fin, mins=mins, result=res,
                         profit=np.nan if res == "VOID" or price != price else profit(price, res == "W"),
                         imp=implied_prob(price) if price == price else np.nan, reasons=str(r.reasons)))
g = pd.DataFrame(rows)
g["k"] = g.player.map(key)
g.to_csv(f"{A}/blocked_graded.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)


def rec(x):
    x = x[x.result != "VOID"]
    p = x[x.price.notna()]
    return pd.Series({"n": len(x), "W": int((x.result == "W").sum()), "L": int((x.result == "L").sum()),
                      "units": round(p.profit.sum(), 2), "exp_W_at_price": round(p.imp.sum(), 2),
                      "model_exp_W": round(p.model_p.sum(), 2), "n_priced": len(p)})


for tag, x in g.groupby("file"):
    print(f"\n== {tag} by sport/verdict"); print(x.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
    print(x[["sport", "player", "stat", "side", "line", "board_line", "price", "model_p", "verdict", "final", "mins",
             "result", "profit"]].to_string(index=False))
u = g.sort_values("pri").drop_duplicates(["sport", "k", "stat", "side", "line"], keep="first")
u.to_csv(f"{A}/blocked_unique.csv", index=False)
print("\n== unique sides (first verdict, 11:47 first):", len(u), "VOID", int((u.result == "VOID").sum()))
print(u.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
print("all:", rec(u).to_dict())
print("NBA:", rec(u[u.sport == "nba"]).to_dict(), " NFL:", rec(u[u.sport == "nfl"]).to_dict())
b = u[u.verdict == "BLOCK"].copy()
b["kind"] = np.where(b.reasons.str.contains("INFORMATION BLOCK", regex=False), "information",
                     np.where(b.reasons.str.contains("bet type is off|BLOCK: rule|TD = single only", regex=True),
                              "caution: policy", "caution: market / edge size"))
print("\nBLOCK sides by class (if overridden:):")
print(b.groupby(["sport", "kind"]).apply(rec, include_groups=False).to_string())
for lab, pat in {"bet type off": r"bet type is off", "fresh absence WARN": r"WARN: fresh absence",
                 "raw edge": r"raw edge", "role changed": r"BLOCK: role changed",
                 "replacement starter WARN": r"likely replacement starter|new starter"}.items():
    x = u[u.reasons.str.contains(pat, regex=True)]
    print(f"flag {lab}: {rec(x).to_dict()}")
