"""Capture pre-match 1X2 + main total for today's UCL matches (Pinnacle preferred, else book average),
de-vigged, and map each Odds API event to its ESPN event id. Writes research/soccer/pregame_<date>.json."""
import json, os, sys, re, requests, numpy as np
from sportsedge.sources.espn import get_json
K = os.environ["ODDS_API_KEY"]
day = sys.argv[1]                      # e.g. 20261208
kick = sys.argv[2] if len(sys.argv) > 2 else None   # e.g. 2026-12-08T20:00 (only these kickoffs)
imp = lambda a: -a / (-a + 100) if a < 0 else 100 / (a + 100)
tok = lambda s: set(re.sub(r"[^a-z ]", " ", s.lower().replace("fc", "")).split()) - {"fk", "sc", "cf", "ac", "as", "rc", "club", "de"}
r = requests.get("https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/odds",
                 params={"apiKey": K, "regions": "eu,us", "markets": "h2h,totals", "oddsFormat": "american"}, timeout=30)
ev = [e for e in r.json() if (kick is None or e["commence_time"].startswith(kick))]
espn = get_json("https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard", {"dates": day})["events"]
out = {}
for e in ev:
    books = {b["key"]: b for b in e["bookmakers"]}
    order = (["pinnacle"] if "pinnacle" in books else []) + [k for k in books if k != "pinnacle"]
    trio, tot = [], []
    for k in order:
        for m in books[k]["markets"]:
            o = {x["name"]: x for x in m["outcomes"]}
            if m["key"] == "h2h" and {e["home_team"], e["away_team"], "Draw"} <= set(o):
                p = np.array([imp(o[e["home_team"]]["price"]), imp(o["Draw"]["price"]), imp(o[e["away_team"]]["price"])])
                trio.append((k, p / p.sum()))
            if m["key"] == "totals" and {"Over", "Under"} <= set(o):
                po = imp(o["Over"]["price"]); pu = imp(o["Under"]["price"])
                tot.append((k, o["Over"]["point"], po / (po + pu)))
    if not trio or not tot:
        continue
    ph, pd_, pa = (trio[0][1] if trio[0][0] == "pinnacle" else np.mean([t[1] for t in trio], axis=0))
    line, po = (tot[0][1], tot[0][2]) if tot[0][0] == "pinnacle" else (tot[0][1], np.mean([t[2] for t in tot if t[1] == tot[0][1]]))
    best = max(espn, key=lambda x: len(tok(x["competitions"][0]["competitors"][0]["team"]["displayName"] + " " +
                                           x["competitions"][0]["competitors"][1]["team"]["displayName"]) & tok(e["home_team"] + " " + e["away_team"])))
    out[best["id"]] = dict(oid=e["id"], home=e["home_team"], away=e["away_team"], espn=best["shortName"],
                           ph=float(ph), pd=float(pd_), pa=float(pa), line=float(line), po=float(po), src=trio[0][0], kick=e["commence_time"])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"pregame_{day}.json"), "w"), indent=1)
for k, v in out.items():
    print(k, v["espn"], "|", v["home"], "v", v["away"], f"1X2 {v['ph']:.2f}/{v['pd']:.2f}/{v['pa']:.2f}  O{v['line']} {v['po']:.2f}  ({v['src']})")
print("credits", r.headers.get("x-requests-remaining"))
