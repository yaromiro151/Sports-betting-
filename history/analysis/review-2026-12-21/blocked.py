"""Dec 21 review: the blocked-picks record for Sun Dec 20. Every side in the two Dec 20 preflight files graded as if bet
(1 unit at the DK price on the board the file was run against):
  - history/preflight/2026-12-20-extra-daily1220.csv (11:47 run, 5c1231c boards: data/priced_2026-12-20.csv and
    data/nfl_priced_2026-12-20.csv; 203 sides: 188 BLOCK, 2 WAIT, 13 WARN incl. the Challenge row)
  - history/preflight/2026-12-20-extra-pretip1220.csv (pre-tip, fd14022: data/priced_2026-12-20-pretip.csv; the NFL
    board was not re-priced, so its sides use data/nfl_priced_2026-12-20.csv)
One row per side (sport, player, stat, side, line): the first verdict (11:47 first) and that file's price, as in the
Dec 20 review. NBA finals from the ESPN box, NFL from nflprops.load (week 15, nflverse; Dec 20 games: completions, INT, pass TDs).
A side with no box line is VOID. Block reasons are tallied per flag (a side can carry several).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-21/blocked.py"""
import re
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-21"
NFLMAP = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
          "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
          "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))

nba = props.load_boxscores(2027)
nba = nba[nba.game_date.astype(str) == "2026-12-20"].copy()
nba["k"] = nba.player.map(key)
nba = nba.drop_duplicates("k").set_index("k")
nfl = pd.read_csv(f"{A}/nfl_box_w15_dec20.csv")
nfl["k"] = nfl.player.map(key)
nfl = nfl.drop_duplicates("k").set_index("k")


def final(sport, player, stat):
    k = key(player)
    t = nba if sport == "nba" else nfl
    if k not in t.index:
        return np.nan
    r = t.loc[k]
    if sport == "nba":
        return float(sum(float(r[s]) for s in stat.split("+")))
    return float(r[NFLMAP[stat]])


def board(path):
    b = pd.read_csv(path)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"]).set_index(["k", "stat", "line"])


BOARDS = {"daily1220": (board("data/priced_2026-12-20.csv"), board("data/nfl_priced_2026-12-20.csv")),
          "pretip1220": (board("data/priced_2026-12-20-pretip.csv"), board("data/nfl_priced_2026-12-20.csv"))}


def profit(price, won):
    return -1.0 if not won else (price / 100 if price > 0 else 100 / -price)


FLAGS = {"bet type off": r"bet type is off", "raw edge": r"BLOCK: raw edge", "market check": r"BLOCK: market check",
         "role changed (minutes)": r"BLOCK: role changed", "line vs season (role/news)": r"BLOCK: line [\d.]+ vs season",
         "model vs line": r"BLOCK: model [\d.]+ vs line", "rule (role player / not a star / low volume / TD)": r"BLOCK: rule",
         "team mismatch (data)": r"BLOCK: data says he plays for", "anytime TD (single only)": r"TD = single only",
         "late line move": r"BLOCK: late line move", "questionable / Out": r"BLOCK: (?:player is|QUESTIONABLE|OUT)"}
rows = []
for pri, (tag, (bnba, bnfl)) in enumerate(BOARDS.items()):
    f = pd.read_csv(f"history/preflight/2026-12-20-extra-{tag}.csv")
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
        rows.append(dict(file=tag, pri=pri, sport=r.sport, game=r.game, player=r.player, stat=r.stat, side=r.side,
                         line=r.line, price=price, model_p=mp, verdict=r.verdict, final=fin, result=res,
                         profit=np.nan if res == "VOID" or price != price else profit(price, res == "W"),
                         imp=implied_prob(price) if price == price else np.nan, reasons=str(r.reasons)))
g = pd.DataFrame(rows)
g["k"] = g.player.map(key)
for lab, pat in FLAGS.items():
    g[lab] = g.reasons.str.contains(pat, regex=True)
