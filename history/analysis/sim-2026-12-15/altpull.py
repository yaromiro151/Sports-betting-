import requests, pandas as pd
from sportsedge.sources import oddsapi as O
B="https://api.the-odds-api.com/v4/sports/basketball_nba"
ev=[e for e in requests.get(f"{B}/events",params=dict(apiKey=O._key()),timeout=30).json() if "2026-12-15T20"<=e["commence_time"]<="2026-12-16T08"]
mk=["player_threes","player_threes_alternate","player_rebounds_alternate","player_assists_alternate","player_blocks","player_steals","player_turnovers","player_blocks_alternate","player_steals_alternate","player_turnovers_alternate"]
rows=[]
for e in ev:
    for m in mk:
        r=requests.get(f"{B}/events/{e['id']}/odds",params=dict(apiKey=O._key(),regions="us",bookmakers="draftkings",markets=m,oddsFormat="american"),timeout=30)
        if r.status_code!=200: print(m,"status",r.status_code); continue
        for b in r.json().get("bookmakers",[]):
            for mm in b["markets"]:
                for o in mm["outcomes"]:
                    rows.append(dict(game=f'{e["away_team"]} @ {e["home_team"]}',market=mm["key"],player=o.get("description"),side=o["name"],line=o.get("point"),price=o["price"]))
        rem=r.headers.get("x-requests-remaining")
d=pd.DataFrame(rows); d.to_csv("/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/alt1215.csv",index=False)
print(d.groupby(["game","market"]).size().to_string()); print("credits left", rem)
