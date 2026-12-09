"""Anytime goalscorer + assist chances for one day's UCL matches from US books.
Method (Dec 8): per player, median implied probability across books, then ** 1.12 (favourite-longshot
adjustment; a plain hazard normalisation over-stated stars). Team labels come from ESPN team rosters.
Usage: python research/soccer/ucl_scorers.py 20261209 [kick-prefix]  -> research/soccer/scorers_<date>.json"""
import json, os, sys, statistics, unicodedata, requests
from sportsedge.sources.espn import get_json
K = os.environ["ODDS_API_KEY"]
day = sys.argv[1]; kick = sys.argv[2] if len(sys.argv) > 2 else f"{day[:4]}-{day[4:6]}-{day[6:]}"
imp = lambda a: 100 / (a + 100) if a > 0 else -a / (-a + 100)
norm = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(".", "").strip()
POWER = 1.12

def team_of(espn_events):
    m = {}
    for e in espn_events:
        for c in e["competitions"][0]["competitors"]:
            tid, ab = c["team"]["id"], c["team"]["abbreviation"]
            try:
                r = get_json(f"https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/teams/{tid}/roster")
                for a in r.get("athletes", []):
                    m[norm(a.get("displayName", ""))] = ab
                    m[norm(a.get("fullName", a.get("displayName", "")))] = ab
            except Exception:
                pass
    return m

espn = get_json("https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard", {"dates": day})["events"]
teams = team_of(espn)
evs = [e for e in requests.get("https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/events",
                               params={"apiKey": K}, timeout=30).json() if e["commence_time"].startswith(kick)]
out, cred = {}, None
for e in evs:
    r = requests.get(f"https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/events/{e['id']}/odds",
                     params={"apiKey": K, "regions": "us,us2", "markets": "player_goal_scorer_anytime,player_assists",
                             "oddsFormat": "american"}, timeout=30)
    cred = r.headers.get("x-requests-remaining"); d = r.json()
    game = f"{e['home_team']} v {e['away_team']}"; out[game] = {"kick": e["commence_time"]}
    for mk, label in (("player_goal_scorer_anytime", "goal"), ("player_assists", "assist")):
        P = {}
        for b in d.get("bookmakers", []):
            for m in b["markets"]:
                if m["key"] != mk:
                    continue
                for x in m["outcomes"]:
                    if x["name"] == "No":
                        continue
                    P.setdefault(x.get("description") or x["name"], []).append(imp(x["price"]))
        rows = sorted(((round(statistics.median(v) ** POWER, 3), n, len(v)) for n, v in P.items()), reverse=True)
        out[game][label] = [dict(player=n, team=teams.get(norm(n)), p=p, books=k) for p, n, k in rows]
json.dump(out, open(f"{os.path.dirname(os.path.abspath(__file__))}/scorers_{day}.json", "w"), indent=1, ensure_ascii=False)
for g, v in out.items():
    print(f"\n{g}  {v['kick'][11:16]}Z")
    for label in ("goal", "assist"):
        print(f"  {label}: " + "; ".join(f"{r['player']}{' ('+r['team']+')' if r['team'] else ''} {r['p']:.0%}" for r in v.get(label, [])[:6]))
print("credits", cred)
