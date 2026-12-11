"""Q4a on the saved live snapshots: actual remaining minutes vs live.project's minutes and median-based alternatives."""
import re, sys
import numpy as np, pandas as pd
sys.path.insert(0, '/home/user/Sports-betting-')
from sportsedge import props as P
from sportsedge.props import _norm
SP = '/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/'
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 200)
L = pd.read_csv(SP + 'live_graded.csv')
box = P.load_boxscores(2027); box['_n'] = box.player.map(_norm)
box = box.sort_values(['game_date', 'game_id'])

def played_of(game):
    s = re.search(r"\((.*?),", game).group(1)
    if 'Halftime' in s: return 24.0
    m = re.match(r"End of (\d)", s)
    if m: return 12.0 * int(m.group(1))
    m = re.match(r"(\d+):(\d+(?:\.\d+)?) - (\d)", s) or re.match(r"(\d+(?:\.\d+)?) - (\d)", s)
    if m and len(m.groups()) == 3:
        cl = int(m.group(1)) + float(m.group(2)) / 60; per = int(m.group(3))
    elif m:
        cl = float(m.group(1)) / 60; per = int(m.group(2))
    else:
        return np.nan
    return 12.0 * (per - 1) + (12 - cl)

S = L.drop_duplicates(['file', 'player']).copy()
S['played'] = S.game.map(played_of)
S['abs_lead'] = (S.away_pts - S.home_pts).abs()
S['act_left'] = S.final_min - S.mins
if 'pf' not in S: S['pf'] = np.nan
rows = []
for r in S.itertuples():
    h = box[(box._n == r.pn) & (box.game_date < r.date)]
    if len(h) < 3 or pd.isna(r.played):
        continue
    m = h['min'].values
    base_model = 0.5 * m.mean() + 0.5 * m[-5:].mean()
    base_med10 = float(np.median(m[-10:]))
    base_l3 = m[-3:].mean()
    base_med5 = float(np.median(m[-5:]))
    rows.append(dict(file=r.file, date=r.date, phase=r.phase, player=r.player, team=r.team, starter=r.starter_box,
                     mins=r.mins, played=r.played, lead=r.abs_lead, pf=getattr(r, 'pf', np.nan), snap_left=r.mins_left,
                     act_left=r.act_left, final_min=r.final_min, base_model=base_model, base_med10=base_med10,
                     base_l3=base_l3, base_med5=base_med5, n_hist=len(h), role=r.role))
X = pd.DataFrame(rows)

def left(base, x):
    gm = 48.0
    pace = x.mins / max(x.played, 1) * gm * 0.9 if x.played >= 12 else 0.0
    ml = min(max(max(base, pace) - x.mins, 0.0), max(gm - x.played, 0))
    if 24 <= x.played < 36 and x.lead >= 20 and x.starter == 1: ml *= 0.85
    if x.played >= 36 and x.lead >= 20:
        ml = ml * (0.5 if x.played >= 40 else 0.8) if x.starter == 1 else min(ml * 1.4 + 2, gm - x.played)
    f = 0 if pd.isna(x.pf) else x.pf
    if x.starter == 1 and x.played <= 26 and f >= 3: ml *= 0.89
    elif f >= 5: ml *= 0.83
    return ml
for b in ['base_model', 'base_med10', 'base_l3', 'base_med5']:
    X['p_' + b[5:]] = [left(getattr(x, b), x) for x in X.itertuples()]
X['p_bench_l3'] = np.where(X.starter == 1, X.p_med10, X.p_l3)   # the auditor's mix: last-10 median, last 3 for bench
X.to_csv(SP + 'mins_snap.csv', index=False)
print('rows', len(X), 'snapshots', X.file.nunique(), 'dates', X.date.nunique())
print('replication of snapshot mins_left: median abs diff %.2f, within 0.5: %.3f' % ((X.p_model - X.snap_left).abs().median(), ((X.p_model - X.snap_left).abs() <= 0.5).mean()))