g.to_csv(f"{A}/blocked_graded.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)


def rec(x):
    x = x[x.result != "VOID"]
    p = x[x.price.notna()]
    return pd.Series({"n": len(x), "W": int((x.result == "W").sum()), "L": int((x.result == "L").sum()),
                      "units": round(p.profit.sum(), 2), "exp_W_at_price": round(p.imp.sum(), 1),
                      "model_exp_W": round(p.model_p.sum(), 1), "n_priced": len(p)})


for tag, x in g.groupby("file"):
    print(f"\n== {tag} by sport/verdict"); print(x.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
u = g.sort_values("pri").drop_duplicates(["sport", "k", "stat", "side", "line"], keep="first")
u.to_csv(f"{A}/blocked_unique.csv", index=False)
print("\n== unique sides (first verdict, 11:47 first):", len(u), "VOID", int((u.result == "VOID").sum()))
print(u.groupby(["sport", "verdict"]).apply(rec, include_groups=False).to_string())
print("all:", rec(u).to_dict())
print("NFL without anytime TDs:", rec(u[(u.sport == "nfl") & (u.stat != "anytime_td")]).to_dict())
print("NFL anytime TDs:", rec(u[(u.sport == "nfl") & (u.stat == "anytime_td")]).to_dict())
print("\nby sport/side:"); print(u.groupby(["sport", "side"]).apply(rec, include_groups=False).to_string())
print("\nBLOCK flags (a side can carry several):")
fr = []
for lab in FLAGS:
    for sp in ("nba", "nfl"):
        x = u[u[lab] & (u.verdict == "BLOCK") & (u.sport == sp)]
        if len(x):
            fr.append(dict(flag=lab, sport=sp, **rec(x).to_dict()))
print(pd.DataFrame(fr).to_string(index=False))
print("\nunique sides:")
print(u[["file", "sport", "game", "player", "stat", "side", "line", "price", "model_p", "verdict", "final", "result",
         "profit"]].to_string(index=False))
print("\nVOID:", u[u.result == "VOID"][["sport", "player", "stat", "side", "line", "verdict"]].to_string(index=False))
# the pre-tip file's verdict on the same side, where it changed
IX = ["sport", "k", "stat", "side", "line"]     # the Challenge row repeats an extra row in the 11:47 file
pt = g[g.file == "pretip1220"].drop_duplicates(IX).set_index(IX).verdict
dl = g[g.file == "daily1220"].drop_duplicates(IX).set_index(IX).verdict
ch = pd.concat([dl.rename("v1147"), pt.rename("vpretip")], axis=1)
print("\nverdict at 11:47 vs pre-tip (sides in both, changed):")
print(ch[ch.v1147.notna() & ch.vpretip.notna() & (ch.v1147 != ch.vpretip)].to_string())
print("pre-tip only sides:", int((ch.v1147.isna()).sum()), " 11:47 only:", int(ch.vpretip.isna().sum()))

# one class per BLOCKed side, from preflight's own `if overridden:` line (MISTAKES #70): INFORMATION (role, news, model
# far from the line, team mismatch, Out) or caution only (policy: bet type off, rules, TDs; market: raw edge, market check)
b = u[u.verdict == "BLOCK"].copy()
b["kind"] = np.where(b.reasons.str.contains("INFORMATION BLOCK", regex=False), "information",
                     np.where(b.reasons.str.contains("bet type is off|BLOCK: rule|TD = single only", regex=True),
                              "caution: policy", "caution: market / edge size"))
print("\nBLOCK sides by class (if overridden:):")
print(b.groupby(["sport", "kind"]).apply(rec, include_groups=False).to_string())
print(b.groupby("kind").apply(rec, include_groups=False).to_string())
print(b[b.sport == "nba"][["player", "stat", "side", "line", "final", "result", "kind"]].to_string(index=False))
