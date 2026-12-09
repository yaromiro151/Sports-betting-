"""Halftime soccer model: pregame Poisson rates (from 1X2 + total) x 2nd-half share x score state,
blended with first-half shot quality; compared with Pinnacle fair and DraftKings live prices."""
import json, os, sys, numpy as np, requests
from scipy.stats import poisson
from scipy.optimize import minimize
from sportsedge.sources.espn import get_json
S=os.path.dirname(os.path.abspath(__file__))
K=os.environ['ODDS_API_KEY']
def imp(a): return -a/(-a+100) if a<0 else 100/(a+100)
def dec(a): return 1+(a/100 if a>0 else 100/-a)
def fit(ph,pd_,pa,mu):
    def loss(x):
        lh,la=np.exp(x); g=np.arange(12); P=np.outer(poisson.pmf(g,lh),poisson.pmf(g,la))
        return (np.tril(P,-1).sum()-ph)**2+(np.trace(P)-pd_)**2+(np.triu(P,1).sum()-pa)**2+0.02*((lh+la)-mu)**2
    r=minimize(loss,np.log([mu*0.55,mu*0.45]),method='Nelder-Mead'); return np.exp(r.x)
def mu_from_over(line,p_over):
    from scipy.optimize import brentq
    return brentq(lambda m: (1-poisson.cdf(np.floor(line),m))-p_over,0.2,9)
GAMES={'401915290':dict(oid='85c1782488b30523109ebc391efbd6b0',home='Viking FK',away='Feyenoord',pre=dict(h=120,d=285,a=200,line=3.5,o=100,u=-125)),
       '401915372':dict(oid='0e4ac9baa85b97d437b08b2f6a66e633',home='Villarreal',away='Sabah FK',pre=dict(h=None,d=600,a=None,line=4.5,o=131,u=-157))}
SH2=0.57          # 2nd-half share of goals incl. ~6.4 min added time (56% WC study, 60% EPL 23/24)
LEAD,TRAIL=0.88,1.20   # home side 1-0 up: DR98 0.86/1.33; later work trailing +10-20%
W_INGAME=0.30     # weight of 1st-half shot quality in the 2nd-half rate
def run(refresh_odds=True):
    out={}
    for gid,G in GAMES.items():
        d=get_json("https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/summary",{"event":gid})
        comp=d['header']['competitions'][0]; clock=comp['status'].get('displayClock',"0'"); state=comp['status']['type']['description']
        # Dec 9: a not-started (or finished) match was priced as "0-0 at halftime" and showed fake 7-10% edges.
        if comp['status']['type'].get('state')!='in': continue
        sc={c['homeAway']:int(c.get('score') or 0) for c in comp['competitors']}
        st={}
        for t in d['boxscore']['teams']:
            s={x['name']:x.get('displayValue') for x in t['statistics']}
            side=t.get('homeAway') or ('home' if t['team']['displayName'].startswith(G['home'].split()[0]) else 'away')
            st[side]={k:float(s.get(k) or 0) for k in ['totalShots','shotsOnTarget','wonCorners','yellowCards','redCards']}
        p=G['pre']
        if 'ph' in p:                                   # captured pre-match file (no-vig 1X2 + total)
            mu=mu_from_over(p['line'],p['po']); lh,la=fit(p['ph'],p['pd'],p['pa'],mu)
        elif (po:=imp(p['o'])/(imp(p['o'])+imp(p['u']))) and (mu:=mu_from_over(p['line'],po)) and p['h'] is not None:
            tot=imp(p['h'])+imp(p['d'])+imp(p['a']); lh,la=fit(imp(p['h'])/tot,imp(p['d'])/tot,imp(p['a'])/tot,mu)
        else:   # only draw + total known: fit draw prob and total, favourite = home
            pdr=imp(p['d'])/1.05
            def loss(x):
                lh,la=np.exp(x); g=np.arange(12); P=np.outer(poisson.pmf(g,lh),poisson.pmf(g,la))
                return (np.trace(P)-pdr)**2+0.05*((lh+la)-mu)**2+(0 if lh>la else 1)
            lh,la=np.exp(minimize(loss,np.log([mu*0.75,mu*0.25]),method='Nelder-Mead').x)
        # Gamma-Poisson update on 1st-half xG (0.10 per shot, Opta average), prior strength r = E(90): weight <= ~1/3
        xg={s:0.10*st[s]['totalShots'] for s in st}
        lam90={'home':lh,'away':la}
        rate={s:lam90[s]*SH2*(lam90[s]+xg[s])/(lam90[s]+(1-SH2)*lam90[s]) for s in lam90}
        diff=sc['home']-sc['away']
        if diff>0: rate['home']*=LEAD; rate['away']*=TRAIL
        elif diff<0: rate['home']*=TRAIL; rate['away']*=LEAD
        for s in rate:
            r=st[s]['redCards']; o=st['away' if s=='home' else 'home']['redCards']
            rate[s]*=(0.7**r)*(1.4**o)   # 10 men ~0.7x; extra man ~1.5x (Clegg)
        out[gid]=dict(G=G,score=sc,clock=clock,state=state,pre=(round(lh,2),round(la,2),round(mu,2)),xg=xg,rate=rate,stats=st)
    if refresh_odds:
        for gid,o in out.items():
            r=requests.get(f"https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/events/{o['G']['oid']}/odds",
                params={"apiKey":K,"regions":"us,eu","markets":"h2h,alternate_totals,totals,totals_h2,h2h_h2,btts","oddsFormat":"american"},timeout=30)
            o['odds']=r.json(); o['credits']=r.headers.get('x-requests-remaining')
    return out
def model_probs(o):
    lh,la=o['rate']['home'],o['rate']['away']; sh,sa=o['score']['home'],o['score']['away']
    g=np.arange(15); P=np.outer(poisson.pmf(g,lh),poisson.pmf(g,la))
    fh=sh+g[:,None]; fa=sa+g[None,:]; tot2=g[:,None]+g[None,:]
    res={}
    for L in [0.5,1.5,2.5,3.5]: res[('totals_h2','Over',L)]=P[tot2>L].sum()
    for L in [3.5,4.5,5.5,6.5,7.5,8.5]: res[('total','Over',L)]=P[(fh+fa)>L].sum()
    res[('h2h','home',None)]=P[fh>fa].sum(); res[('h2h','draw',None)]=P[fh==fa].sum(); res[('h2h','away',None)]=P[fh<fa].sum()
    res[('h2h_h2','home',None)]=np.tril(P,-1).sum(); res[('h2h_h2','draw',None)]=np.trace(P); res[('h2h_h2','away',None)]=np.triu(P,1).sum()
    return res
def load_games(day):
    import json as _j
    pg=_j.load(open(os.path.join(S,f"pregame_{day}.json")))
    return {gid:dict(oid=v['oid'],home=v['home'],away=v['away'],pre=v) for gid,v in pg.items()}
if __name__=='__main__':
    if '--date' in sys.argv:
        GAMES.clear(); GAMES.update(load_games(sys.argv[sys.argv.index('--date')+1]))
    out=run(refresh_odds='--no-odds' not in sys.argv)
    import pickle; pickle.dump(out,open(os.environ.get("UCL_OUT",f"{S}/ucl_ht_out.pkl"),"wb"))
    for gid,o in out.items():
        print(gid,o['G']['home'],o['score'],o['clock'],o['state'],'pre',o['pre'],'xg',{k:round(v,2) for k,v in o['xg'].items()},'rate2H',{k:round(v,2) for k,v in o['rate'].items()},'credits',o.get('credits'))
        print('  ',{k:round(v,3) for k,v in model_probs(o).items()})
