"""Box scores for the variability study: three seasons from ESPN's free summary page, with steals, blocks, fouls and the
closing spread/total. Written to the scratch folder given on the command line, not to data/ (the live cache keeps its
own columns). Run from the repo root: PYTHONPATH=. python history/analysis/variability-2026-12-30/pull_box.py <out dir>"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from sportsedge import store
from sportsedge.props import SUMMARY, _split
from sportsedge.sources.espn import get_json

out = Path(sys.argv[1])
g = store.load_games("nba")
g = g[(g.status == "final") & (g.season.isin([2025, 2026, 2027]))]


def one(r):
    for _ in range(3):
        try:
            d = get_json(SUMMARY, {"event": r["espn_id"]})
            break
        except Exception:
            d = None
    if not d or "players" not in d.get("boxscore", {}):
        return [], None
    pc = next((x for x in d.get("pickcenter", []) if x.get("spread") is not None), {})
    st = d.get("header", {}).get("season", {}).get("type")
    meta = dict(game_id=r["game_id"], season=r["season"], game_date=r["game_date"], home=r["home"], away=r["away"],
                hs=r["home_score"], as_=r["away_score"], stype=st, spread_home=pc.get("spread"), total=pc.get("overUnder"))
    rows, teams = [], [t["team"]["abbreviation"] for t in d["boxscore"]["players"]]
    for s in d["boxscore"]["players"]:
        tm = s["team"]["abbreviation"]
        opp = next(t for t in teams if t != tm)
        b = s["statistics"][0]
        for a in b["athletes"]:
            if a.get("didNotPlay") or not a.get("stats"):
                continue
            v = dict(zip(b["keys"], a["stats"]))

            def num(k):
                x = str(v.get(k, "0")).lstrip("+")
                return float(x) if x.lstrip("-").isdigit() else 0.0
            fgm, fga = _split(v.get("fieldGoalsMade-fieldGoalsAttempted"))
            tpm, tpa = _split(v.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted"))
            ftm, fta = _split(v.get("freeThrowsMade-freeThrowsAttempted"))
            rows.append(dict(game_id=r["game_id"], season=r["season"], game_date=r["game_date"], team=tm, opp=opp,
                             home=int(tm == r["home"]), player=a["athlete"]["displayName"], pid=str(a["athlete"]["id"]),
                             pos=(a["athlete"].get("position") or {}).get("abbreviation"), starter=int(bool(a.get("starter"))),
                             min=num("minutes"), pts=num("points"), reb=num("rebounds"), ast=num("assists"), tpm=tpm,
                             stl=num("steals"), blk=num("blocks"), tov=num("turnovers"), pf=num("fouls"), tpa=tpa, fgm=fgm,
                             fga=fga, ftm=ftm, fta=fta, oreb=num("offensiveRebounds"), pm=num("plusMinus")))
    return rows, meta


rec = g.to_dict("records")
rows, metas, miss = [], [], 0
with ThreadPoolExecutor(max_workers=8) as ex:
    for i, (r, m) in enumerate(ex.map(one, rec), 1):
        rows += r
        if m:
            metas.append(m)
        else:
            miss += 1
        if i % 500 == 0:
            print(i, "of", len(rec), "missing", miss, flush=True)
pd.DataFrame(rows).to_csv(out / "box3.csv.gz", index=False)
pd.DataFrame(metas).to_csv(out / "games3.csv.gz", index=False)
print("done", len(rec), "games", len(rows), "rows", miss, "missing", flush=True)
