"""League-wide halftime: live.project minutes rule vs median-based bases, and first-half fouls, starters vs bench."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, '/home/user/Sports-betting-')
from sportsedge import props as P
SP = '/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/'
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
d = pd.read_csv(SP + 'fouls_league2.csv', dtype={'pid': str, 'game_id': str})
d = d[(d.rec_min - d.box_min).abs() <= 1.5]
box = P.load_boxscores(2027); box['pid'] = box.pid.astype(str)
box = box.sort_values(['game_date', 'game_id'])
hist = {pid: g[['game_date', 'min']].values for pid, g in box.groupby('pid')}
rows = []
for r in d.itertuples(index=False):
    h = hist.get(r.pid)
    if h is None: continue
    prior = h[h[:, 0] < r.game_date][:, 1].astype(float)
    if len(prior) < 5 or r.h1_min < 3: continue
    rows.append(dict(r._asdict(), n_prior=len(prior), b_model=0.5 * prior.mean() + 0.5 * prior[-5:].mean(),
                     b_med10=float(np.median(prior[-10:])), b_l3=prior[-3:].mean(), b_mean=prior.mean(),
                     b_l5=prior[-5:].mean(), b_l10=prior[-10:].mean()))
X = pd.DataFrame(rows)
def left(base, x, foul_cut_bench=1.0):
    pace = x.h1_min / 24 * 48 * 0.9
    ml = min(max(max(base, pace) - x.h1_min, 0.0), 24.0)
    if x.margin_h1 >= 20 and x.starter == 1: ml *= 0.85
    if x.pf_h1 >= 3: ml *= (0.89 if x.starter == 1 else foul_cut_bench)
    return ml
for b in ['model', 'med10', 'l3', 'mean', 'l5', 'l10']:
    X['p_' + b] = [left(getattr(x, 'b_' + b), x) for x in X.itertuples()]
X['p_auditor'] = np.where(X.starter == 1, X.p_med10, X.p_l3)
X['act'] = X.box_min - X.h1_min
X['grp'] = np.where(X.starter == 1, 'starter', 'bench')
X.to_csv(SP + 'mins_league.csv', index=False)
R = X[X.b_model >= 12]
print('player-games (5+ prior games, 3+ first-half min, 12+ usual):', len(R), 'games', R.game_id.nunique(),
      'dates', R.game_date.min(), R.game_date.max())
def s(g, ps=('p_model', 'p_med10', 'p_l3', 'p_auditor', 'p_mean', 'p_l5')):
    o = dict(n=len(g), act=g.act.mean())
    for p in ps:
        e = g.act - g[p]
        o[p[2:] + '_bias'] = e.mean(); o[p[2:] + '_mae'] = e.abs().mean()
    o['se'] = (g.act - g.p_model).std() / np.sqrt(len(g))
    return pd.Series(o)
print(R.groupby('grp').apply(s, include_groups=False).round(2).T)
R2 = R.copy(); R2['era'] = np.where(R2.game_date < '2026-11-25', 'Oct20-Nov24', 'Nov25-Dec10')
print('\nby era'); print(R2.groupby(['era', 'grp']).apply(s, include_groups=False)[['n', 'model_bias', 'med10_bias', 'l3_bias', 'model_mae', 'med10_mae', 'l3_mae', 'se']].round(2))
# where model and median disagree for bench
R2['gap'] = R2.b_model - R2.b_med10
R2['gap_b'] = pd.cut(R2.gap, [-40, -3, -1, 1, 3, 40])
print('\nby model-minus-median gap'); print(R2.groupby(['grp', 'gap_b'], observed=True).apply(s, include_groups=False)[['n', 'act', 'model_bias', 'med10_bias', 'l3_bias', 'model_mae', 'med10_mae']].round(2))
