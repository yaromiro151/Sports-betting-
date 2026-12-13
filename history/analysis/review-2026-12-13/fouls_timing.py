"""League-wide (Oct 20 - Dec 12, ESPN play-by-play): first-half fouls, when the 3rd/4th came, and second-half minutes
against the halftime minutes blend (live.HT_BLEND, the projection used since Dec 11).
Question: does the blend "read" foul trouble (Dec 11 claim: starters 0.99x, bench 18+ 0.98x), or does it miss a late
3rd foul or a 4th foul, which haven't cost first-half minutes yet?
Needs the play-by-play cache (scratchpad pbp/<game_id>.json, ESPN summary 'plays'). Run from the repo root:
  python history/analysis/review-2026-12-13/fouls_timing.py <pbp_dir>
Writes history/analysis/review-2026-12-13/fouls_timing.csv"""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import props as P, live as LV  # noqa: E402

PBP = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent
FOUL_EXCL = re.compile(r"technical|techfoul|3-seconds|turnover|free throw", re.I)
box = P.load_boxscores(2027)
box["pid"] = box.pid.astype(str)


def csec(t):
    t = str(t)
    if ":" in t:
        m, s = t.split(":"); return int(m) * 60 + float(s)
    return float(t)


def elapsed(per, cl):
    return (per - 1) * 720 + (720 - cl) if per <= 4 else 2880 + (per - 5) * 300 + (300 - cl)


def game_rows(gid, b):
    f = PBP / f"{gid}.json"
    if not f.exists():
        return []
    plays = json.loads(f.read_text()).get("plays", [])
    if not plays:
        return []
    pid2team = dict(zip(b.pid, b.team))
    on = {t: set(b[(b.team == t) & (b.starter == 1)].pid) for t in b.team.unique()}
    if any(len(v) != 5 for v in on.values()):
        return []
    secs, fouls, last_t = {}, {}, [0.0]

    def credit(upto):
        dt = upto - last_t[0]
        if dt > 0:
            for t in on:
                for p in on[t]:
                    a = secs.setdefault(p, [0.0, 0.0])
                    a[1] += dt
                    a[0] += max(0.0, min(upto, 1440) - min(last_t[0], 1440))
        last_t[0] = max(last_t[0], upto)
    h1_margin = 0
    for p in plays:
        per = p["period"]["number"]; now = elapsed(per, csec(p["clock"]["displayValue"]))
        credit(now)
        ty = p.get("type", {}).get("text", "")
        parts = [x["athlete"]["id"] for x in (p.get("participants") or [])]
        if per <= 2:
            h1_margin = (p.get("homeScore") or 0) - (p.get("awayScore") or 0)
        if ty == "Substitution" and len(parts) >= 2:
            inn, out = parts[0], parts[1]
            t = pid2team.get(inn) or pid2team.get(out)
            if t in on:
                on[t].discard(out); on[t].add(inn)
        elif ("Foul" in ty or "Charge" in ty) and not FOUL_EXCL.search(ty) and parts:
            fouls.setdefault(parts[0], []).append(now)
    credit(max(2880, last_t[0]))
    home = b[b.home == 1].team.iloc[0] if (b.home == 1).any() else None
    rows = []
    for r in b.itertuples(index=False):
        a = secs.get(r.pid, [0.0, 0.0]); fl = sorted(fouls.get(r.pid, []))
        h1 = [x for x in fl if x <= 1440]
        lead = h1_margin if r.team == home else -h1_margin
        rows.append(dict(game_id=str(gid), game_date=r.game_date, team=r.team, player=r.player, pid=r.pid,
                         starter=r.starter, box_min=r.min, rec_min=a[1] / 60, h1_min=a[0] / 60, pf_h1=len(h1),
                         t3=h1[2] if len(h1) >= 3 else np.nan, t4=h1[3] if len(h1) >= 4 else np.nan,
                         pf_tot=len(fl), lead_h1=lead))
    return rows


rows = []
for gid, b in box.groupby("game_id"):
    rows += game_rows(gid, b)
X = pd.DataFrame(rows)
X = X[(X.rec_min - X.box_min).abs() <= 1.5]
box = box.sort_values(["game_date", "game_id"])
hist = {pid: g[["game_date", "min"]].values for pid, g in box.groupby("pid")}
usual = []
for r in X.itertuples(index=False):
    h = hist.get(r.pid)
    prior = h[h[:, 0] < r.game_date][:, 1].astype(float) if h is not None else np.array([])
    usual.append(0.5 * prior.mean() + 0.5 * prior[-5:].mean() if len(prior) >= 5 else np.nan)
X["usual"] = usual
X = X[X.usual.notna() & (X.h1_min >= 3) & (X.usual >= 15)].copy()


def blend_left(r):
    w, k = LV.HT_BLEND["starter" if r.starter == 1 else "bench"]
    tot = w * r.usual + (1 - w) * (r.h1_min / 24 * 48) * k
    ml = min(max(tot - r.h1_min, 0.0), 24.0)
    if abs(r.lead_h1) >= 20 and r.starter == 1:
        ml *= 0.85
    return ml


X["proj"] = [blend_left(r) for r in X.itertuples()]
X["act"] = X.box_min - X.h1_min
X["grp"] = np.where(X.starter == 1, "starter", "bench")
# when the 3rd foul came: elapsed seconds; Q2 6:00 left = 1080 s
X["foul_band"] = np.select(
    [X.pf_h1 <= 2, (X.pf_h1 == 3) & (X.t3 < 1080), (X.pf_h1 == 3) & (X.t3 >= 1080), X.pf_h1 >= 4],
    ["0-2", "3, 3rd before Q2 6:00", "3, 3rd in Q2's last 6 min", "4+"], "?")
X.to_csv(OUT / "fouls_timing.csv", index=False)


def s(g):
    return pd.Series({"n": len(g), "act": g.act.mean(), "proj": g.proj.mean(), "ratio": g.act.sum() / g.proj.sum(),
                      "se_ratio": (g.act / g.proj.clip(lower=1)).std() / np.sqrt(len(g)), "fouled_out": (g.pf_tot >= 6).mean()})


print("player-games:", len(X), "games:", X.game_id.nunique(), X.game_date.min(), "-", X.game_date.max())
print(X.groupby(["grp", "foul_band"]).apply(s, include_groups=False).round(3).to_string())
print("\nby era (Oct 20 - Nov 24 / Nov 25 - Dec 12), 3+ fouls only")
X["era"] = np.where(X.game_date < "2026-11-25", "Oct20-Nov24", "Nov25-Dec12")
print(X[X.pf_h1 >= 3].groupby(["era", "grp", "foul_band"]).apply(s, include_groups=False).round(3).to_string())
print("\nall 3+ (the Dec 11 claim)")
print(X[X.pf_h1 >= 3].groupby("grp").apply(s, include_groups=False).round(3).to_string())
print("\nlate 3rd or 4+ vs the rest of 3+, both roles")
X["late_or4"] = (X.foul_band == "3, 3rd in Q2's last 6 min") | (X.foul_band == "4+")
print(X[X.pf_h1 >= 3].groupby("late_or4").apply(s, include_groups=False).round(3).to_string())
for nm in ["Scoot Henderson", "Ace Bailey", "Dominick Barlow", "Brandon Miller"]:
    print(X[(X.player == nm) & (X.game_date == "2026-12-12")][["player", "starter", "h1_min", "pf_h1", "t3", "t4",
          "usual", "proj", "act", "pf_tot"]].round(1).to_string(header=False))
