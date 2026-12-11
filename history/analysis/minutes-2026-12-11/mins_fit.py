import numpy as np, pandas as pd
SP='/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/'
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
X=pd.read_csv(SP+'mins_league.csv',dtype={'pid':str,'game_id':str}); X=X[X.b_model>=12].copy()
X['era']=np.where(X.game_date<'2026-11-25','train','test')
def blend(x, w, k):
    tot = w * x.b_model + (1 - w) * x.h1_min * 2 * k
    ml = np.clip(tot - x.h1_min, 0, 24)
    ml = np.where((x.margin_h1 >= 20) & (x.starter == 1), ml * 0.85, ml)
    ml = np.where((x.pf_h1 >= 3) & (x.starter == 1), ml * 0.89, ml)
    return ml
best = {}
for grp, st in [('bench', 0), ('starter', 1)]:
    tr = X[(X.era == 'train') & (X.starter == st)]
    res = []
    for w in np.arange(0, 1.01, 0.05):
        for k in np.arange(0.80, 1.11, 0.025):
            e = tr.act - blend(tr, w, k)
            res.append((w, k, e.abs().mean(), e.mean()))
    r = pd.DataFrame(res, columns=['w', 'k', 'mae', 'bias']).sort_values('mae')
    best[grp] = r.iloc[0]
    print(grp, 'best on train:'); print(r.head(5).round(3).to_string(index=False))
# evaluate on test
for grp, st in [('bench', 0), ('starter', 1)]:
    for era in ['train', 'test']:
        g = X[(X.era == era) & (X.starter == st)]
        w, k = best[grp].w, best[grp].k
        e_new = g.act - blend(g, w, k); e_old = g.act - g.p_model
        print(f"{grp:8s} {era:5s} n={len(g):5d} model bias {e_old.mean():+.2f} mae {e_old.abs().mean():.2f} | blend(w={w:.2f},k={k:.3f}) bias {e_new.mean():+.2f} mae {e_new.abs().mean():.2f}")
X.to_csv(SP+'mins_league_fit.csv',index=False)
