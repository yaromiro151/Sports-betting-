"""Dec 29 review: the pregame sides of Dec 28, as if bet (1 unit at the price on the list), and the fun-mode bet's line value.
1. The one NBA side the model staked at the 16:33Z board (history/preflight/2026-12-28-extra-daily1228.csv).
2. Fun mode's two shortlists (history/fun/2026-12-28_1133am.csv, 7 sides; 2026-12-28.csv, 6 sides).
3. Derrick White O14.5 pts: every saved price, and closing-line value = no-vig close minus the break-even of -105.
4. White's history as the audit quoted it.
"Close" is the last full-book snapshot, 00:31Z: 39 minutes before the CLE @ BOS tip, 9 before NO @ TOR, but 1.7 hours
before GS @ PHX and 3.2 before MIN @ DEN.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-29/gate_sides.py"""
import numpy as np
import pandas as pd
from sportsedge import consensus, funmode, props
from sportsedge.pricing import implied_prob

A, D = "history/analysis/review-2026-12-29", "2026-12-28"
pd.set_option("display.width", 250)
N = props._norm
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
T = box[box.game_date == D].assign(k=lambda x: x.player.map(N)).drop_duplicates("k").set_index("k")
SN = {"1633": "2026-12-28T1633", "1807": "2026-12-28T1807", "0000": "2026-12-29T0000", "0031": "2026-12-29T0031"}


def res(p, stat, side, line, price):
    if N(p) not in T.index or T.loc[N(p)]["min"] == 0:
        return np.nan, "VOID", np.nan
    f = float(T.loc[N(p)][stat])
    w = (f > line) == (side == "over")
    return f, "W" if w else "L", (price / 100 if price > 0 else 100 / -price) if w else -1.0


def rec(x):
    y = x[x.result != "VOID"]
    return f"{(y.result == 'W').sum()}-{(y.result == 'L').sum()}, {y.profit.sum():+.2f}u ({len(y)}), VOID {len(x) - len(y)}"


b = pd.read_csv(f"data/priced_{D}.csv")
g = pd.read_csv(f"history/preflight/{D}-extra-daily1228.csv")
rows = []
for r in g.itertuples():
    q = b[(b.player.map(N) == N(r.player)) & (b.stat == r.stat) & (b.line == r.line)].iloc[0]
    f, w, pf = res(r.player, r.stat, r.side, r.line, q[r.side])
    rows.append(dict(game=r.game, player=r.player, stat=r.stat, side=r.side, line=r.line, price=q[r.side], mu=q.mu, final=f,
                     min=T["min"].get(N(r.player), 0), starter=T.starter.get(N(r.player), 0), result=w, profit=pf,
                     verdict=r.verdict))
G = pd.DataFrame(rows)
G.to_csv(f"{A}/gate_sides_graded.csv", index=False)
print("== 1. model sides:", rec(G)); print(G.to_string(index=False)); print(g.reasons.iloc[0][:900])

raw = {t: pd.read_csv(f"history/books/nba_{s}.csv.gz") for t, s in SN.items()}
snaps = {t: consensus.compare(c.drop(columns=[x for x in ("ts", "tag", "upd") if x in c])) for t, c in raw.items()}


def at(t, p, stat, side, line):
    s = snaps[t]
    x = s[(s.player.map(N) == N(p)) & (s.stat == stat) & (s.line == line)]
    if x.empty:
        return None
    x = x.iloc[0]
    reads = [v if side == "over" else 1 - v for v in (x.sharp_over, x.cons_over if (x.n_books or 0) >= 3 else np.nan) if pd.notna(v)]
    dk = np.nan
    if pd.notna(x.over) and pd.notna(x.under):
        po, pu = implied_prob(x.over), implied_prob(x.under)
        dk = (po if side == "over" else pu) / (po + pu)
    return x[side], np.mean(reads) if reads else np.nan, dk


print("\n== 2. fun-mode shortlists")
for lab, f, t0 in [("16:33Z list", f"history/fun/{D}_1133am.csv", "1633"), ("18:07Z list", f"history/fun/{D}.csv", "1807")]:
    out = []
    for r in pd.read_csv(f).itertuples():
        fi, w, pf = res(r.player, r.stat, r.side, r.line, r.price)
        z = at("0031", r.player, r.stat, r.side, r.line) or (np.nan,) * 3
        out.append(dict(game=r.game, player=r.player, stat=r.stat, side=r.side, line=r.line, price=r.price, fair=r.fair, edge=r.edge,
                        dk_close=z[0], fair_close=z[1], clv_fair=z[1] - implied_prob(r.price),
                        clv_dk=z[2] - implied_prob(r.price), final=fi, min=T["min"].get(N(r.player), 0), result=w, profit=pf))
    O = pd.DataFrame(out)
    O.to_csv(f"{A}/fun_{t0}.csv", index=False)
    print(f"\n{lab}:", rec(O), "| close vs price, mean: fair", round(O.clv_fair.mean(), 4), "DK no-vig", round(O.clv_dk.mean(), 4),
          f"({O.clv_fair.notna().sum()} with a close at the line)")
    print(O.round(3).to_string(index=False))

print("\n== 3. White O14.5 pts, break-even at -105:", round(implied_prob(-105), 4))
for t in SN:
    x = raw[t][(raw[t].player == "Derrick White") & (raw[t].stat == "pts") & (raw[t].line == 14.5)].set_index("book")
    nv = {k: implied_prob(v.over) / (implied_prob(v.over) + implied_prob(v.under)) for k, v in x.iterrows()}
    oth = [v for k, v in nv.items() if k not in ("pinnacle", "draftkings")]
    p, f, d = at(t, "Derrick White", "pts", "over", 14.5)
    print(f"{t}Z DK {p:+.0f} | no-vig: DK {d:.4f}, Pinnacle {nv['pinnacle']:.4f}, {len(oth)} others {np.mean(oth):.4f}, fair {f:.4f} | "
          f"minus 51.22%: fair {f - implied_prob(-105):+.4f}, Pinnacle {nv['pinnacle'] - implied_prob(-105):+.4f}, "
          f"others {np.mean(oth) - implied_prob(-105):+.4f}, DK {d - implied_prob(-105):+.4f}")

B = box[(box.player == "Derrick White") & (box["min"] > 0)].sort_values("game_date")
h = B[B.game_date < D]
s = box.groupby(["game_id", "team"]).pts.sum().unstack()
bos = lambda gid: s.loc[gid]["BOS"] - s.loc[gid].drop("BOS").max()
h = h.assign(marg=[bos(i) for i in h.game_id])
print(f"\n== 4. White before Dec 28: {len(h)} games, {h['min'].mean():.1f} min, {h.fga.mean():.1f} shots, {h.pts.mean():.1f} pts, "
      f"over 14.5 {int((h.pts > 14.5).sum())}; last 5 {h.pts.tail(5).mean():.1f}, last 10 {h.pts.tail(10).mean():.1f}; "
      f"wins by 10+: {h[h.marg >= 10].pts.mean():.1f} pts, over {int((h[h.marg >= 10].pts > 14.5).sum())} of {int((h.marg >= 10).sum())}; "
      f"wins by 14: this game's margin")
print("shots, makes, 3s last 6:", h[["game_date", "opp", "min", "fgm", "fga", "3pm", "tpa", "ftm", "pts"]].tail(6).to_string(index=False))
print("Dec 28:", B[B.game_date == D][["min", "fgm", "fga", "3pm", "tpa", "ftm", "fta", "pts", "ast"]].to_string(index=False))
