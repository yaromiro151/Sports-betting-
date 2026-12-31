"""Dec 31 review: the pregame sides of Dec 30 as if bet (1 unit at the price on the list), and the fun-mode bet's line value.
1. Fun mode's shortlist, history/fun/2026-12-30.csv (7 sides, 23:20Z prices; no side qualified at 16:48Z), with the gate's verdict,
   and the one model side sent through the gate at 16:49Z (Bassey U11.5 pts).
2. Neemias Queta U11.5 pts: every saved price, and closing-line value = no-vig close minus the break-even of +103.
3. Queta's history and his night.
4. The four fun-mode bets' line value in one table.
"Close" = the last full-book look before that game's tip: the 00:05Z snapshot, or the news-speed test's own pull 5 minutes
before the tip (history/newslag/quotes_2026-12-30.csv.gz), which all six games have.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-31/gate_sides.py"""
import numpy as np
import pandas as pd
from sportsedge import consensus, funmode, props, staking
from sportsedge.pricing import implied_prob

A, D = "history/analysis/review-2026-12-31", "2026-12-30"
pd.set_option("display.width", 260)
N = props._norm
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
T = box[box.game_date == D].assign(k=lambda x: x.player.map(N)).drop_duplicates("k").set_index("k")
raw = {t: pd.read_csv(f"history/books/nba_{t}.csv.gz") for t in ("2026-12-30T1648", "2026-12-30T2320", "2026-12-31T0005")}
q = pd.read_csv(f"history/newslag/quotes_{D}.csv.gz")
last = q[q.tag == "close"]
cmp_ = lambda c: consensus.compare(c.drop(columns=[x for x in ("ts", "tag", "upd") if x in c]))
snaps = {t[-4:]: cmp_(c) for t, c in raw.items()}
closes = {g: (x.ts.iloc[0][11:16] + "Z", cmp_(x)) for g, x in last.groupby("game")}


def res(p, stat, side, line, price):
    if N(p) not in T.index or T.loc[N(p)]["min"] == 0:
        return np.nan, "VOID", np.nan
    f = float(T.loc[N(p)][stat])
    w = (f > line) == (side == "over")
    return f, "W" if w else "L", (price / 100 if price > 0 else 100 / -price) if w else -1.0


def rec(x):
    y = x[x.result != "VOID"]
    return f"{(y.result == 'W').sum()}-{(y.result == 'L').sum()}, {y.profit.sum():+.2f}u ({len(y)}), VOID {len(x) - len(y)}"


def at(s, p, stat, side, line):
    x = s[(s.player.map(N) == N(p)) & (s.stat == stat) & (s.line == line)]
    if x.empty:
        return np.nan, np.nan, np.nan
    x = x.iloc[0]
    reads = [v if side == "over" else 1 - v for v in (x.sharp_over, x.cons_over if (x.n_books or 0) >= 3 else np.nan) if pd.notna(v)]
    dk = np.nan
    if pd.notna(x.over) and pd.notna(x.under):
        po, pu = implied_prob(x.over), implied_prob(x.under)
        dk = (po if side == "over" else pu) / (po + pu)
    return x[side], np.mean(reads) if reads else np.nan, dk


print("== 1. fun-mode shortlists")
gate = pd.read_csv(f"history/preflight/{D}-extra-{D}.csv")
V = {(N(r.player), r.stat, r.side, float(r.line)): ("held: news" if funmode.news_problem(r.reasons) else r.verdict) for r in gate.itertuples()}
for lab, f in [("6:20 PM list (23:20Z prices)", f"history/fun/{D}.csv")]:
    out = []
    for r in pd.read_csv(f).itertuples():
        fi, w, pf = res(r.player, r.stat, r.side, r.line, r.price)
        when, s = closes.get(r.game, ("00:05Z", snaps["0005"]))
        z = at(s, r.player, r.stat, r.side, r.line)
        out.append(dict(game=r.game, player=r.player, stat=r.stat, side=r.side, line=r.line, price=r.price, fair=r.fair, edge=r.edge,
                        gate=V.get((N(r.player), r.stat, r.side, float(r.line)), "held: news"), close_at=when, dk_close=z[0], fair_close=z[1],
                        clv_fair=z[1] - implied_prob(r.price), clv_dk=z[2] - implied_prob(r.price), final=fi,
                        min=T["min"].get(N(r.player), 0), result=w, profit=pf))
    O = pd.DataFrame(out)
    O.to_csv(f"{A}/fun_2320.csv", index=False)
    print(f"\n{lab}:", rec(O), "| close vs price, mean: fair", round(O.clv_fair.mean(), 4), "DK no-vig", round(O.clv_dk.mean(), 4),
          f"({O.clv_fair.notna().sum()} with a close at the line)")
    print(O.round(3).to_string(index=False))
    for g, x in O.groupby(O.gate == "held: news"):
        print("  held for news:" if g else "  not held:", rec(x))

