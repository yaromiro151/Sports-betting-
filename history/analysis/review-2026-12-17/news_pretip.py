"""Dec 17 review: grade the news shadow at the last snapshot BEFORE each game's tip (newsfeed.grade uses the day's last
snapshot, which on Dec 16 was 01:40Z: after the tip of 12 of 13 games). Who played by status (official vs ESPN), the
disagreements and who was right, and Rotowire projected minutes vs the last-10 average (and a 50/50 blend).
Tip times from the ESPN scoreboard. Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-17/news_pretip.py"""
import numpy as np
import pandas as pd
import requests
from sportsedge import props
from sportsedge.newsfeed import name_key

OUT = "history/analysis/review-2026-12-17"
log = pd.read_csv("history/shadow_news.csv")
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["key"] = box.player.map(name_key)
rows = []
for day in ["2026-12-15", "2026-12-16"]:
    sb = requests.get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates="
                      + day.replace("-", ""), timeout=20).json()
    tip = {}
    for e in sb["events"]:
        t = pd.Timestamp(e["date"])
        for c in e["competitions"][0]["competitors"]:
            tip[c["team"]["abbreviation"]] = t
    today = box[box.game_date == day]
    mins = today.set_index("key")["min"]
    sta = today.set_index("key")["starter"]
    hist = box[box.game_date < day].sort_values("game_date")
    l10 = hist.groupby("key")["min"].apply(lambda m: m.tail(10).mean())
    L = log[(log.day == day) & log.team.isin(set(today.team))].copy()
    L["ts"] = pd.to_datetime(L.ts_utc.str.replace("Z", "+00:00"))
    L["tip"] = L.team.map(tip)
    pre = L[L.ts < L.tip]
    last = pre.sort_values("ts").groupby(["source", "key"]).tail(1).copy()
    last["mins_before_tip"] = ((last.tip - last.ts).dt.total_seconds() / 60).round()
    last["played"] = last.key.map(lambda k: bool(mins.get(k, 0) and mins.get(k, 0) > 0))
    last["actual_min"] = last.key.map(lambda k: float(mins.get(k, 0) or 0))
    last["actual_starter"] = last.key.map(lambda k: bool(sta.get(k, 0)))
    last["l10_min"] = last.key.map(l10)
    rows.append(last)
g = pd.concat(rows, ignore_index=True)
g.to_csv(f"{OUT}/news_pretip_graded.csv", index=False)
print("snapshot lead time before tip (min), by day:", g.groupby("day").mins_before_tip.median().to_dict())
for src in ("official", "espn", "lineups"):
    s = g[g.source == src]
    print(f"\n{src}: played by status at the last pre-tip snapshot")
    print(s.groupby(["status"], dropna=False).played.agg(["sum", "size"]).to_string())
o = g[g.source == "official"].set_index(["day", "key"])
e = g[g.source == "espn"].set_index(["day", "key"])
both = o.join(e[["status"]], rsuffix="_espn", how="outer")
both["status"] = both.status.fillna("(not listed)"); both["status_espn"] = both.status_espn.fillna("(not listed)")
d = both[both.status != both.status_espn].copy()
d["player"] = d.player.fillna(e.player.reindex(d.index))
d["played"] = d.played.fillna(e.played.reindex(d.index))
print("\nofficial vs ESPN disagreements at the last pre-tip snapshot:")
print(d[["player", "status", "status_espn", "played"]].to_string())


def right(row, which):
    st = row[which]
    out_like = st in ("Out", "Doubtful", "OFS")
    play_like = st in ("Available", "Probable", "(not listed)")
    return (out_like and not row.played) or (play_like and row.played) or None


d["official_right"] = [right(r, "status") for _, r in d.iterrows()]
d["espn_right"] = [right(r, "status_espn") for _, r in d.iterrows()]
print("official right:", int((d.official_right == True).sum()), "ESPN right:", int((d.espn_right == True).sum()),
      "of", len(d), "(questionable / day-to-day counts as neither)")
m = g[(g.source == "minutes") & g.proj_min.notna() & g.played & g.l10_min.notna()].copy()
m["err_rw"] = m.proj_min - m.actual_min
m["err_l10"] = m.l10_min - m.actual_min
m["err_blend"] = (m.proj_min + m.l10_min) / 2 - m.actual_min
print("\nminutes (played, both projections):")
for day, x in m.groupby("day"):
    print(f"  {day}: n {len(x)}  MAE rotowire {x.err_rw.abs().mean():.2f}  last-10 {x.err_l10.abs().mean():.2f}  "
          f"blend {x.err_blend.abs().mean():.2f}  bias rotowire {x.err_rw.mean():+.2f}  last-10 {x.err_l10.mean():+.2f}")
print(f"  all: n {len(m)}  MAE rotowire {m.err_rw.abs().mean():.2f}  last-10 {m.err_l10.abs().mean():.2f}  "
      f"blend {m.err_blend.abs().mean():.2f}")
m["disagree5"] = (m.proj_min - m.l10_min).abs() >= 5
for k, x in m.groupby("disagree5"):
    print(f"  rotowire vs last-10 differ 5+ min = {k}: n {len(x)}  MAE rotowire {x.err_rw.abs().mean():.2f}  "
          f"last-10 {x.err_l10.abs().mean():.2f}  rotowire closer in {(x.err_rw.abs() < x.err_l10.abs()).mean():.0%}")
tm = box[box.game_date == "2026-12-16"].groupby(["team"]).pts.sum()
opp = box[box.game_date == "2026-12-16"].drop_duplicates("team").set_index("team").opp
margin = {t: abs(tm[t] - tm[opp[t]]) for t in tm.index}
m["margin"] = m.team.map(margin)
x = m[m.day == "2026-12-16"]
for lab, y in [("final margin 15+", x[x.margin >= 15]), ("under 15", x[x.margin < 15])]:
    print(f"  Dec 16 {lab}: n {len(y)}  MAE rotowire {y.err_rw.abs().mean():.2f}  last-10 {y.err_l10.abs().mean():.2f}")
lu = g[(g.source == "lineups") & (g.starter == True)]
print(f"\nRotowire starters right (pre-tip): {int(lu.actual_starter.sum())}/{len(lu)}")
print("graded rows, official + minutes (pre-tip):", int((g.source == 'official').sum()), "+", int((g.source == 'minutes').sum()))
