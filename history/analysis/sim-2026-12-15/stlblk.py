import requests, pandas as pd, concurrent.futures as cf
from sportsedge import props as P
box=P.load_boxscores(2027); box=box[box.game_date<"2026-12-15"]
gids=sorted(set(box[box.team.isin(["SA","CLE","DEN","POR"])].game_id.astype(str)))
def get(g):
    try:
        j=requests.get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary",params={"event":g},timeout=30).json()
    except Exception as e:
        return []
    rows=[]
    for tb in j.get("boxscore",{}).get("players",[]):
        ab=tb["team"]["abbreviation"]
        for st in tb.get("statistics",[]):
            keys=st.get("keys") or st.get("labels")
            for a in st.get("athletes",[]):
                vals=a.get("stats") or []
                if not vals: continue
                d=dict(zip(keys,vals)); 
                rows.append(dict(game_id=g,team=ab,player=a["athlete"]["displayName"],
                    min=d.get("minutes"),stl=d.get("steals"),blk=d.get("blocks"),tov=d.get("turnovers"),pf=d.get("fouls")))
    return rows
out=[]
with cf.ThreadPoolExecutor(12) as ex:
    for r in ex.map(get,gids): out+=r
d=pd.DataFrame(out); print(len(gids),"games",d.shape); print(d.head(3).to_string())
d.to_csv("/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/stlblk.csv",index=False)
