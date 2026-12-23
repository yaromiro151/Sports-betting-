"""Dec 18 review: halftime overs on teams playing the 2nd night of a back-to-back, pooled over every saved NBA live
snapshot (data/nba_live_*.csv). One snapshot per game: the latest at Halftime or in the last 3:30 of the 2nd (from the
game label). Lines with a 10%+ live edge on the over (not stale), graded against the final box; b2b = the player's team
also played the previous day. Reproduces the Dec 17 review's watch item (11-16 on 27) with a script.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-18/b2b_halftime.py"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props

A = "history/analysis/review-2026-12-18"
key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["k"] = box.player.map(key)
played = set(zip(box.game_date, box.team))
fin = box.drop_duplicates(["game_date", "k"]).set_index(["game_date", "k"])


def state(label):
    """(rank, ok): Halftime = 0 seconds left in the 2nd; '2:44 - 2nd' = 164; ok only for late Q2 / halftime."""
    m = re.search(r"\((Halftime|End of 2nd|([\d:.]+) - 2nd)", label)
    if not m:
        return None
    if m.group(2) is None:
        return 0.0
    c = m.group(2)
    secs = int(c.split(":")[0]) * 60 + float(c.split(":")[1]) if ":" in c else float(c)
    return secs if secs <= 210 else None


rows = []
for f in sorted(Path("data").glob("nba_live_2026-*.csv")):
    d = pd.read_csv(f)
    if not {"edge_over", "over", "line", "stat", "team"} <= set(d.columns):
        continue
    d["fdate"] = re.search(r"(\d{4}-\d{2}-\d{2})", f.name).group(1)
    d["file"] = f.name
    d["gname"] = d.game.str.split(" \\(").str[0]
    d["left"] = d.game.map(state)
    rows.append(d[d.left.notna()])
S = pd.concat(rows, ignore_index=True)
if "stale" in S:
    S = S[~S.stale.fillna(False).astype(bool)]


def gdate(r):
    for dd in (r.fdate, (pd.Timestamp(r.fdate) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")):
        if (dd, r.team) in played:
            return dd
    return None


S["gdate"] = S.apply(gdate, axis=1)
S = S[S.gdate.notna()]
best = S.groupby(["gdate", "gname"]).left.transform("min")
S = S[S.left == best]
S = S.sort_values("file").drop_duplicates(["gdate", "gname", "player", "stat", "line"], keep="last")
S["k"] = S.player.map(key)


def final(r):
    if (r.gdate, r.k) not in fin.index:
        return np.nan
    x = fin.loc[(r.gdate, r.k)]
    return float(sum(float(x[s]) for s in r.stat.split("+")))


S["final"] = S.apply(final, axis=1)
S = S[S.final.notna()].copy()
S["won"] = S.final > S.line
S["profit"] = np.where(S.won, np.where(S.over > 0, S.over / 100, 100 / -S.over), -1.0)
S["b2b"] = [(((pd.Timestamp(d) - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), t) in played) for d, t in zip(S.gdate, S.team)]
E = S[S.edge_over >= 0.10]
E.to_csv(f"{A}/b2b_halftime_lines.csv", index=False)


def agg(x):
    return pd.Series({"n": len(x), "W": int(x.won.sum()), "L": int((~x.won).sum()), "hit": round(x.won.mean(), 3),
                      "units": round(x.profit.sum(), 2), "roi": round(x.profit.mean(), 3), "games": x.gname.nunique()})


print("games:", S.groupby(["gdate", "gname"]).ngroups, "lines (10%+ over):", len(E), "dates", E.gdate.min(), "-", E.gdate.max())
print(E.groupby("b2b").apply(agg, include_groups=False).to_string())
print("\nDec 17:"); print(E[E.gdate == "2026-12-17"][["gname", "player", "team", "stat", "line", "over", "final", "won", "b2b"]].to_string(index=False))
print("\nb2b by stat:"); print(E[E.b2b].groupby("stat").apply(agg, include_groups=False).to_string())
print("\nb2b from Dec 10 (period column era):"); print(E[E.gdate >= "2026-12-10"].groupby("b2b").apply(agg, include_groups=False).to_string())

# inside the coded halftime playbook (snapshots with the columns it needs; Dec 10 on)
from sportsedge import live
X = S[S.gdate >= "2026-12-10"].copy()
try:
    pb = live.halftime_playbook(X)
    ok = pb[pb.ht_ok]
    print("\nplaybook (coded) by b2b, Dec 10 on:"); print(ok.groupby("b2b").apply(agg, include_groups=False).to_string())
    print(ok[ok.b2b][["gdate", "gname", "player", "team", "stat", "line", "over", "final", "won"]].to_string(index=False))
except Exception as e:      # older snapshots lack a column the playbook reads
    print("playbook split failed:", e)
try:
    pa = live.props_anyway(X)
    print("\nprops anyway (coded) by b2b, Dec 10 on:"); print(pa.groupby("b2b").apply(agg, include_groups=False).to_string())
except Exception as e:
    print("props-anyway split failed:", e)
