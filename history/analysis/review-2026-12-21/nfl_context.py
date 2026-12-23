"""Dec 21 review: context for the Dec 20 NFL reads. Fetches (no API key):
- NWS observations at Green Bay airport (KGRB), 16:00-22:30Z Dec 20 (MIA @ GB kicked off 18:00Z; --wx flagged GB):
  saved to kgrb_obs_2026-12-20.csv
- ESPN summaries for CLE @ NYG (401873130, Sanders U32.5 att), MIA @ GB (401873133) and BAL @ PIT (401873128):
  quarter scores, DK spread/total, and pass attempts / runs by quarter from the drive charts.
NWS keeps about a week of observations, so re-running after ~Dec 27 returns nothing for the weather part.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-21/nfl_context.py"""
import collections
import re
import pandas as pd
import requests
from sportsedge.sources import espn

A = "history/analysis/review-2026-12-21"
r = requests.get("https://api.weather.gov/stations/KGRB/observations",
                 params={"start": "2026-12-20T16:00:00Z", "end": "2026-12-20T22:30:00Z"},
                 headers={"User-Agent": "sportsedge-research (generic client)", "Accept": "application/geo+json"},
                 timeout=60)
rows = []
for f in r.json().get("features", []):
    p = f["properties"]
    rows.append(dict(ts=p["timestamp"][:16], text=p.get("textDescription"), temp_c=(p.get("temperature") or {}).get("value"),
                     wind_kmh=(p.get("windSpeed") or {}).get("value"),
                     precip_1h_mm=(p.get("precipitationLastHour") or {}).get("value"),
                     weather=",".join(str(w.get("weather")) for w in (p.get("presentWeather") or []))))
if rows:
    obs = pd.DataFrame(rows).sort_values("ts")
    obs.to_csv(f"{A}/kgrb_obs_2026-12-20.csv", index=False)
    print(obs.to_string(index=False))
for gid in ["401873130", "401873133", "401873128"]:
    d = espn.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary", params={"event": gid})
    comp = d["header"]["competitions"][0]
    print("\n", gid, [(c["team"]["abbreviation"], [x.get("displayValue") for x in c.get("linescores", [])], c.get("score"))
                      for c in comp["competitors"]])
    for p in d.get("pickcenter", [])[:1]:
        print("  DK:", p.get("details"), "total", p.get("overUnder"))
    for t in d["boxscore"]["teams"]:
        st = {s["name"]: s.get("displayValue") for s in t.get("statistics", [])}
        cnt = collections.Counter()
        for dr in d.get("drives", {}).get("previous", []):
            if dr.get("team", {}).get("abbreviation") != t["team"]["abbreviation"]:
                continue
            for pl in dr.get("plays", []):
                q, txt, typ = pl.get("period", {}).get("number"), pl.get("text", ""), pl.get("type", {}).get("text", "")
                if "sacked" in txt:
                    cnt[(q, "sack")] += 1
                elif re.search(r"pass (incomplete|short|deep)|INTERCEPTED|pass to", txt):
                    cnt[(q, "att")] += 1
                elif "Rush" in typ:
                    cnt[(q, "rush")] += 1
        print("  ", t["team"]["abbreviation"], st.get("completionAttempts"), "rush att", st.get("rushingAttempts"),
              "by quarter:", sorted(cnt.items()))
