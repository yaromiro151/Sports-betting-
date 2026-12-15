"""Spurs @ Cavs, Dec 15: correlated player-level Monte Carlo. Run from repo root."""
import sys, numpy as np, pandas as pd
from sportsedge import props as P, usage as U
from sportsedge.pricing import implied_prob
rng=np.random.default_rng(1215); N=20000
box=P.load_boxscores(2027); box=box[box.game_date<"2026-12-15"]
inj=P.load_injuries(); uf=U.league_factors(box,inj,["SA","CLE"],U.NBA_TEAM_NAMES)
for (n,st),v in list(uf.items()):           # Dec 14 rule: no injury boost on a player already running hot
    g=box[box.player.map(P._norm)==n].sort_values("game_date")
    if v>=P.BOOST_HOT_MIN and len(g) and g[st].tail(5).mean()>=P.BOOST_HOT_RATIO*g[st].mean(): uf[(n,st)]=1.0
print("boosts", {k:v for k,v in uf.items() if v>1 and k[0] in ("victor wembanyama","stephon castle","devin vassell","dylan harper","julian champagnie")})
b=box[box["min"]>=8]
def rates(p):
    g=b[b.player==p].sort_values("game_date")
    if g.empty: return None
    tot=g[["min","pts","reb","ast","3pm","tpa","ftm","fgm"]]
    s=tot.sum(); l5=tot.tail(5).sum()
    r={k:0.6*s[k]/s["min"]+0.4*l5[k]/l5["min"] for k in ["pts","reb","ast","3pm","tpa"]}
    r["pct"]=(s["3pm"]+0.36*40)/(s["tpa"]+40)
    r["other"]=r["pts"]-3*r["3pm"]
    return r
# position factors (from the matchup study), shrunk halfway to 1
POS={"CLE":{"big":dict(pts=1.074,reb=0.939,ast=1.052,tpa=1.052,pct=1.3),"guard":dict(pts=0.986,reb=0.982,ast=1.02,tpa=1.077,pct=0.95),"wing":dict(pts=1.016,reb=1.014,ast=1.062,tpa=1.039,pct=0.99)},
     "SA":{"big":dict(pts=1.067,reb=0.904,ast=1.237,tpa=0.949,pct=1.28),"guard":dict(pts=0.978,reb=1.145,ast=0.813,tpa=0.975,pct=0.885),"wing":dict(pts=0.92,reb=1.021,ast=0.994,tpa=0.97,pct=0.955)}}
CLS={"Victor Wembanyama":"big","Jarrett Allen":"big","Evan Mobley":"big","Norchad Omier":"big","Stephon Castle":"guard","Dylan Harper":"guard",
     "Donovan Mitchell":"guard","James Harden":"guard","Ja'Kobi Gillespie":"guard","Jordan McLaughlin":"guard","Tyrese Proctor":"guard"}
def fac(defense,p,k):
    f=POS[defense][CLS.get(p,"wing")]
    if k=="pct": return 1+0.5*(f["pct"]-1)*0.36/0.36*0.25   # 3P% effect is mostly noise: keep a quarter of it, halved
    return 1+0.5*(f[k]-1)
