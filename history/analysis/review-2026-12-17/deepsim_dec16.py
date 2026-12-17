# RECORD ONLY (Dec 17 review): a verbatim copy of the scratch game-script sim that priced the Dec 16 MIL @ HOU and
# LAL @ MIN deep-dive picks. Its minutes are biased (MISTAKES #67: a 1.20 bench / 0.86 starter blowout factor on top
# of Rotowire / last-5 minutes; questionable players at full minutes). Do not use it to price picks.
"""Game-script Monte Carlo for one game: minutes x per-minute rates x opponent x usage, margin-driven rest. Usage: deepsim.py HOME AWAY HOME_SPREAD ALLPROPS_CSV OUT_TAG"""
import sys, requests, numpy as np, pandas as pd
from sportsedge import props as P, staking as St
from sportsedge.newsfeed import name_key
from sportsedge.pricing import implied_prob
home, away, hsp, src, tag = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4], sys.argv[5]
S_="/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad"
rng=np.random.default_rng(16); N=20000
box=P.load_boxscores(2027); box=box[box.game_date<"2026-12-16"]
D=P.team_defense(box); lg=D.mean(numeric_only=True)
news=pd.read_csv("history/shadow_news.csv"); news=news[news.day=="2026-12-16"].sort_values("ts_utc").groupby(["source","key"]).tail(1)
outs=set(news[(news.source.isin(["official","lineups"]))&(news.status.isin(["Out","Doubtful"]))&news.team.isin([home,away])].player)
rw=news[news.source=="minutes"].set_index("player").proj_min.to_dict()
starters=set(news[(news.source=="lineups")&(news.starter==True)].player)
pr=pd.read_csv("data/priced_2026-12-16.csv"); usage=pr.groupby(["player","stat"]).usage.first().to_dict()
# live state
sb=requests.get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261216",timeout=20).json()
ev=[e for e in sb["events"] if e["shortName"]==f"{away} @ {home}"][0]; st=ev["status"]
live=st["type"]["state"]=="in"; now={}; f=0.0; cur_margin=0.0
if live:
    per=st["period"]; clk=st.get("clock",0.0) or 0.0
    f=min(((per-1)*12+(12-clk/60))/48,1.0) if per<=4 else 1.0
    sc={c["team"]["abbreviation"]:float(c["score"]) for c in ev["competitions"][0]["competitors"]}; cur_margin=sc[home]-sc[away]
    smm=requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={ev['id']}",timeout=20).json()
    for t in smm["boxscore"]["players"]:
        for s in t["statistics"]:
            for a in s["athletes"]:
                if a.get("stats"):
                    x=dict(zip(s["labels"],a["stats"])); now[a["athlete"]["displayName"]]=dict(min=float(x["MIN"] or 0),pts=float(x["PTS"]),reb=float(x["REB"]),ast=float(x["AST"]),**{"3pm":float(x["3PT"].split("-")[0])},pf=float(x["PF"]))
print(f"{away} @ {home} | {st['type']['shortDetail']} | live={live} f={f:.2f} margin(home)={cur_margin:+.0f} | outs: {sorted(outs)}")
# margin sims
rem=1-f
margin=cur_margin+hsp*rem+rng.normal(0,12.5*np.sqrt(max(rem,1e-6)),N) if live else rng.normal(hsp,12.5,N)
am=np.abs(margin)
print(f"script: P(home by 15+) {np.mean(margin>=15):.2f} | P(away by 15+) {np.mean(margin<=-15):.2f} | P(within 6) {np.mean(am<6):.2f} | P(blowout 15+ either) {np.mean(am>=15):.2f}")
pace=(D.loc[home,"pace"]+D.loc[away,"pace"])/2/lg["pace"]
VR={"pts":2.2,"reb":1.25,"ast":1.25,"3pm":1.1}
def nb(mu,vr):
    mu=np.maximum(mu,1e-6); p=1/vr; n=mu*p/(1-p); return rng.negative_binomial(n,p)
