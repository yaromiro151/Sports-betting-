import requests, pyarrow.parquet as pq, pandas as pd, os, sys, time
D="/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/pbpdl"
cols=["game_id","season","week","season_type","home_team","away_team","weather","roof","wind","temp","total_line","spread_line","total","result",
      "posteam","pass_attempt","complete_pass","passing_yards","rush_attempt","qb_dropback","yards_gained","play_type"]
out=[]
for yr in range(2012,2026):
    p=f"{D}/pbp_{yr}.parquet"; t=time.time()
    r=requests.get(f"https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{yr}.parquet",timeout=120,stream=True)
    if r.status_code!=200: print(yr,"status",r.status_code); continue
    with open(p,"wb") as f:
        for ch in r.iter_content(2**20): f.write(ch)
    have=pq.ParquetFile(p).schema.names
    df=pq.read_table(p,columns=[c for c in cols if c in have]).to_pandas(); os.remove(p)
    g=df.groupby("game_id").agg(season=("season","first"),week=("week","first"),stype=("season_type","first"),home=("home_team","first"),away=("away_team","first"),
        weather=("weather","first"),roof=("roof","first"),wind=("wind","first"),temp=("temp","first"),total_line=("total_line","first"),
        spread_line=("spread_line","first"),total=("total","first"),result=("result","first"),
        att=("pass_attempt","sum"),cmp=("complete_pass","sum"),pyds=("passing_yards","sum"),rush=("rush_attempt","sum")).reset_index()
    out.append(g); print(yr,len(g),round(time.time()-t,1),"s",flush=True)
pd.concat(out).to_csv(f"{D}/../nfl_games_weather_2012_2025.csv",index=False)
