"""Jan 1 review: the fun-mode bet of Dec 31 (Kingston Flemings O3.5 reb +118) against the other books, and the ten sides on
the 11:48 AM list as if bet (1 unit at the list price).
Looks: 16:48Z (the bet), 19:30Z (40 minutes before the 20:10Z tip, the last saved look at MIL @ ATL: no news item, so the
news-speed test never pulled it). For the other games the close is the news-speed test's own pull 5 minutes before the tip.
Also the odds of the fun-mode goal by drift.py's simulation, 200,000 runs.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2027-01-01/fun_bet.py"""
import numpy as np
import pandas as pd
from sportsedge import consensus, funmode, props
from sportsedge.pricing import implied_prob
from sportsedge.funmode import stake

D, N = "2026-12-31", props._norm
pd.set_option("display.width", 250)
box = props.load_boxscores(2027)
T = box[box.game_date == D].assign(k=lambda x: x.player.map(N)).set_index("k")
raw = {t: pd.read_csv(f"history/books/nba_{D}T{t}.csv.gz") for t in ("1648", "1930")}
raw = {t: c[pd.to_datetime(c.commence, utc=True) > pd.Timestamp(f"{D}T{t[:2]}:{t[2:]}Z")] for t, c in raw.items()}   # no in-play prices
q = pd.read_csv(f"history/newslag/quotes_{D}.csv.gz")
q = q[q.tag == "close"]


def look(c, p, stat, side, line):
    x = c[(c.player.map(N) == N(p)) & (c.stat == stat) & (c.line == line)].drop_duplicates("book").set_index("book")
    nv = {k: implied_prob(getattr(v, side)) / (implied_prob(v.over) + implied_prob(v.under)) for k, v in x.iterrows()
          if pd.notna(v.over) and pd.notna(v.under)}
    oth = [v for k, v in nv.items() if k not in ("pinnacle", "draftkings")]
    reads = [v for v in (nv.get("pinnacle"), np.mean(oth) if len(oth) >= 3 else None) if v is not None]
    return dict(dk=x[side].get("draftkings", np.nan), dk_nv=nv.get("draftkings", np.nan), pin=nv.get("pinnacle", np.nan),
                oth=np.mean(oth) if oth else np.nan, n=len(oth), fair=np.mean(reads) if reads else np.nan,
                books={k: int(v) for k, v in x[side].items() if pd.notna(v)}, nv={k: round(v, 3) for k, v in nv.items()})


P = ("Kingston Flemings", "reb", "over", 3.5)
be = implied_prob(118)
print(f"{P} at +118, break-even {be:.4f}")
for t, c in raw.items():
    r = look(c, *P)
    print(t, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, f"| others minus price paid {r['oth'] - be:+.4f}, DK no-vig {r['dk_nv'] - be:+.4f}")
    a = c[(c.player == P[0]) & (c.stat == "reb")][["book", "line", "over", "under"]]
    print("   every line:", a.to_dict("records"))
h = box[(box.player == P[0]) & (box["min"] > 0)].sort_values("game_date")
b4 = h[h.game_date < D]
print(f"before Dec 31: {len(b4)} games, {b4.reb.mean():.2f} reb, {b4['min'].mean():.1f} min, over 3.5 in {(b4.reb > 3.5).sum()}; last 10 {(b4.reb.tail(10) > 3.5).sum()} of 10; night", h[h.game_date == D][["min", "reb"]].to_dict("records"))

rows = []
for r in pd.read_csv(f"history/fun/{D}_1148am.csv").itertuples():
    c = q[q.game == r.game]
    when = "tip-5" if len(c) else "19:30Z"
    c = c if len(c) else raw["1930"]
    z = look(c, r.player, r.stat, r.side, r.line)
    m = T["min"].get(N(r.player), 0)
    f = float(T.loc[N(r.player)][r.stat]) if m else np.nan
    w = np.nan if not m else (f > r.line) == (r.side == "over")
    rows.append(dict(game=r.game, player=r.player, side=f"{r.side[0].upper()}{r.line} {r.stat}", price=r.price, edge=r.edge, close=when, dk_close=z["dk"],
                     fair_close=round(z["fair"] - implied_prob(r.price), 4), dk_nv=round(z["dk_nv"] - implied_prob(r.price), 4), final=f, min=m,
                     res="VOID" if not m else "W" if w else "L", u=0 if not m else (r.price / 100 if r.price > 0 else 100 / -r.price) if w else -1.0))
O = pd.DataFrame(rows)
O.to_csv("history/analysis/review-2027-01-01/fun_1648.csv", index=False)
print(O.round(3).to_string(index=False))
G = O[O.res != "VOID"]
print("as if bet:", (G.res == "W").sum(), "-", (G.res == "L").sum(), round(G.u.sum(), 2), "u; close vs price, mean", round(O.fair_close.mean(), 4), O.fair_close.notna().sum())

rng = np.random.default_rng(101)
n = 200000
for start in (819.27, 632.83):
    for loss in (0.03, 0.0):
        days = (pd.Timestamp("2027-02-27") - pd.Timestamp("2027-01-01")).days + 1
        b = np.full(n, start); alive = np.ones(n, bool); p = (1 - loss) / (1 + 100 / 110); low = b.copy()
        for _ in range(days):
            s = np.where(alive, np.minimum(np.maximum(1, np.round(.25 * b)), np.ceil((1500 - b) / (100 / 110))), 0)
            b = b + np.where(rng.random(n) < p, s * 100 / 110, -s)
            alive &= (b < 1500) & (b >= 10)
        print(f"from ${start}, {loss:.0%} lost per bet, {days} days: reach $1,500 {np.mean(b >= 1500):.1%}, end under $50 {np.mean(b < 50):.1%}, median ${np.median(b):.0f}")
print("next stake from $819.27:", stake(819.27, -110) if stake.__code__.co_argcount > 1 else stake(819.27))
