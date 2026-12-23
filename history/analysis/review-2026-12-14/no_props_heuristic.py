"""MISTAKES #12 / #43 heuristic: "a regular with no DK props who isn't listed Out is likely out". Every such WARN in
the pre-game records (history/preflight/<date>.csv and -extra- files, NBA): did the named teammate play that night?
Run from the repo root: python history/analysis/review-2026-12-14/no_props_heuristic.py"""
import re, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, ".")
from sportsedge.props import load_boxscores, _norm

box = load_boxscores(2027)
played = {(d, _norm(p)) for d, p, m in zip(box.game_date, box.player, box["min"]) if m and m > 0}
seen = {}
for f in sorted(Path("history/preflight").glob("2026-12-*.csv")):
    if "-live-" in f.name or "-rerun" in f.name:
        continue
    d = f.name[:10]
    r = pd.read_csv(f)
    if "reasons" not in r.columns or "sport" not in r.columns:
        continue
    r = r[r.sport == "nba"]
    for txt in r.reasons.dropna():
        for name, mins in re.findall(r"teammate ([^|]+?) \((\d+) min\) has no DK props today", txt):
            seen[(d, name.strip())] = int(mins)
rows = [dict(date=d, player=p, mins=m, played=(d, _norm(p)) in played) for (d, p), m in sorted(seen.items())
        if d <= box.game_date.max()]
t = pd.DataFrame(rows)
print(t.to_string(index=False))
print(f"\n{len(t)} WARNs; the teammate played {int(t.played.sum())} times ({t.played.mean():.0%})")
