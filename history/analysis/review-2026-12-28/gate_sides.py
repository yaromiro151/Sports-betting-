"""Dec 28 review: the pregame sides of Dec 27, as if bet (1 unit at DK's price on the board the gate read).
1. The 12 NBA sides the model staked at 11:47 (history/preflight/2026-12-27-extra-daily1227.csv, `extra` rows; the NFL board had none).
2. Fun mode's two shortlists (history/fun/2026-12-27_1148am.csv, 8 sides; 2026-12-27.csv, 14 sides), picked by price and not by the
   model, with the 18:47Z verdicts and DK / Pinnacle / other books at the later full-book snapshots (18:47Z, 20:08Z).
3. The three fun-mode picks (Clingan, Hart, Durant): result, and the price against the last full-book snapshot.
4. Durant's history as the audit quoted it.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-28/gate_sides.py"""
import numpy as np
import pandas as pd
from sportsedge import consensus, funmode, props
from sportsedge.pricing import implied_prob

A, D = "history/analysis/review-2026-12-28", "2026-12-27"
pd.set_option("display.width", 250)
N = props._norm
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
T = box[box.game_date == D].assign(k=lambda x: x.player.map(N)).drop_duplicates("k").set_index("k")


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
g = pd.read_csv(f"history/preflight/{D}-extra-daily1227.csv")
g = g[g.source == "extra"]
rows = []
for r in g.itertuples():
    q = b[(b.player.map(N) == N(r.player)) & (b.stat == r.stat) & (b.line == r.line)].iloc[0]
    pr, ot = q[r.side], q["over" if r.side == "under" else "under"]
    f, w, pf = res(r.player, r.stat, r.side, r.line, pr)
    rows.append(dict(game=r.game, player=r.player, stat=r.stat, side=r.side, line=r.line, price=pr, mu=q.mu, season=q.season,
                     model_p=round(1 - q.model_over if r.side == "under" else q.model_over, 3),
                     dk_nv=round(implied_prob(pr) / (implied_prob(pr) + implied_prob(ot)), 3), final=f,
                     min=T["min"].get(N(r.player), 0), starter=T.starter.get(N(r.player), 0), result=w, profit=pf, verdict=r.verdict))
G = pd.DataFrame(rows)
G.to_csv(f"{A}/gate_sides_graded.csv", index=False)
print("== 1. model sides, 11:47:", rec(G))
v = G[G.result != "VOID"]
print("DK expected wins", round(v.dk_nv.sum(), 2), "model", round(v.model_p.sum(), 2))
print(G.to_string(index=False))

print("\n== 2. fun-mode shortlists")
snaps = {}
for t in ("1648", "1847", "2008"):
    c = pd.read_csv(f"history/books/nba_{D}T{t}.csv.gz")
    c = c.drop(columns=[x for x in ("ts", "tag", "upd") if x in c])
    snaps[t] = consensus.compare(c)
gate = pd.read_csv(f"history/preflight/{D}-extra-{D}.csv")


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


for lab, f, t0 in [("11:48 list", f"history/fun/{D}_1148am.csv", "1648"), ("1:47 PM list", f"history/fun/{D}.csv", "1847")]:
    s = pd.read_csv(f)
    out = []
    for r in s.itertuples():
        fi, w, pf = res(r.player, r.stat, r.side, r.line, r.price)
        z = {f"dk_{t}": (at(t, r.player, r.stat, r.side, r.line) or (np.nan,) * 3) for t in ("1847", "2008")}
        gv = gate[(gate.player.map(N) == N(r.player)) & (gate.stat == r.stat) & (gate.side == r.side) & (gate.line == r.line)]
        last = z["dk_2008"]
        out.append(dict(player=r.player, stat=r.stat, side=r.side, line=r.line, price=r.price, fair=r.fair, edge=r.edge,
                        dk_1847=z["dk_1847"][0], dk_2008=last[0], fair_2008=round(last[1], 3) if last[1] == last[1] else np.nan,
                        dk_nv_2008=round(last[2], 3) if last[2] == last[2] else np.nan,
                        clv_fair=round(last[1] - implied_prob(r.price), 3) if last[1] == last[1] else np.nan,
                        verdict=gv.verdict.iloc[0] if len(gv) else "", news=funmode.news_problem(gv.reasons.iloc[0]) if len(gv) else "",
                        final=fi, result=w, profit=pf))
    O = pd.DataFrame(out)
    O.to_csv(f"{A}/fun_{t0}.csv", index=False)
    print(f"\n{lab}:", rec(O), "| fair at 20:08Z minus the price taken, mean", round(O.clv_fair.mean(), 4), f"({O.clv_fair.notna().sum()})")
    print(O.to_string(index=False))

print("\n== 3. Durant U3.5 at each snapshot (DK price, fair, DK no-vig)")
for t in snaps:
    print(t, [round(float(v), 4) for v in at(t, "Kevin Durant", "ast", "under", 3.5) or ()])
for nm, st_, sd, ln, pr in [("Donovan Clingan", "reb", "under", 11.5, -138), ("Josh Hart", "ast", "over", 4.5, 100),
                            ("Kevin Durant", "ast", "under", 3.5, -102), ("Scoot Henderson", "3pm", "under", 1.5, 116)]:
    f, w, pf = res(nm, st_, sd, ln, pr)
    print(nm, sd, ln, st_, pr, "final", f, w, f"$111 -> {111 * pf:+.2f}", "| 18:47Z", at("1847", nm, st_, sd, ln), "| 20:08Z", at("2008", nm, st_, sd, ln))

h = box[(box.player == "Kevin Durant") & (box.game_date < D) & (box["min"] > 0)].sort_values("game_date")
m = box.groupby(["game_id", "team"]).pts.sum().reset_index().merge(box.groupby(["game_id", "team"]).pts.sum().reset_index().rename(columns={"team": "o", "pts": "op"}), on="game_id")
m = m[m.team != m.o].set_index(["game_id", "team"])
h["marg"] = [m.loc[(a, b_)].pts - m.loc[(a, b_)].op for a, b_ in zip(h.game_id, h.team)]
print(f"\n== 4. Durant under 3.5 ast: {int((h.ast < 3.5).sum())} of {len(h)}, last 10 {int((h.ast.tail(10) < 3.5).sum())}, "
      f"wins by 15+: {int((h[h.marg >= 15].ast < 3.5).sum())} of {int((h.marg >= 15).sum())}")
c = box[(box.player == "Donovan Clingan") & (box.game_date < D) & (box["min"] > 0)].sort_values("game_date")
print(f"Clingan under 11.5 reb: {int((c.reb < 11.5).sum())} of {len(c)}, last 10 {int((c.reb.tail(10) < 11.5).sum())}")
j = box[(box.player == "Josh Hart") & (box.game_date < D) & (box["min"] > 0)]
pl = lambda n: set(box[(box.player == n) & (box["min"] > 0)].game_date)
both = j[j.game_date.isin(pl("Landry Shamet") & pl("OG Anunoby"))]
no_s = j[~j.game_date.isin(pl("Landry Shamet"))]
print(f"Hart over 4.5 ast: {int((j.ast > 4.5).sum())} of {len(j)}; with Shamet and Anunoby {int((both.ast > 4.5).sum())} of {len(both)}; "
      f"without Shamet {int((no_s.ast > 4.5).sum())} of {len(no_s)}")
