"""Dec 16 review: halftime minutes-left error in the HT-blend era (Dec 11 on), by starter and halftime lead.
On Dec 15, starters played about 3 minutes more after the snapshot than projected, and the bench about 3 fewer,
in two games within 5 and 8 at the half. Is that general for close games?
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-16/minutes_left_by_lead.py"""
import glob
import re
from datetime import date, timedelta
import pandas as pd
from sportsedge import props

box = props.load_boxscores(2027)
box["d"] = box.game_date.astype(str)
rows = []
for f in sorted(glob.glob("data/nba_live_2026-12-1[1-9]_*.csv")):
    if "allprops" in f:
        continue
    fd = re.search(r"(\d{4}-\d{2}-\d{2})", f).group(1)
    s = pd.read_csv(f)
    if "mins_left" not in s.columns or "period" not in s.columns:
        continue
    s = s[s.period == 2].drop_duplicates("player")
    days = {fd, str(date.fromisoformat(fd) - timedelta(days=1))}
    for r in s.itertuples():
        b = box[(box.player == r.player) & (box.team == r.team) & box.d.isin(days)]
        if len(b) != 1:
            continue
        rows.append(dict(file=f.split("/")[-1], player=r.player, starter=int(r.starter), lead=float(r.team_lead),
                         mins=r.mins, mins_left=r.mins_left, act_left=float(b["min"].iloc[0]) - r.mins,
                         final_margin=None))
m = pd.DataFrame(rows).drop_duplicates(["file", "player"])
m["err"] = m.act_left - m.mins_left
m["lead_b"] = pd.cut(m.lead.abs(), [-1, 5, 10, 99], labels=["within 5", "6-10", "11+"])
print(f"{len(m)} player-snapshots from {m.file.nunique()} files (late Q2 / halftime, Dec 11 on)")
print(m.groupby(["starter", "lead_b"], observed=True).err.agg(["count", "mean", lambda x: x.abs().mean()]).round(2))
dec15 = m.file.str.contains("2026-12-15|2026-12-16")
print("\nwithout Dec 15:")
print(m[~dec15].groupby(["starter", "lead_b"], observed=True).err.agg(["count", "mean"]).round(2))
m.to_csv("history/analysis/review-2026-12-16/minutes_left_by_lead.csv", index=False)