P, ST, L, S, PR = "Neemias Queta", "pts", 11.5, "under", 103
be = implied_prob(PR)
print(f"\n== 2. {P} U{L} {ST}, break-even at {PR:+d}: {be:.4f}")
looks = {t[-4:] + "Z": (c, snaps[t[-4:]]) for t, c in raw.items()}
for t, x in q[q.game == "BOS @ CHI"].groupby("ts"):
    looks[t[11:16] + f"Z ({x.tag.iloc[0]})"] = (x, cmp_(x))
for t, (c, s_) in looks.items():
    x = c[(c.player == P) & (c.stat == ST) & (c.line == L)].drop_duplicates("book").set_index("book")
    nv = {k: implied_prob(v.under) / (implied_prob(v.over) + implied_prob(v.under)) for k, v in x.iterrows()
          if pd.notna(v.over) and pd.notna(v.under)}
    oth = {k: round(v, 4) for k, v in nv.items() if k not in ("pinnacle", "draftkings")}
    p, f, d = at(s_, P, ST, S, L)
    print(f"{t} DK {p:+.0f} | no-vig: DK {d:.4f}, Pinnacle {nv.get('pinnacle', np.nan):.4f}, {len(oth)} others {np.mean(list(oth.values())) if oth else np.nan:.4f}, "
          f"fair {f:.4f} | minus {be:.4f}: fair {f - be:+.4f}, others {(np.mean(list(oth.values())) if oth else np.nan) - be:+.4f}, DK {d - be:+.4f} | {oth}")
    if x.empty:
        print("   lines at this look:", c[(c.player == P) & (c.stat == ST)][["book", "line", "over", "under"]].to_dict("records"))

B = box[(box.player == P) & (box["min"] > 0)].sort_values("game_date")
h = B[B.game_date < D]
print(f"\n== 3. {P} before Dec 30: {len(h)} games, {h['min'].mean():.1f} min, {h[ST].mean():.1f} {ST}, under {L} {int((h[ST] < L).sum())}; "
      f"last 5 {h[ST].tail(5).mean():.1f}, last 10 {h[ST].tail(10).mean():.1f} (under {L}: {int((h[ST].tail(10) < L).sum())} of 10)")
print("Dec 30:", B[B.game_date == D][["min", "fgm", "fga", "3pm", "reb", "pts"]].to_string(index=False))

print("\n== 4. the four fun-mode bets, line value (fair by the other books minus the price paid)")
lastq = closes.get("BOS @ CHI", ("", snaps["0005"]))[1]
f_close = at(lastq, P, ST, S, L)
tot = []
for d_, p, st, sd, ln, pr, f0, f1, dk1, wl in [
        ("2026-12-27", "Kevin Durant", "ast", "under", 3.5, -102, .518, .519, np.nan, "won"),       # Dec 28 review
        ("2026-12-28", "Derrick White", "pts", "over", 14.5, -105, .5287, .5047, .4690, "lost"),     # Dec 29 review
        ("2026-12-29", "Jalen Suggs", "ast", "under", 5.5, -117, .549, .547, .505, "won"),           # Dec 30 review
        ("2026-12-30", P, ST, S, L, PR, at(snaps["2320"], P, ST, S, L)[1], f_close[1], f_close[2], "won")]:
    b = implied_prob(pr)
    tot.append((f0 - b, f1 - b))
    print(f"{d_} {p} {st} {sd} {ln} at {pr}: paid {b:.1%}, fair when bet {f0:.1%} ({f0 - b:+.1%}), at the close {f1:.1%} ({f1 - b:+.1%}), "
          f"DK's own close {dk1:.1%} ({dk1 - b:+.1%}), {wl}")
print("mean:", np.round(np.nanmean(np.array(tot), 0), 4))

print("\n== 5. the model side at the gate (16:49Z)")
b = pd.read_csv(f"data/priced_{D}.csv")
r_ = b[(b.player == "Charles Bassey") & (b.stat == "pts")].iloc[0]
print("Bassey", r_.line, "under", r_.under, "mu", r_.mu, "final", res("Charles Bassey", "pts", "under", 11.5, r_.under))