sims={}; prof=[]
for team,opp in [(home,away),(away,home)]:
    h=box[box.team==team]; recent=h[h.game_date>=sorted(h.game_date.unique())[-10]]
    names=set(recent.player)|{p for p in starters if p in set(h.player)}
    for n in names:
        if name_key(n) in {name_key(x) for x in outs}: continue
        hp=box[box.player==n].sort_values("game_date"); hp=hp[hp["min"]>0]
        if len(hp)<3: continue
        l5=hp.tail(5)["min"].mean()
        M=rw.get(n, np.nan)
        if pd.isna(M): M=l5
        if hp.game_date.iloc[-1] < sorted(h.game_date.unique())[-3] and n not in starters and pd.isna(rw.get(n,np.nan)): continue
        if M<6 and n not in now: continue
        isst = n in starters or (hp.tail(5).starter.mean()>0.5 if "starter" in hp else False)
        fac=np.where(am>=15, 0.86 if isst else 1.20, np.where(am>=10, 0.95 if isst else 1.06, np.where(am<6, 1.03 if isst else 0.97, 1.0)))
        mins=np.clip(M*fac*rng.normal(1,0.08,N),0,44)
        if live:
            played=now.get(n,{}).get("min",0.0); remm=np.maximum(0.5*mins*rem+0.5*(mins-played),0)
            if now.get(n,{}).get("pf",0)>=5: remm*=0.6
        else: remm=mins
        out={}
        for s in ["pts","reb","ast","3pm"]:
            rs=hp[s].sum()/hp["min"].sum(); r10=hp.tail(10)[s].sum()/hp.tail(10)["min"].sum(); rate=0.5*rs+0.5*r10
            col={"pts":"pts100","reb":"reb","ast":"ast","3pm":"3pm"}[s]
            of=D.loc[opp,col]/lg[col]; of=1+0.5*(of-1)
            pf_=pace if s!="pts" else pace  # pts100 already per possession; pace scales all
            u=usage.get((n,s),1.0); u=1.0 if pd.isna(u) else u
            mu=rate*remm*of*pf_*u
            out[s]=nb(mu,VR[s])+(now.get(n,{}).get(s,0.0) if live else 0)
        sims[n]=out
        prof.append(dict(team=team,player=n,starter=isst,proj_min=round(float(np.mean(mins)),1),pts=round(out["pts"].mean(),1),reb=round(out["reb"].mean(),1),ast=round(out["ast"].mean(),1),tpm=round(out["3pm"].mean(),1),
            pts_p10=int(np.percentile(out["pts"],10)),pts_p90=int(np.percentile(out["pts"],90)),now_pts=now.get(n,{}).get("pts",None)))
prof=pd.DataFrame(prof).sort_values(["team","proj_min"],ascending=[True,False])
pd.set_option("display.width",300); pd.set_option("display.max_rows",500)
print(prof.to_string(index=False))
MK={"player_points":["pts"],"player_rebounds":["reb"],"player_assists":["ast"],"player_threes":["3pm"],"player_points_rebounds_assists":["pts","reb","ast"],"player_points_rebounds":["pts","reb"],"player_points_assists":["pts","ast"],"player_rebounds_assists":["reb","ast"]}
a=pd.read_csv(src); a=a[a.book=="draftkings"]
rows=[]
for mkey,g in a.groupby("market"):
    base=mkey.replace("_alternate",""); stats=MK.get(base)
    if not stats: continue
    for (pl,line),gg in g.groupby(["player","line"]):
        if pl not in sims: continue
        tot=sum(sims[pl][s] for s in stats); po=float(np.mean(tot>line))
        ov=gg[gg.side=="Over"].price; un=gg[gg.side=="Under"].price
        o=float(ov.iloc[0]) if len(ov) else None; u=float(un.iloc[0]) if len(un) else None
        for side,prc,oth,p in [("over",o,u,po),("under",u,o,1-po)]:
            if prc is None: continue
            s_=St.single(p,prc,other=oth,side=side,live=live)
            nv=implied_prob(prc)/(implied_prob(prc)+implied_prob(oth)) if oth is not None else implied_prob(prc)
            rows.append(dict(player=pl,stat="+".join(stats),alt="alt" in mkey,side=side,line=line,price=int(prc),sim=round(p,3),mkt=round(nv,3),raw=round(p-nv,3),edge=s_["edge"],stake=s_["stake"],mean=round(float(tot.mean()),1)))
o=pd.DataFrame(rows); o.to_csv(f"{S_}/deepsim_{tag}.csv",index=False); prof.to_csv(f"{S_}/deepsim_{tag}_players.csv",index=False)
print(len(o),"DK lines priced;", (o.stake>0).sum(),"with a coded stake")
