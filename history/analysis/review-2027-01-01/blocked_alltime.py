"""Jan 1 review: the NBA pregame blocked-picks record, Dec 6-31 (no NBA Dec 24). Same code as the Dec 29 review's, without fun mode's price-picked sides. Every NBA side in a pregame preflight file
(history/preflight/<date>.csv, <date>-*.csv; not -live-, -ht-, audits) graded against the ESPN box as if bet, one row per
(date, player, stat, side, line), verdict from the first file that has it (the <date>.csv, then extras by name, then the
-rerun). Price: the DK price for that side on data/priced_<date>*.csv (first board that has the line); no price = hit
rate only. A side whose player has no box line is VOID. Whether it was logged in prop_picks.csv is marked.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/blocked_alltime.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2027-01-01"
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["k"] = box.player.map(key)
box = box.drop_duplicates(["game_date", "k"]).set_index(["game_date", "k"])
recs = []
for d in pd.date_range("2026-12-06", "2026-12-31").strftime("%Y-%m-%d"):
    fs = [Path(f"history/preflight/{d}.csv")] + sorted(p for p in Path("history/preflight").glob(f"{d}-*.csv")
                                                       if not re.search(r"-(live|ht)-|rerun|mnf-half|tnf-half", p.name)) \
         + [Path(f"history/preflight/{d}-rerun.csv")]
    for i, f in enumerate(fs):
        if f.exists() and f.stat().st_size > 5:
            x = pd.read_csv(f)
            if "verdict" not in x or "sport" not in x:
                continue
            if d >= "2026-12-27":       # fun mode picks by price, not by the model: its shortlist and bets aren't part of this record
                if f.name in (f"{d}-extra-{d}.csv", f"{d}-extra-fun-am.csv", f"{d}-extra-pretip1228.csv", "2026-12-30-extra-fun_queta_last.csv", "2026-12-31-extra-flem.csv"):
                    continue
                x = x[x.source != "challenge"]
            recs.append(x[x.sport == "nba"].assign(date=d, pri=i, file=f.name))
R = pd.concat(recs, ignore_index=True)
R["k"] = R.player.map(key)
R = R.sort_values("pri").drop_duplicates(["date", "k", "stat", "side", "line"], keep="first")
boards = {}


def price(d, k, stat, line, side):
    if d not in boards:
        bs = []
        # Dec 18 / Dec 19: data/priced_<date>.csv is the pre-tip board; the 11:47 board (f7bb517 / 4df9ebe) is tried first.
        # Dec 20: data/priced_2026-12-20.csv is the 11:47 board (5c1231c), tried before -pretip (it sorts first by name)
        extra = {"2026-12-18": [Path("history/analysis/review-2026-12-19/priced_1649.csv")],
                 "2026-12-19": [Path("history/analysis/review-2026-12-20/priced_1648.csv")],
                 "2026-12-20": [Path("data/priced_2026-12-20.csv")], "2026-12-21": [Path("data/priced_2026-12-21.csv")]}.get(d, [])
        for f in extra + sorted(Path("data").glob(f"priced_{d}*.csv")):
            b = pd.read_csv(f)
            if {"player", "stat", "line", "over", "under"} <= set(b.columns):
                bs.append(b.assign(k=b.player.map(key))[["k", "stat", "line", "over", "under"]])
        boards[d] = pd.concat(bs).drop_duplicates(["k", "stat", "line"]) if bs else pd.DataFrame()
    b = boards[d]
    if not len(b):
        return np.nan
    q = b[(b.k == k) & (b.stat == stat) & (b.line == line)]
    return float(q.iloc[0][side]) if len(q) and pd.notna(q.iloc[0][side]) else np.nan


def final(d, k, stat):
    if (d, k) not in box.index:
        return np.nan
    r = box.loc[(d, k)]
    try:
        return float(sum(float(r[s]) for s in stat.split("+")))
    except KeyError:
        return np.nan


R["final"] = [final(d, k, s) for d, k, s in zip(R.date, R.k, R.stat)]
R["price"] = [price(d, k, s, l, sd) for d, k, s, l, sd in zip(R.date, R.k, R.stat, R.line, R.side)]
R = R[R.final.notna()].copy()
R["won"] = np.where(R.side == "over", R.final > R.line, R.final < R.line)
R["profit"] = [np.nan if p != p else (-1.0 if not w else (p / 100 if p > 0 else 100 / -p)) for p, w in zip(R.price, R.won)]
R["imp"] = R.price.map(lambda p: implied_prob(p) if p == p else np.nan)
P = pd.read_csv("history/prop_picks.csv")
logged = set(zip(P.date, P.player.map(key), P.stat, P.side, P.line))
R["logged"] = [(d, k, s, sd, l) in logged for d, k, s, sd, l in zip(R.date, R.k, R.stat, R.side, R.line)]
R.drop(columns=["reasons"]).to_csv(f"{A}/blocked_alltime_nba.csv", index=False)


def agg(x):
    p = x[x.price.notna()]
    return pd.Series({"n": len(x), "W": int(x.won.sum()), "hit": round(x.won.mean(), 3), "n_priced": len(p),
                      "units": round(p.profit.sum(), 2), "roi": round(p.profit.mean(), 3) if len(p) else np.nan,
                      "break_even": round(p.imp.mean(), 3) if len(p) else np.nan})


print("dates:", R.date.min(), "to", R.date.max(), "rows", len(R))
print(R.groupby("verdict").apply(agg, include_groups=False).to_string())
print(R.groupby(["verdict", "side"]).apply(agg, include_groups=False).to_string())
print("\nnot logged as a pick:"); print(R[~R.logged].groupby("verdict").apply(agg, include_groups=False).to_string())
FL = {"raw edge (over BLOCK / under 20%+)": r"BLOCK: raw edge", "line vs season (role/news)": r"BLOCK: line [\d.]+ vs season",
      "model vs line gap": r"BLOCK: model [\d.]+ vs line", "market check": r"BLOCK: market check",
      "role changed (minutes)": r"BLOCK: role changed", "rule (role player/not a star/low volume)": r"BLOCK: rule",
      "bet type off": r"bet type is off", "WARN line vs season: check role": r"WARN: line [\d.]+ vs season avg [\d.]+: check role",
      "WARN under the 1.5% bar": r"under the 1.5% bar", "WARN hot run": r"edge from a hot run", "WARN cold run": r"WARN: cold run"}
rows = []
full = R.copy()
full["reasons"] = full.reasons.fillna("")
for lab, pat in FL.items():
    x = full[full.reasons.str.contains(pat, regex=True)]
    for sd in ("over", "under"):
        y = x[x.side == sd]
        if len(y):
            rows.append(dict(flag=lab, side=sd, **agg(y).to_dict()))
print("\nby flag (a side can carry several):"); print(pd.DataFrame(rows).to_string(index=False))
d17 = R[R.date == "2026-12-31"]
print("\nDec 31 sides:", agg(d17).to_dict())

# the "line vs season: check role" WARN: where it was the only thing between the side and a pick (verdict WARN or
# PASS-with-WARN), a BLOCK would have changed the verdict; where the side was already BLOCKed it changes nothing
pat = FL["WARN line vs season: check role"]
lv = full[full.reasons.str.contains(pat, regex=True)].copy()
for v, x in lv.groupby(lv.verdict == "BLOCK"):
    a = agg(x)
    se = np.sqrt(a.hit * (1 - a.hit) / a.n)
    print(f"\nline-vs-season WARN, already BLOCKed={v}: {a.to_dict()}  95% {a.hit - 1.96 * se:.2f}-{a.hit + 1.96 * se:.2f}")
print(lv[lv.verdict != "BLOCK"][["date", "player", "stat", "side", "line", "price", "final", "won", "logged", "verdict"]]
      .to_string(index=False))
lv["ratio"] = lv.reasons.str.extract(r"WARN: line ([\d.]+) vs season avg ([\d.]+)").astype(float).pipe(lambda m: m[0] / m[1])
print(lv.groupby([lv.side, pd.cut(lv.ratio, [0, .8, 1.0, 1.2, 1.4, 9])], observed=True).apply(agg, include_groups=False).to_string())
cr = full[full.reasons.str.contains(FL["WARN cold run"], regex=True)]
print("\ncold-run WARN sides:"); print(cr[["date", "player", "stat", "side", "line", "price", "final", "won", "verdict", "logged"]].to_string(index=False))

hr = full[full.reasons.str.contains(FL["WARN hot run"], regex=True) & (full.side == "over")].copy()
for v, x in hr.groupby(hr.verdict == "BLOCK"):
    print(f"\nhot-run WARN overs, already BLOCKed={v}:", agg(x).to_dict())
print(hr[["date", "player", "stat", "line", "price", "final", "won", "verdict", "logged"]].to_string(index=False))
for d_, x in R.groupby(R.date == "2026-12-31"):
    print("Dec 31" if d_ else "Dec 6-30", x.groupby("verdict").apply(agg, include_groups=False).to_string())
by_night = R[R.verdict == "BLOCK"].groupby("date").apply(agg, include_groups=False)
print("\nBLOCK by night:"); print(by_night.to_string())

# Watch-list WARNs (Dec 20 review). "Decided" = the side had no BLOCK (verdict WARN, WAIT or PASS), so this WARN was
# among the things standing between it and a pick. Reproduces the Dec 19 review's Dec 6-18 counts.
WATCH = {"fresh absence": r"(?:WARN|BLOCK): fresh absence", "season base (edge from the last 5 only)": r"edge from the last 5 only",
         "cold run": r"WARN: cold run", "replacement starter (#35)": r"likely replacement starter",
         "line vs season: check role": FL["WARN line vs season: check role"]}
for lab, pat in WATCH.items():
    x = full[full.reasons.str.contains(pat, regex=True)]
    for sd in ("over", "under"):
        y = x[x.side == sd]
        if not len(y):
            continue
        dec = y[y.verdict != "BLOCK"]
        old, old_d = y[y.date <= "2026-12-22"], dec[dec.date <= "2026-12-22"]
        print(f"WATCH {lab} {sd}: all {agg(y).to_dict()} | decided {agg(dec).to_dict()} | "
              f"Dec 6-22 all {int(old.won.sum())}-{len(old) - int(old.won.sum())}, decided "
              f"{int(old_d.won.sum())}-{len(old_d) - int(old_d.won.sum())} | Dec 23 all "
              f"{int(y[y.date == '2026-12-23'].won.sum())}-{int((~y[y.date == '2026-12-23'].won).sum())}, decided "
              f"{int(dec[dec.date == '2026-12-23'].won.sum())}-{int((~dec[dec.date == '2026-12-23'].won).sum())}")
