"""Dec 29 review: the news-speed test's mechanics on day 2 (Dec 28), against every issue of the official report
(official_reports.py). For each event: did the official report change at that issue, was the player's state just before
as recorded, was the game right and still unplayed, and when were the pulls. Then the news it missed: every 20+ minute
regular whose official class changed (to out or in) during the day. No key, no credits.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-29/newslag_check.py"""
import pandas as pd
from sportsedge import newslag, props
from sportsedge.newsfeed import name_key

A = "history/analysis/review-2026-12-29"
pd.set_option("display.width", 220)
D = pd.read_csv(f"{A}/official_reports.csv.gz")
D["t"] = pd.to_datetime(D.issue, utc=True)
filed = D[D.status == "Not submitted"].groupby("team").t.max()
P = D[D.player.notna()].copy()
P["c"] = P.status.map(newslag.play_class)
ev = pd.read_csv("history/newslag/events.csv")
ev = ev[ev.day == "2026-12-28"]
ev["t"] = pd.to_datetime(ev.ts, utc=True)
ev["key"] = ev.player.map(name_key)
q = pd.read_csv("history/newslag/quotes_2026-12-28.csv.gz")
q["t"] = pd.to_datetime(q.ts, utc=True)
pulls = q.groupby(["event_id", "t", "tag"]).size().reset_index()
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
regs = newslag.regulars(box[box.game_date < "2026-12-28"])
today = box[box.game_date == "2026-12-28"]
tm = {name_key(p): t for p, t in zip(today.player, today.team)}
mins = {name_key(p): m for p, m in zip(today.player, today["min"])}


def track(k):
    x = P[P.key == k].sort_values("t")
    out, last = [], None
    for r in x.itertuples():
        if r.status != last:
            out.append(f"{r.t:%H:%M} {r.status}")
            last = r.status
    return ", ".join(out) or "never listed"


print("last issue with the team still 'not submitted':", {t: f"{v:%H:%M}" for t, v in filed.items()})
for e in ev.itertuples():
    p = pulls[(pulls.event_id == e.event_id) & (pulls.t >= e.t)]
    tags = [f"{r.tag}@{r.t:%H:%M}" for r in p.itertuples()][:4]
    ok = e.team in e.game.split(" @ ")
    print(f"\n{e.t:%H:%M:%S} {e.source:8s} {e.player} ({e.team}) {e.old}->{e.new} | {e.game} tip {e.commence[11:16]} team ok {ok}"
          f" | played {mins.get(e.key, 0):.0f} min\n    official: {track(e.key)}\n    pulls: {tags}")
print("\nregulars whose official class changed or who were first listed Out / Available during the day, with no event:")
for k, g in P[P.key.isin(regs)].groupby("key"):
    if k in set(ev.key):
        continue
    s = g.sort_values("t").drop_duplicates("t").c.tolist()
    first = g.t.min()
    if len(set(s)) > 1 or (s and s[-1] == "out" and first > D.t.min()):
        print("  ", regs[k], track(k), "| played", mins.get(k, 0))
