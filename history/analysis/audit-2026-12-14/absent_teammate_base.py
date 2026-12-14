# Run: python history/analysis/audit-2026-12-14/absent_teammate_base.py data/nba_box_2026.csv pts  (or reb, ast; 2027 = this season)
# Player-games where a regular teammate (25+ min, starter) missed the team's last 2 games and tonight. "ratio" = the player's
# average without him / with him (3+ without, 5+ with). act/base = actual vs the model base (0.6 season + 0.4 last 5).
import sys, pandas as pd, numpy as np
def run(path, stat='pts', floor=8, ratio_bar=1.1, months=None):
    b = pd.read_csv(path)
    b = b[b['min'] > 0]
    out = []
    for team, tb in b.groupby('team'):
        dates = sorted(tb.game_date.unique())
        played = {d: set(tb[tb.game_date == d].player) for d in dates}
        for i in range(12, len(dates)):
            d = dates[i]
            if months and int(d[5:7]) not in months:
                continue
            prior = tb[tb.game_date < d]
            pm = prior.groupby('player').agg(m=('min', 'mean'), st=('starter', 'mean'), gp=('min', 'size'))
            regs = pm[(pm.m >= 25) & (pm.st >= 0.5) & (pm.gp >= 5)].index
            absent = [t for t in regs if t not in played[d] and t not in played[dates[i-1]] and t not in played[dates[i-2]]]
            if not absent:
                continue
            for p in played[d]:
                g = prior[prior.player == p].sort_values('game_date')
                if len(g) < 10 or g[stat].mean() < floor:
                    continue
                season, l5 = g[stat].mean(), g[stat].tail(5).mean()
                base = 0.6 * season + 0.4 * l5
                act = tb[(tb.game_date == d) & (tb.player == p)][stat].iloc[0]
                best = None
                for t in absent:
                    if t == p: continue
                    tdates = set(prior[prior.player == t].game_date)
                    w = g[g.game_date.isin(tdates)][stat]; wo = g[~g.game_date.isin(tdates)][stat]
                    if len(w) >= 5 and len(wo) >= 3 and w.mean() > 0:
                        r = wo.mean() / w.mean()
                        if best is None or r > best[0]:
                            best = (r, wo.mean(), len(wo))
                if best:
                    out.append(dict(date=d, team=team, player=p, act=act, base=base, season=season, wo=best[1], r=best[0], nwo=best[2]))
    return pd.DataFrame(out)
if __name__ == '__main__':
    stat = sys.argv[2] if len(sys.argv) > 2 else 'pts'
    floor = {'pts': 8, 'reb': 3, 'ast': 2}[stat]
    d = run(sys.argv[1], stat, floor)
    for lo, hi in [(0, 0.9), (0.9, 1.1), (1.1, 1.2), (1.2, 9)]:
        s = d[(d.r >= lo) & (d.r < hi)]
        if len(s):
            print(f'{sys.argv[1][-8:-4]} {stat} ratio {lo}-{hi}: n {len(s):4d}  act/base {s.act.sum()/s.base.sum():.3f}  act/season {s.act.sum()/s.season.sum():.3f}  act/without-avg {s.act.sum()/s.wo.sum():.3f}')
