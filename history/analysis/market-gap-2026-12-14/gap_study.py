"""Where our model sits far from the market line: who was right? (NBA pregame boards Nov 25 - Dec 13)"""
import pandas as pd, numpy as np, glob, re
from sportsedge import props as P
box=P.load_boxscores(2027)
box["n"]=box.player.map(P._norm)
fs=[f for f in sorted(glob.glob("data/priced_2026-1*.csv")) if re.search(r"priced_\d{4}-\d{2}-\d{2}(_pm)?\.csv$",f) and "12-14" not in f]
rows=[]
for f in fs:
    day=re.search(r"(\d{4}-\d{2}-\d{2})",f).group(1)
    d=pd.read_csv(f); d["day"]=day
    rows.append(d)
pr=pd.concat(rows).drop_duplicates(["day","player","stat"],keep="last")
pr=pr[pr.stat.isin(["pts","reb","ast","3pm"])]
pr["n"]=pr.player.map(P._norm)
col={"pts":"pts","reb":"reb","ast":"ast","3pm":"fg3m"}
b=box[box.game_date.isin(pr.day.unique())]
out=[]
for s,c in col.items():
    if c not in b: c=[k for k in b.columns if k.lower() in ("3pm","fg3m","threes","tpm")][0]
    x=pr[pr.stat==s].merge(b[["n","game_date",c,"min"]].rename(columns={c:"actual","game_date":"day"}),on=["n","day"],how="inner")
    out.append(x)
d=pd.concat(out); d=d[d["min"]>0]
d["gap"]=d.mu/d.line; d["hit"]=(d.actual>d.line).astype(float)
d["hot"]=d.l5/d.season
print("rows",len(d),"days",d.day.nunique())
def tab(x,lab):
    g=x.groupby(pd.cut(x.gap,[0,0.8,0.9,1.0,1.1,1.2,1.3,9]),observed=True).agg(n=("hit","size"),over_hit=("hit","mean"),model_over=("model_over","mean"),
        mkt_over=("cons_over","mean"),actual_vs_line=("actual",lambda a: 0),).reset_index()
    g["actual/line"]=x.groupby(pd.cut(x.gap,[0,0.8,0.9,1.0,1.1,1.2,1.3,9]),observed=True).apply(lambda y:(y.actual/y.line).mean()).values
    g["mu/line"]=x.groupby(pd.cut(x.gap,[0,0.8,0.9,1.0,1.1,1.2,1.3,9]),observed=True).apply(lambda y:(y.mu/y.line).mean()).values
    print("==",lab); print(g.drop(columns="actual_vs_line").round(3).to_string(index=False))
tab(d,"all stats")
tab(d[d.stat=="ast"],"assists")
big=d[d.gap>=1.2]
print("== model 20%+ above line, by why")
for lab,m in [("hot run l5>=1.25x season",big.hot>=1.25),("not hot",big.hot<1.25),("usage boost>=1.05",big.usage>=1.05),("usage<1.05",big.usage<1.05),
              ("hot AND boost",(big.hot>=1.25)&(big.usage>=1.05))]:
    y=big[m]; print(f"{lab:28s} n={len(y):3d} over hit {y.hit.mean():.3f}  model {y.model_over.mean():.3f}  mkt {y.cons_over.mean():.3f}  actual/line {(y.actual/y.line).mean():.3f}  mu/line {(y.mu/y.line).mean():.3f}")
# what predicts the actual better: mu, line, season?
for s in ["pts","ast","reb"]:
    y=d[d.stat==s].dropna(subset=["mu","line","season","l5"])
    X=np.c_[np.ones(len(y)),y.mu,y.line]; beta=np.linalg.lstsq(X,y.actual,rcond=None)[0]
    X2=np.c_[np.ones(len(y)),y.season,y.l5,y.line]; b2=np.linalg.lstsq(X2,y.actual,rcond=None)[0]
    print(s,len(y),"actual ~ mu, line:",beta.round(2)," | actual ~ season, l5, line:",b2.round(2))
d.to_csv("/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/gap_rows.csv",index=False)
