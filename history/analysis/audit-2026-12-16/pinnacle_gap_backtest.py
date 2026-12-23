"""Test: DK sides where Pinnacle's (or the 3+ book) no-vig fair price beats DK's price. Hit rate and ROI at DK."""
import glob, re
import numpy as np, pandas as pd
from pathlib import Path
R = str(Path(__file__).resolve().parents[3]) + "/"
box = pd.read_csv(R + "data/nba_box_2027.csv")
box["d"] = box.game_date
def dec(p): return 1 + (p / 100 if p > 0 else 100 / -p)
def imp(p): return 1 / dec(p)
rows = []
files = sorted(glob.glob(R + "history/consensus/nba_2026-12-*.csv"))
byday = {}
for f in files:
    m = re.search(r"nba_(2026-12-\d\d)[T_](\d{4})", f)
    if not m: continue
    day, hhmm = m.group(1), int(m.group(2))
    # the snapshot taken on the slate's own morning/afternoon, before tips (>= 1100Z), earliest one
    if hhmm < 1100: continue
    if day not in byday or hhmm < byday[day][0]: byday[day] = (hhmm, f)
for day, (hh, f) in sorted(byday.items()):
    c = pd.read_csv(f)
    c["gdate"] = pd.to_datetime(c.commence, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    c = c[c.gdate == day]
    b = box[box.d == day].set_index("player")
    for _, r in c.iterrows():
        if r.player not in b.index or pd.isna(r.over) or pd.isna(r.under): continue
        x = b.loc[r.player]
        if isinstance(x, pd.DataFrame): x = x.iloc[0]
        if x["min"] <= 0: continue
        col = {"pts": "pts", "reb": "reb", "ast": "ast", "3pm": "3pm"}.get(r.stat)
        if col is None: continue
        v = x[col]
        for side in ("over", "under"):
            price = r[side]
            won = (v > r.line) if side == "over" else (v < r.line)
            sharp = r.sharp_over if side == "over" else 1 - r.sharp_over
            cons = r.cons_over if side == "over" else 1 - r.cons_over
            rows.append(dict(day=day, player=r.player, stat=r.stat, side=side, line=r.line, price=price,
                             won=won, ret=(dec(price) - 1) if won else -1.0,
                             ev_sharp=sharp * dec(price) - 1 if pd.notna(sharp) else np.nan,
                             ev_cons=cons * dec(price) - 1 if pd.notna(cons) else np.nan,
                             n_books=r.n_books, p_sharp=sharp, p_cons=cons, p_dk=imp(price)))
d = pd.DataFrame(rows)
print("snapshots used:", {k: v[0] for k, v in byday.items()})
print("graded sides:", len(d), "days", d.day.nunique())
def show(m, name):
    s = d[m]
    if len(s) == 0: print(name, "n=0"); return
    print(f"{name:55s} n={len(s):5d} hit={s.won.mean():.3f} avg_p_dk={s.p_dk.mean():.3f} avg_p_sharp={s.p_sharp.mean():.3f} ROI={s.ret.mean():+.3f}")
show(d.ev_sharp.notna(), "all sides with Pinnacle")
show(d.ev_sharp > 0, "Pinnacle EV > 0")
show(d.ev_sharp > 0.02, "Pinnacle EV > 2%")
show(d.ev_sharp > 0.04, "Pinnacle EV > 4%")
show((d.ev_sharp > 0) & (d.side == "under"), "Pinnacle EV > 0, unders")
show((d.ev_sharp > 0) & (d.side == "under") & (d.stat == "3pm"), "Pinnacle EV > 0, 3pm unders")
show((d.ev_sharp > 0) & (d.side == "under") & (d.stat == "ast"), "Pinnacle EV > 0, ast unders")
show((d.ev_sharp > 0) & (d.side == "over"), "Pinnacle EV > 0, overs")
show((d.ev_sharp > 0) & (d.ev_cons <= 0), "Pinnacle EV > 0 but 3+ book consensus EV <= 0")
show((d.ev_sharp > 0) & (d.ev_cons > 0), "Pinnacle EV > 0 AND consensus EV > 0")
show((d.ev_cons > 0) & (d.n_books >= 3), "3+ book consensus EV > 0")
show((d.ev_cons > 0) & (d.n_books >= 3) & (d.side == "under") & (d.stat == "3pm"), "3+ book consensus EV > 0, 3pm unders")
print(d[d.ev_sharp > 0].groupby("day").agg(n=("won", "size"), hit=("won", "mean"), roi=("ret", "mean")).round(3).to_string())
