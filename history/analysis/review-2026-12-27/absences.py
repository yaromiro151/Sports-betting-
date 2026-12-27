"""Dec 27 review: Dec 26 NBA absences and exits (regulars averaging 15+ minutes over their last 10 games).
- new absence: played the team's previous game, not this one; what the 16:49Z and 17:31Z news snapshots said about him
- exit: under 65% of his last-10 minutes (review.py's bar)
and the gate sides and halftime candidates on those teams or their opponents.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-27/absences.py"""
import pandas as pd
from sportsedge import props
from sportsedge.newsfeed import name_key

D = "2026-12-26"
b = props.load_boxscores(2027)
b["d"] = b.game_date.astype(str)
b["key"] = b.player.map(name_key)
log = pd.read_csv("history/shadow_news.csv")
log = log[(log.day == D) & log.source.isin(["official", "espn"])]


def said(k):
    x = log[log.key == k].sort_values("ts_utc")
    return "; ".join(f"{r.source} {r.ts_utc[11:16]} {r.status}" for r in x.itertuples()) or "no listing"


t = b[b.d == D]
for g, x in t.groupby("game_id"):
    for tm, y in x.groupby("team"):
        h = b[(b.team == tm) & (b.d < D)]
        last = h.d.max()
        played = set(y[y["min"] > 0].key)
        for r in h[(h.d == last) & (h["min"] > 0)].itertuples():
            m = b[(b.key == r.key) & (b.d < D) & (b["min"] > 0)].sort_values("d")["min"].tail(10).mean()
            if r.key not in played and m >= 15:
                print(f"new absence  {tm}  {r.player} ({m:.0f} min, last played {last}): {said(r.key)}")
        for r in y[y["min"] > 0].itertuples():
            m = b[(b.key == r.key) & (b.d < D) & (b["min"] > 0)].sort_values("d")["min"].tail(10).mean()
            if m >= 15 and r.min < 0.65 * m:
                print(f"exit / short {tm}  {r.player} {r.min:.0f} min (last-10 {m:.0f}), starter {r.starter}: {said(r.key)}")
        prev = h[(h.d == last) & (h["min"] > 0)].key
        for r in y[(y["min"] >= 15)].itertuples():
            if r.key not in set(prev) and len(b[(b.key == r.key) & (b.d < D)]):
                print(f"back / new   {tm}  {r.player} {r.min:.0f} min: {said(r.key)}")
