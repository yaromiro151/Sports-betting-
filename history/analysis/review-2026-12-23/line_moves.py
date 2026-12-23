"""Dec 23 review: the Dec 7 late-line-move study, re-run out of sample on the saved DK snapshots
(history/consensus/nba_<UTC time>.csv, Dec 4-22). For each prop, the morning line is the first snapshot taken
14:00-20:00Z on the game's ET date (the 11:47 run), and the pre-tip line is the last snapshot taken 30+ minutes after it
and before the game's tip. Graded against the ESPN box (no box line = dropped; pushes dropped).
Columns as in the Dec 7 table: the morning under's hit rate and DK no-vig price, and the under at the new line.
Dec 7 study (Nov 25 - Dec 6, 1,229 props, data/priced_*.csv): rose 1+: morning under 41% vs 47% priced, new-line
under 50% vs 53%; fell 1+: morning under 54% vs 53%, new-line under 37% vs 47%.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-23/line_moves.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-23"
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
snaps = []
for f in sorted(Path("history/consensus").glob("nba_2026-12-*T*.csv")):
    t = pd.Timestamp(f.stem.split("_")[1].replace("T", " ")[:13] + ":" + f.stem[-2:], tz="UTC")
    x = pd.read_csv(f, usecols=["game", "commence", "player", "stat", "line", "over", "under"])
    snaps.append(x.assign(ts=t))
S = pd.concat(snaps, ignore_index=True)
S["commence"] = pd.to_datetime(S.commence, utc=True)
S = S[S.ts < S.commence]                                  # pregame prices only
S["day"] = (S.commence - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")   # ET date of the game
S["k"] = S.player.map(key)
S = S[S.stat.isin(["pts", "reb", "ast", "3pm"])]
hr = S.ts.dt.hour + S.ts.dt.minute / 60
S["ts_day"] = (S.ts - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
morning = S[(S.ts_day == S.day) & (hr >= 14) & (hr < 20)]
first_ts = morning.groupby("day").ts.min()
morning = morning[morning.ts == morning.day.map(first_ts)]
m = morning.drop_duplicates(["day", "k", "stat"]).set_index(["day", "k", "stat"])
late = S[S.ts >= S.day.map(first_ts) + pd.Timedelta(minutes=30)].sort_values("ts")
t = late.drop_duplicates(["day", "k", "stat"], keep="last").set_index(["day", "k", "stat"])
J = m[["game", "line", "over", "under", "ts"]].join(t[["line", "over", "under", "ts"]], rsuffix="_tip", how="inner")
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["k"] = box.player.map(key)
box = box.drop_duplicates(["game_date", "k"]).set_index(["game_date", "k"])


def final(d, k, stat):
    if (d, k) not in box.index:
        return np.nan
    return float(box.loc[(d, k)][stat])


J = J.reset_index()
J["final"] = [final(d, k, s) for d, k, s in zip(J.day, J.k, J.stat)]
J = J[J.final.notna() & J.under.notna() & J.under_tip.notna()].copy()
J["move"] = J.line_tip - J.line
J["bucket"] = np.select([J.move >= 1, J.move <= -1], ["rose 1+", "fell 1+"], "flat (<1)")


def nv_under(o, u):
    a, b = implied_prob(o), implied_prob(u)
    return b / (a + b)


J["p_morning"] = [nv_under(o, u) for o, u in zip(J.over, J.under)]
J["p_tip"] = [nv_under(o, u) for o, u in zip(J.over_tip, J.under_tip)]
J["u_morning"] = np.where(J.final == J.line, np.nan, (J.final < J.line).astype(float))
J["u_tip"] = np.where(J.final == J.line_tip, np.nan, (J.final < J.line_tip).astype(float))


def prof(price, won):
    return np.nan if won != won else (-1.0 if not won else (price / 100 if price > 0 else 100 / -price))


J["pr_morning"] = [prof(p, w) for p, w in zip(J.under, J.u_morning)]
J["pr_tip"] = [prof(p, w) for p, w in zip(J.under_tip, J.u_tip)]
J[J.bucket != "flat (<1)"].to_csv(f"{A}/line_moves.csv", index=False)     # moved props only


def agg(x):
    return pd.Series({"props": len(x), "morning_under_won": round(x.u_morning.mean(), 3),
                      "morning_said": round(x.p_morning.mean(), 3), "morning_roi": round(x.pr_morning.mean(), 3),
                      "new_line_under_won": round(x.u_tip.mean(), 3), "new_line_said": round(x.p_tip.mean(), 3),
                      "new_line_roi": round(x.pr_tip.mean(), 3), "slates": x.day.nunique()})


pd.set_option("display.width", 250)
print("slates:", sorted(J.day.unique()))
for lab, x in [("Dec 4-22", J), ("Dec 7-22 (after the study)", J[J.day >= "2026-12-07"]), ("Dec 7-21", J[(J.day >= "2026-12-07") & (J.day <= "2026-12-21")]),
               ("Dec 22", J[J.day == "2026-12-22"])]:
    print(f"\n== {lab}")
    print(x.groupby("bucket").apply(agg, include_groups=False).to_string())
x = J[J.day >= "2026-12-07"]
r = x[x.bucket == "rose 1+"]
n, h = len(r), r.u_morning.mean()
print(f"\nout of sample rose 1+: morning under {h:.3f} on {n}, 95% {h - 1.96 * np.sqrt(h * (1 - h) / n):.3f}-"
      f"{h + 1.96 * np.sqrt(h * (1 - h) / n):.3f}; priced {r.p_morning.mean():.3f}")
f_ = x[x.bucket == "fell 1+"]
n, h = len(f_), f_.u_tip.mean()
print(f"out of sample fell 1+: new-line under {h:.3f} on {n}, 95% {h - 1.96 * np.sqrt(h * (1 - h) / n):.3f}-"
      f"{h + 1.96 * np.sqrt(h * (1 - h) / n):.3f}; priced {f_.p_tip.mean():.3f}")
for st, y in x[x.bucket != "flat (<1)"].groupby(["bucket", "stat"]):
    print(st, agg(y)[["props", "morning_under_won", "morning_said", "new_line_under_won", "new_line_said"]].to_dict())

# the overs mirror (Dec 19 review proposal 4): a held over whose line FELL 1+; the morning over = 1 - morning under
for lab, x in [("Dec 7-21", J[(J.day >= "2026-12-07") & (J.day <= "2026-12-21")]), ("Dec 7-22", J[J.day >= "2026-12-07"]),
               ("Dec 22", J[J.day == "2026-12-22"])]:
    f_ = x[(x.bucket == "fell 1+") & x.u_morning.notna()]
    r_ = x[(x.bucket == "rose 1+") & x.u_morning.notna()]
    for nm, y, won, said in [("unders after a 1+ rise", r_, r_.u_morning, r_.p_morning),
                             ("overs after a 1+ fall", f_, 1 - f_.u_morning, 1 - f_.p_morning)]:
        n, h = len(y), won.mean()
        se = np.sqrt(h * (1 - h) / n) if n else np.nan
        print(f"{lab}: morning {nm}: {h:.3f} vs {said.mean():.3f} priced, n {n} (95% {h - 1.96 * se:.3f}-{h + 1.96 * se:.3f})")
