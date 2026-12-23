import numpy as np, pandas as pd
SP = '/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/'
pd.set_option('display.width', 250)
X = pd.read_csv(SP + 'mins_snap.csv')
X['grp'] = np.where(X.starter == 1, 'starter', 'bench')
H = X[X.phase.isin(['q2', 'half'])].copy()
H = H.sort_values('played').drop_duplicates(['date', 'player'], keep='last')   # one per player-game: latest first-half snapshot
def s(g):
    out = dict(n=len(g), act=g.act_left.mean())
    for p in ['p_model', 'p_med10', 'p_l3', 'p_bench_l3']:
        d = g.act_left - g[p]
        out[p + '_bias'] = d.mean(); out[p + '_ratio'] = g.act_left.sum() / g[p].sum(); out[p + '_mae'] = d.abs().mean()
    out['se_model'] = (g.act_left - g.p_model).std() / np.sqrt(len(g))
    return pd.Series(out)
print('FIRST-HALF snapshots, one per player-game:', len(H), 'games', H.groupby(['date']).file.nunique().sum())
print(H.groupby('grp').apply(s, include_groups=False).round(2).T)
print('\nby date (model bias, bench vs starter):')
print(H.groupby(['date', 'grp']).apply(lambda g: pd.Series(dict(n=len(g), bias=(g.act_left - g.p_model).mean(), med_bias=(g.act_left - g.p_med10).mean())), include_groups=False).round(2).unstack())
# where the two bases disagree
H['gap'] = H.base_model - H.base_med10
H['gap_b'] = pd.cut(H.gap, [-30, -2, 2, 30], labels=['model<median-2', 'within 2', 'model>median+2'])
print('\nwhen the bases disagree:')
print(H.groupby(['grp', 'gap_b'], observed=True).apply(s, include_groups=False)[['n', 'act', 'p_model_bias', 'p_med10_bias', 'p_l3_bias', 'p_model_mae', 'p_med10_mae', 'p_l3_mae']].round(2))
A = X.sort_values('played').drop_duplicates(['date', 'player', 'phase'])
print('\nALL phases (one per player-game-phase):', len(A))
print(A.groupby(['phase', 'grp']).apply(s, include_groups=False)[['n', 'p_model_bias', 'p_model_ratio', 'p_med10_bias', 'p_l3_bias', 'p_model_mae', 'p_med10_mae', 'p_l3_mae']].round(2))