SA_IN={"Victor Wembanyama":34,"Stephon Castle":34,"Devin Vassell":32,"Dylan Harper":30,"Julian Champagnie":28,"Carter Bryant":18,"Harrison Barnes":14,"Tobias Harris":14,"Ja'Kobi Gillespie":12,"Jordan McLaughlin":6}
SA_OUT={"Victor Wembanyama":35,"Stephon Castle":37,"Devin Vassell":35,"Julian Champagnie":31,"Carter Bryant":24,"Ja'Kobi Gillespie":22,"Harrison Barnes":20,"Tobias Harris":18,"Jordan McLaughlin":10,"Bismack Biyombo":8}
CLE_M={"Donovan Mitchell":35,"James Harden":34,"Evan Mobley":33,"Jarrett Allen":29,"Peyton Watson":26,"Meleek Thomas":22,"Sam Merrill":22,"Tyrese Proctor":15,"Norchad Omier":12,"Mario Hezonja":12}
STARTERS={"SA":{"Victor Wembanyama","Stephon Castle","Devin Vassell","Dylan Harper","Julian Champagnie"},"CLE":{"Donovan Mitchell","James Harden","Evan Mobley","Jarrett Allen","Meleek Thomas"}}
def run(sa_m, sa_target, cle_target):
    teams={"SA":(sa_m,"CLE",sa_target),"CLE":(CLE_M,"SA",cle_target)}
    pace=rng.normal(1,0.03,N); eff={t:rng.normal(1,0.065,N) for t in teams}; tsh={t:rng.normal(0,0.035,N) for t in teams}
    out={}; team_pts={}; team_3={}; prep={}
    for t,(mins,dfn,target) in teams.items():
        R={p:rates(p) for p in mins}; R={p:r for p,r in R.items() if r}
        E3={}; Eo={}; m3s={}; ms={}
        for p,m0 in mins.items():
            if p not in R: continue
            r=R[p]; u=lambda k,p=p: uf.get((P._norm(p),k),1.0)
            m=np.clip(rng.normal(m0,3.0,N),0,44); ms[p]=m
            tpa=rng.poisson(np.maximum(r["tpa"]*fac(dfn,p,"tpa")*u("3pm")*m*pace,0.01))
            pct=np.clip(min(r["pct"]*fac(dfn,p,"pct"),.5)+tsh[t],0.05,0.75); m3s[p]=rng.binomial(tpa,pct)
            E3[p]=r["tpa"]*fac(dfn,p,"tpa")*u("3pm")*m0*min(r["pct"]*fac(dfn,p,"pct"),.5)
            Eo[p]=max(r["other"],0.05)*fac(dfn,p,"pts")*u("pts")*m0
        t3=sum(m3s.values()); e3=sum(E3.values())
        # threes partly replace twos: a hot shooting night adds about 55% of its threes to the team score
        team_pts[t]=target*eff[t]*pace+0.55*3*(t3-e3); team_3[t]=t3
        other_total=np.maximum(team_pts[t]-3*t3,20)
        prep[t]=(R,Eo,m3s,ms,other_total,dfn,mins)
    margin=team_pts["SA"]-team_pts["CLE"]
    for t,(R,Eo,m3s,ms,other_total,dfn,mins) in prep.items():
        names=list(Eo); lead=margin if t=="SA" else -margin
        w=np.array([Eo[p]*ms[p]/mins[p] for p in names])                   # minutes noise moves shares
        blow=(np.abs(margin)>=18)
        for i,p in enumerate(names):
            w[i]=np.where(blow, w[i]*(0.86 if p in STARTERS[t] else 1.2), w[i])
        sh=w/w.sum(axis=0)
        sh=np.array([rng.gamma(np.maximum(sh[i]*55,1e-3)) for i in range(len(names))]); sh=sh/sh.sum(axis=0)
        for i,p in enumerate(names):
            r=R[p]; u=lambda k,p=p: uf.get((P._norm(p),k),1.0)
            m=ms[p]*np.where(blow,0.86 if p in STARTERS[t] else 1.2,1.0)
            def nb(mu,k):
                mu=np.maximum(mu,1e-3); return rng.negative_binomial(k,k/(k+mu))
            pts=np.round(other_total*sh[i])+3*m3s[p]
            reb=nb(r["reb"]*fac(dfn,p,"reb")*u("reb")*m*pace,15); ast=nb(r["ast"]*fac(dfn,p,"ast")*u("ast")*m*pace*np.sqrt(eff[t]),10)
            out[p]=dict(pts=pts,reb=reb,ast=ast,**{"3pm":m3s[p]},team=t)
    return out,team_pts,team_3,margin
board=pd.read_csv("data/priced_2026-12-15.csv"); board=board[board.matchup=="SA @ CLE"]
def report(tag,sa_m,sa_t,cle_t):
    out,tp,t3,em=run(sa_m,sa_t,cle_t)
    mg=tp["SA"]-tp["CLE"]; tot=tp["SA"]+tp["CLE"]
    print("margin sd", round(mg.std(),1), "team sd", round(tp["SA"].std(),1)); print(f"\n=== {tag}: SA {tp['SA'].mean():.1f} - CLE {tp['CLE'].mean():.1f} | SA win {np.mean(mg>0):.0%} | SA -4.5 covers {np.mean(mg>4.5):.0%} | "
          f"margin p10/50/p90 {np.percentile(mg,10):.0f}/{np.median(mg):.0f}/{np.percentile(mg,90):.0f} | total o224.5 {np.mean(tot>224.5):.0%} | "
          f"SA 3PM {t3['SA'].mean():.1f}, CLE 3PM {t3['CLE'].mean():.1f} | SA by 15+ {np.mean(mg>=15):.0%}, CLE win by 10+ {np.mean(mg<=-10):.0%}")
    rows=[]
    for r in board.itertuples():
        if r.player not in out or r.player=="Tobias Harris": continue
        x=out[r.player][r.stat]; nv=implied_prob(r.over)/(implied_prob(r.over)+implied_prob(r.under))
        rows.append(dict(player=r.player,stat=r.stat,line=r.line,over=int(r.over),under=int(r.under),sim_mean=round(x.mean(),1),p10=int(np.percentile(x,10)),p90=int(np.percentile(x,90)),
                         sim_over=round(np.mean(x>r.line),3),dk_over=round(nv,3),gap=round(np.mean(x>r.line)-nv,3)))
    d=pd.DataFrame(rows); print(d.sort_values(["player","stat"]).to_string(index=False))
    # Wemby close vs blowout
    w=out["Victor Wembanyama"]["pts"]; close=np.abs(mg)<=8
    print("Wemby pts: close game", round(w[close].mean(),1), "| SA by 15+", round(w[mg>=15].mean(),1), "| SA loses", round(w[mg<0].mean(),1))
    return d
pd.set_option("display.width",250)
dA=report("Harper plays", SA_IN, 115.5, 109.5)
dB=report("Harper out",  SA_OUT,114.5, 110.0)
dA.assign(scenario="harper_in").to_csv(sys.argv[1] if len(sys.argv)>1 else "/dev/null",index=False)
