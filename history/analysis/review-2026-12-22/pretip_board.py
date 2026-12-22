"""Dec 22 review: which board did the pre-tip gate read? `preflight.run` reads data/priced_<date>.csv only. On Dec 18
and 19 the pre-tip re-price overwrote that file; on Dec 20 and 21 it was saved as data/priced_<date>-pretip.csv and the
11:47 board stayed at data/priced_<date>.csv. For each pre-tip gate file, every NBA side whose reasons quote a DK price
("at DK <price>") or say "not on today's priced board" is compared with both boards.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/pretip_board.py"""
import re
from pathlib import Path
import pandas as pd
from sportsedge import props

key = lambda n: re.sub(r"[^a-z]", "", props._norm(n))


def idx(f):
    b = pd.read_csv(f)
    b["k"] = b.player.map(key)
    return b.drop_duplicates(["k", "stat", "line"]).set_index(["k", "stat", "line"])


for d in ("2026-12-20", "2026-12-21"):
    am, pt = idx(f"data/priced_{d}.csv"), idx(f"data/priced_{d}-pretip.csv")
    g = pd.read_csv(sorted(Path("history/preflight").glob(f"{d}-extra-pretip*.csv"))[0])
    g = g[g.sport == "nba"]
    n_q = n_am = n_pt = n_off = n_off_on_pt = 0
    for r in g.itertuples():
        k = (key(r.player), r.stat, r.line)
        m = re.search(r"at DK ([+-]\d+)", str(r.reasons))
        if m:
            q = float(m.group(1))
            a = am.loc[k][r.side] if k in am.index else None
            p = pt.loc[k][r.side] if k in pt.index else None
            n_q += 1
            n_am += a == q
            n_pt += p == q
            if a != p:
                print(f"{d} {r.player} {r.stat} {r.side} {r.line}: gate quoted {q:+.0f}, 11:47 board {a}, pre-tip board {p}")
        if "not on today's priced board" in str(r.reasons):
            n_off += 1
            n_off_on_pt += k in pt.index
    print(f"{d}: {len(g)} NBA pre-tip sides; {n_q} quote a DK price: matches the 11:47 board {n_am}, the pre-tip board "
          f"{n_pt}; 'not on today's priced board' {n_off}, of which on the pre-tip board {n_off_on_pt}")
