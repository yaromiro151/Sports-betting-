"""Re-price every graded first-half snapshot line with the blended minutes rule; compare calibration and playbook ROI."""
import sys
import numpy as np, pandas as pd
from scipy.stats import nbinom
sys.path.insert(0, '/home/user/Sports-betting-')
from sportsedge import live as LV, props as P
from sportsedge.pricing import implied_prob
SP='/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/'
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
L=pd.read_csv(SP+'live_graded.csv'); M=pd.read_csv(SP+'mins_snap.csv')
L=L[L.phase.isin(['q2','half']) & (L.stale!=True)]
J=L.merge(M[['file','player','base_model','played','lead','starter','pf','p_model']].rename(columns={'lead':'abs_lead','pf':'pf_m'}),on=['file','player'],how='inner')
def blend_left(x, w_b=0.20, k_b=0.975, w_s=0.30, k_s=1.025):
    w,k=(w_s,k_s) if x.starter==1 else (w_b,k_b)
    tot=w*x.base_model+(1-w)*x.mins/max(x.played,1)*48*k
    ml=min(max(tot-x.mins,0),max(48-x.played,0))
    if 24<=x.played<36 and x.abs_lead>=20 and x.starter==1: ml*=0.85
    return ml   # no foul cut: the blend absorbs it (fouls show up in first-half minutes)
J['ml_new']=[blend_left(x) for x in J.itertuples()]
J=J[J.mins_left>0.5]
J['exp_new']=J.exp_left*J.ml_new/J.mins_left
def pov(need,exp,stat):
    if need<=0: return 1.0
    if exp<=0: return 0.0
    rr=1/(P.DISPERSION[stat]*2); return float(nbinom.sf(need-1,rr,rr/(rr+exp)))
J['model_new']=[pov(n,e,s) for n,e,s in zip(J.need,J.exp_new,J.stat)]
J['edge_new']=J.model_new-J.imp_over
J['era']=np.where(J.date<'2026-12-10','Nov25-Dec8','Dec10')
J=J.drop_duplicates(['date','player','stat','line','phase'])
m=J.dropna(subset=['fair_over'])
br=lambda p,y: ((p-y)**2).mean()
for era,g in m.groupby('era'):
    print(f"{era}: n={len(g)} Brier model {br(g.model_over,g.over_win):.4f} | blend {br(g.model_new,g.over_win):.4f} | DK fair {br(g.fair_over,g.over_win):.4f}")
    gm=g.copy(); gm['b']=pd.cut(gm.model_new,[0,.3,.4,.5,.6,.7,1])
    print(gm.groupby('b',observed=True).agg(n=('over_win','size'),blend=('model_new','mean'),old=('model_over','mean'),hit=('over_win','mean')).round(3))
# playbook: old vs new
def pb(df, exp_col, edge_col):
    d=df.copy(); d['exp_left']=d[exp_col]; d['edge_over']=d[edge_col]
    return np.array([not LV.halftime_why(r) for _,r in d.iterrows()])
J['pass_old']=pb(J,'exp_left','edge_over'); J['pass_new']=pb(J,'exp_new','edge_new')
for era,g in J.groupby('era'):
    for c in ['pass_old','pass_new']:
        x=g[g[c]]; print(f"{era} {c}: n={len(x)} W={x.over_win.sum()} ROI {x.ret_over.mean():+.3f}")
    both=g[g.pass_old&g.pass_new]; only_old=g[g.pass_old&~g.pass_new]; only_new=g[~g.pass_old&g.pass_new]
    for nm,x in [('both',both),('old only',only_old),('new only',only_new)]:
        print(f"   {nm}: n={len(x)} W={x.over_win.sum()} ROI {x.ret_over.mean() if len(x) else float('nan'):+.3f}")
J.to_csv(SP+'reprice_blend.csv',index=False)
d10=J[(J.era=='Dec10')&(J.pass_old|J.pass_new)][['player','stat','line','over','mins','mins_left','ml_new','final_min','exp_left','exp_new','model_over','model_new','final','over_win','pass_old','pass_new']]
print(d10.round(2).to_string())
