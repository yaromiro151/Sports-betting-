import numpy as np, pandas as pd
from scipy.stats import nbinom, poisson
from sportsedge import props as P, usage as U
from sportsedge.pricing import implied_prob
S="/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad"
box=P.load_boxscores(2027); box=box[box.game_date<"2026-12-15"].copy(); box["game_id"]=box.game_id.astype(str)
sb=pd.read_csv(f"{S}/stlblk.csv"); sb["game_id"]=sb.game_id.astype(str)
for c in ["stl","blk"]: sb[c]=pd.to_numeric(sb[c],errors="coerce")
b=box.merge(sb[["game_id","player","stl","blk"]],on=["game_id","player"],how="left")
inj=P.load_injuries(); uf=U.league_factors(box,inj,["SA","CLE","DEN","POR"],U.NBA_TEAM_NAMES)
for (n,st),v in list(uf.items()):
    g=box[box.player.map(P._norm)==n].sort_values("game_date")
    if v>=P.BOOST_HOT_MIN and len(g) and g[st].tail(5).mean()>=P.BOOST_HOT_RATIO*g[st].mean(): uf[(n,st)]=1.0
# team factors
t=pd.read_csv(f"{S}/teamgames.csv")
lg_tov=100*t.tov.sum()/t.poss.sum()
tov_rate=t.groupby("team").apply(lambda x:100*x.tov.sum()/x.poss.sum(),include_groups=False)          # offense turnovers
forced=t.groupby("team").apply(lambda x:100*x.o_tov.sum()/x.poss.sum(),include_groups=False)          # defense forces
both=sb.merge(sb.groupby(["game_id","team"]).size().rename("n").reset_index(),on=["game_id","team"])
tg=sb.groupby(["game_id","team"])[["blk","stl"]].sum().reset_index()
tg=tg.merge(tg.rename(columns={"team":"opp","blk":"o_blk","stl":"o_stl"}),on="game_id"); tg=tg[tg.team!=tg.opp]
lg_blk=tg.blk.mean()
blocked=tg.groupby("team").o_blk.mean()    # how often this team's shots get blocked
F={}
for tm in ["SA","CLE","DEN","POR"]:
    F[tm]=dict(stl=1+0.5*(tov_rate[tm]/lg_tov-1), blk=1+0.5*(blocked[tm]/lg_blk-1), tov=1+0.5*(forced[tm]/lg_tov-1))
print({k:{s:round(v,3) for s,v in d.items()} for k,d in F.items()}, "lg blk", round(lg_blk,2))
MIN={"SA":{"Victor Wembanyama":32,"Stephon Castle":34,"Devin Vassell":32,"Dylan Harper":30,"Julian Champagnie":28,"Carter Bryant":19,"Harrison Barnes":15,"Tobias Harris":14,"Ja'Kobi Gillespie":12},
     "CLE":{"Donovan Mitchell":35,"James Harden":34,"Evan Mobley":33,"Jarrett Allen":29,"Peyton Watson":26,"Meleek Thomas":22,"Sam Merrill":22,"Tyrese Proctor":15,"Norchad Omier":12},
     "DEN":{"Jamal Murray":35,"Nikola Jokic":34,"Christian Braun":31,"Aaron Gordon":26,"Cameron Johnson":25,"DeMar DeRozan":24,"Julian Strawther":18,"Trevon Brazile":19},
     "POR":{"Deni Avdija":35,"Ja Morant":34,"Toumani Camara":33,"Donovan Clingan":30,"Scoot Henderson":27,"Sidy Cissoko":27,"Jayson Kent":18}}
OPP={"SA":"CLE","CLE":"SA","DEN":"POR","POR":"DEN"}
board=pd.read_csv("data/priced_2026-12-15.csv")
alt=pd.read_csv(f"{S}/alt1215.csv")
MK={"3pm":["player_threes","player_threes_alternate"],"reb":["player_rebounds_alternate"],"ast":["player_assists_alternate"],"stl":["player_steals","player_steals_alternate"],"blk":["player_blocks","player_blocks_alternate"]}
K={"3pm":8,"reb":15,"ast":10,"tov":10,"stl":25,"blk":5}
rows=[]
for tm,mins in MIN.items():
    opp=OPP[tm]
    for p,m in mins.items():
        g=b[(b.player==p)&(b["min"]>=8)].sort_values("game_date")
        if len(g)<3: continue
        for s in ["3pm","reb","ast","tov","stl","blk"]:
            x=g.dropna(subset=[s]) if s in ("stl","blk") else g
            if len(x)<3: continue
            pm=0.6*x[s].sum()/x["min"].sum()+0.4*x[s].tail(5).sum()/x["min"].tail(5).sum()
            br=board[(board.player==p)&(board.stat==s)]
            if len(br):
                mu=float(br.mu.iloc[0])*m/max(x["min"].mean(),1)
            else:
                mu=pm*m*(F[opp][s] if s in ("stl","blk","tov") else 1)*uf.get((P._norm(p),s),1.0)
            k=K[s]; dist=lambda n: 1-nbinom.cdf(n-1,k,k/(k+mu))   # P(X>=n)
            l5=x[s].tail(5).astype(int).tolist()
            # DK rungs
            a=alt[(alt.player==p)&(alt.market.isin(MK.get(s,[])))&(alt.side=="Over")]
            rungs=[]
            for r in a.itertuples():
                n=int(np.floor(r.line))+1; under=alt[(alt.player==p)&(alt.market==r.market)&(alt.side=="Under")&(alt.line==r.line)]
                imp=implied_prob(r.price); nv=imp/(imp+implied_prob(under.price.iloc[0])) if len(under) else imp
                rungs.append((n,int(r.price),round(dist(n),3),round(imp,3),round(nv,3),len(under)>0))
            rungs=sorted(set(rungs))
            floor=max([n for n in range(1,40) if dist(n)>=0.65],default=0)
            rows.append(dict(game=f"{tm} vs {opp}",team=tm,player=p,stat=s,min=m,season=round(x[s].mean(),1),l5=l5,mu=round(mu,2),
                floor65=floor,p_floor=round(dist(floor),3) if floor else None,rungs=rungs))
d=pd.DataFrame(rows); d.to_pickle(f"{S}/statlines.pkl")
pd.set_option("display.width",320); pd.set_option("display.max_colwidth",200)
for s in ["3pm","reb","ast","tov","stl","blk"]:
    x=d[d.stat==s].sort_values("mu",ascending=False)
    print("=====",s); print(x[["team","player","min","season","l5","mu","floor65","p_floor","rungs"]].head(14).to_string(index=False))
