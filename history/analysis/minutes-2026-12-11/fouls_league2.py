"""League-wide: first-half fouls vs second-half minutes, against the live model's minutes-left rule."""
import json, re, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, '/home/user/Sports-betting-')
from sportsedge import props as P
from sportsedge.sources.espn import get_json
SP = Path('/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad')
box = P.load_boxscores(2027)
box = box[box.game_date <= '2026-12-10']
FOUL_EXCL = re.compile(r'technical|techfoul|3-seconds|turnover|free throw', re.I)

def summary(gid):
    f = SP / 'pbp' / f'{gid}.json'
    if f.exists():
        return json.loads(f.read_text())
    try:
        d = get_json(P.SUMMARY, {'event': gid})
    except Exception:
        return None
    keep = {'plays': d.get('plays', []), 'boxscore': d.get('boxscore', {})}
    f.write_text(json.dumps(keep))
    return keep

def csec(t):
    t = str(t)
    if ':' in t:
        m, s = t.split(':'); return int(m) * 60 + float(s)
    return float(t)

def game_rows(gid):
    s = summary(gid)
    if not s or not s['plays']:
        return []
    b = box[box.game_id.astype(str) == str(gid)]
    pid2team = dict(zip(b.pid.astype(str), b.team))
    on = {t: set(b[(b.team == t) & (b.starter == 1)].pid.astype(str)) for t in b.team.unique()}
    if any(len(v) != 5 for v in on.values()):
        return []
    secs = {}            # pid -> [first-half seconds, total seconds]
    fouls_h1 = {}
    last_t = 0.0         # elapsed game seconds at the last event
    def elapsed(per, cl):
        return (per - 1) * 720 + (720 - cl) if per <= 4 else 2880 + (per - 5) * 300 + (300 - cl)
    def credit(upto):
        nonlocal last_t
        dt = upto - last_t
        if dt > 0:
            for t in on:
                for p in on[t]:
                    a = secs.setdefault(p, [0.0, 0.0])
                    a[1] += dt
                    # first-half part
                    h1 = max(0.0, min(upto, 1440) - min(last_t, 1440))
                    a[0] += h1 if dt > 0 else 0
        last_t = max(last_t, upto)
    for p in s['plays']:
        per = p['period']['number']; cl = csec(p['clock']['displayValue'])
        now = elapsed(per, cl)
        credit(now)
        ty = p.get('type', {}).get('text', '')
        parts = [x['athlete']['id'] for x in (p.get('participants') or [])]
        if ty == 'Substitution' and len(parts) >= 2:
            inn, out = parts[0], parts[1]
            t = pid2team.get(inn) or pid2team.get(out)
            if t in on:
                on[t].discard(out); on[t].add(inn)
        elif ('Foul' in ty or 'Charge' in ty) and not FOUL_EXCL.search(ty) and parts and per <= 2:
            fouls_h1[parts[0]] = fouls_h1.get(parts[0], 0) + 1
    end = max(2880, last_t)
    credit(end)
    # halftime score margin
    h1 = [p for p in s['plays'] if p['period']['number'] <= 2]
    margin = abs(h1[-1]['homeScore'] - h1[-1]['awayScore']) if h1 else 0
    rows = []
    for r in b.itertuples(index=False):
        a = secs.get(str(r.pid), [0.0, 0.0])
        rows.append(dict(game_id=str(gid), game_date=r.game_date, team=r.team, player=r.player, pid=str(r.pid),
                         starter=r.starter, box_min=r.min, rec_min=a[1] / 60, h1_min=a[0] / 60,
                         pf_h1=fouls_h1.get(str(r.pid), 0), margin_h1=margin, pts=r.pts, reb=r.reb))
    return rows

gids = sorted(box.game_id.astype(str).unique())
with ThreadPoolExecutor(max_workers=8) as pool:
    allrows = [r for rows in pool.map(game_rows, gids) for r in rows]
df = pd.DataFrame(allrows)
df.to_csv(SP / 'fouls_league2.csv', index=False)
print(len(df), df.game_id.nunique(), (abs(df.rec_min - df.box_min) <= 1.5).mean())
