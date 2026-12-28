"""Dec 28 review: who had the Dec 27 injury statuses right, by source and by time.
1. Status -> played, per source: at 11:45 AM ET (the 11:47 run's picture), at our last snapshot (20:07Z), and for the official
   report at each game's own tip (official_reports.csv.gz).
2. A check on newsfeed.grade: it keeps each player's last *listing*, so a player a source dropped from its list later is still
   graded with the old status. How many such rows, by day, and the ESPN "Out" record without them.
3. ESPN "Out" while the official report has him playable, and by ESPN's own note, on the corrected rows.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-28/sources.py"""
import pandas as pd
from sportsedge import newsfeed, props
from sportsedge.newsfeed import name_key

A, D = "history/analysis/review-2026-12-28", "2026-12-27"
pd.set_option("display.width", 230)
pd.set_option("display.max_rows", 200)
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
T = box[(box.game_date == D) & (box["min"] > 0)]
PL = {name_key(p): m for p, m in zip(T.player, T["min"])}
tips = newsfeed.tip_times(D)
log = pd.read_csv("history/shadow_news.csv")
d = log[log.day == D].copy()
d["played"] = d.key.isin(PL)
show = lambda x: {s: f"{int(y.played.sum())}/{len(y)}" for s, y in x.groupby("status")}
print("== 1. status -> played")
for ts in ("2026-12-27T16:48Z", "2026-12-27T20:07Z"):
    for src in ("official", "espn", "lineups"):
        x = d[(d.ts_utc == ts) & (d.source == src) & d.team.isin(tips)]
        x = x[x.status.fillna("") != ""]
        print(ts[11:], src, show(x))
R = pd.read_csv(f"{A}/official_reports.csv.gz")
R = R[R.player.notna()].copy()
R["t"], R["tip"] = pd.to_datetime(R.issue, utc=True), pd.to_datetime(R.team.map(tips), utc=True)
last = R[R.t < R.tip].groupby("team").t.max()
F = R[R.t == R.team.map(last)].copy()                       # the last issue before each team's own tip
F["played"] = F.key.isin(PL)
print("at tip  official", show(F))
print("official Questionable / Doubtful at 11:45 or 3:00 PM ET, and where they ended:")
qd = R[R.status.isin(["Questionable", "Doubtful"])].groupby("key").agg(player=("player", "first"), team=("team", "first"),
                                                                       first=("status", "first"), n=("issue", "size"))
fin = F.set_index("key").status
qd["at_tip"] = [fin.get(k, "off the report") for k in qd.index]
qd["min"] = [PL.get(k, 0) for k in qd.index]
print(qd.to_string())

print("\n== 2. rows graded on a listing the source later dropped")
import io, subprocess   # the file as graded before the MISTAKES #79 fix
g = pd.read_csv(io.StringIO(subprocess.check_output(["git", "show", "1ec77c6:history/shadow_news_graded.csv"], text=True)))
g = g[g.source.isin(["official", "espn"])].copy()
stale = []
for day, x in g.groupby("day"):
    tp = pd.to_datetime(pd.Series(newsfeed.tip_times(day)), utc=True)
    L = log[(log.day == day) & log.source.isin(["official", "espn"])]
    t = L[["ts_utc", "source"]].drop_duplicates().assign(t=lambda z: pd.to_datetime(z.ts_utc, utc=True))
    for r in x.itertuples():
        tip = tp.get(r.team)
        pre = t[(t.source == r.source) & ((t.t < tip) if tip is not None and tip == tip else True)]
        stale.append((r.Index, pre.ts_utc.max() > r.ts_utc))
g["dropped"] = pd.Series(dict(stale))
print(g.groupby(["day", "source"]).dropped.sum().unstack().astype(int).to_string())
print(g[g.dropped].groupby(["source", "status"]).played.agg(["size", "sum"]).to_string())
for lab, x in [("as graded", g), ("without dropped rows", g[~g.dropped])]:
    for src in ("official", "espn"):
        print(f"{lab}, {src}:", show(x[x.source == src]))
print(g[g.dropped & (g.day == D)][["source", "team", "player", "status", "ts_utc", "played", "actual_min"]].to_string(index=False))

print("\n== 3. ESPN Out against the official report (corrected rows)")
k = g[~g.dropped]
o = k[k.source == "official"].drop_duplicates(["day", "key"]).set_index(["day", "key"]).status
e = k[(k.source == "espn") & (k.status == "Out")].copy()
e["official"] = [o.get((a, b), "not listed") for a, b in zip(e.day, e.key)]
e["soft"] = e.reason.fillna("").str.contains("questionable|probable|doubtful", case=False)
print(e.groupby(["soft", "official"]).played.agg(["sum", "size"]).to_string())
pb = e[e.official.isin(["Available", "Probable", "Questionable"])]
print("ESPN Out, official Available / Probable / Questionable: played", int(pb.played.sum()), "of", len(pb),
      "| last night", int(pb[pb.day == D].played.sum()), "of", int((pb.day == D).sum()))
print("ESPN Out who played last night:"); print(e[(e.day == D) & e.played][["player", "team", "official", "reason", "actual_min"]].to_string(index=False))
