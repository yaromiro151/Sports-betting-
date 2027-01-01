"""Jan 1 review: the re-test the user agreed to wait for (RULES Dec 27, item 9): the halftime score filter for teams up
6+, once 60 new lines were in. Lines = the coded live.props_anyway list (an over that fails only the score filter, 10%+
live edge, DK's live price, not stale), team up 6+.
1. New lines alone (Dec 20-31), and the part after the user set the bar (Dec 26-31).
2. Pooled with the Nov 25 - Dec 8 sample the filter was built on, and with every other graded night (Dec 10-19: the Dec 15
   review's anyway_repriced.csv, then the Dec 17-20 reviews' halftime_graded.csv through live.halftime_why; Dec 15 was one
   game within 5 at the half).
3. Is it one night, one team-game, one team or one player? Leave one out, and one line per player-game.
4. The same dates' playbook overs (team within 5) and down-6+ lines, for comparison.
5. The coded live stake (staking.single, live=True, today's weight) on every line.
Intervals: bootstrap (20,000) by team-game and by night.
Run from the repo root after grade_halftime.py: PYTHONPATH=. python history/analysis/review-2027-01-01/score_filter_retest.py"""
import numpy as np
import pandas as pd
from sportsedge import live, props, staking
from sportsedge.pricing import implied_prob

rng = np.random.default_rng(1230)
def R(d):
    return f"history/analysis/review-2026-12-{d}/" if d < 32 else "history/analysis/review-2027-01-01/"

C = ["night", "game", "player", "team", "stat", "line", "over", "under", "model_over", "team_lead", "final", "won", "ret"]


def lines(d, night, src):
    """The coded list out of one night's graded snapshot, up and down 6+."""
    d = d[~d.stale.astype(bool)].copy()
    d["team_lead"] = [live.team_lead_of(r) for _, r in d.iterrows()]
    w = [live.halftime_why(r) for _, r in d.iterrows()]
    d = d[[bool(x) and all(s.startswith(("team up", "team down")) for s in x) for x in w]]
    return d.assign(night=night, game=d.game.str.split(" \\(").str[0], won=d.over_won.astype(bool), ret=d.over_profit, src=src)


def boot(x, key, B=20000):
    g = x.groupby(key).ret.agg(["sum", "size"]).to_numpy()
    i = rng.integers(0, len(g), (B, len(g)))
    return np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])


def show(lab, x):
    n, w = len(x), int(x.won.sum())
    a, b = boot(x, ["night", "game", "team"])
    c, e = boot(x, ["night"])
    be = x.over.map(implied_prob).mean()
    print(f"{lab}: {n} lines, {w}-{n - w}, hit {w / n:.1%} vs break-even {be:.1%}, {x.ret.sum():+.2f}u, {x.ret.mean():+.1%} "
          f"(95% by team-game {a:+.1%} to {b:+.1%} [{x.groupby(['night', 'game', 'team']).ngroups}]; by night {c:+.1%} to {e:+.1%} [{x.night.nunique()}])")


fr = [lines(pd.read_csv(R(d) + "halftime_graded.csv"), f"2026-12-{d - 1:02d}", "new")
      for d in (21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32)]
N = pd.concat(fr, ignore_index=True)
up, down = N[N.team_lead > 5], N[N.team_lead < -5]
late = up[up.night >= "2026-12-26"]
print("== 1. new lines alone")
show("up 6+, Dec 20-31", up)
show("  before the bar was set (Dec 20-25)", up[up.night < "2026-12-26"])
show("  after it (Dec 26-31)", late)

print("\n== 2. pooled")
H = pd.read_csv("history/analysis/halftime-2026-12-10/halftime_lines.csv")
H = H.assign(team_lead=H.lead, over_won=H.over_win, over_profit=H.ret_over, game=H.matchup)
h = pd.concat([lines(x, d, "build") for d, x in H.groupby("date")], ignore_index=True)
show("build sample, Nov 25 - Dec 8", h[h.team_lead > 5])
show("build + new", pd.concat([h[h.team_lead > 5], up]))
Q = pd.read_csv(R(15) + "anyway_repriced.csv")
Q = Q[Q.night >= "2026-12-10"].drop_duplicates("dup_key").assign(won=lambda d: d.over_win.astype(bool), ret=lambda d: d.ret_over)
Q["game"] = "?"                 # no game column; night + team is the same cluster
box = props.load_boxscores(2027)
tm = {(str(d), props._norm(p)): t for d, p, t in zip(box.game_date.astype(str), box.player, box.team)}
Q["team"] = [tm.get((n, props._norm(p)), "?") for n, p in zip(Q.night, Q.player)]
m = pd.concat([lines(pd.read_csv(R(d) + "halftime_graded.csv").drop_duplicates(["player", "stat", "line"], keep="last"),
                     f"2026-12-{d - 1:02d}", "mid") for d in (17, 18, 19, 20)], ignore_index=True)
mid = pd.concat([Q, m], ignore_index=True)
show("between, Dec 10-19", mid[mid.team_lead > 5])
ALL = pd.concat([h, mid, N], ignore_index=True)
allup = ALL[ALL.team_lead > 5]
show("everything graded, Nov 25 - Dec 31", allup)
show("  down 6+, everything", ALL[ALL.team_lead < -5])
bn = allup.groupby("night").agg(n=("ret", "size"), W=("won", "sum"), units=("ret", "sum")).round(2)
print(bn.to_string())
print("nights with a profit:", int((bn.units > 0).sum()), "of", len(bn))

print("\n== 3. one night, one game, one team, one player? (new lines)")
for key in (["night"], ["night", "game", "team"], ["team"], ["player"]):
    g = up.groupby(key).ret.agg(["sum", "size"])
    loo = (up.ret.sum() - g["sum"]) / (len(up) - g["size"])
    top = g["sum"].sort_values(ascending=False)
    print(f"by {'+'.join(key)}: {len(g)} groups, best {top.index[0]} {top.iloc[0]:+.2f}u, worst {top.index[-1]} {top.iloc[-1]:+.2f}u; "
          f"biggest share of lines {g['size'].max()}; leave one out: {loo.min():+.1%} to {loo.max():+.1%}")
top3 = up.groupby(["night", "game", "team"]).ret.sum().sort_values(ascending=False).index[:3]
show("  without the three best team-games", up[~up.set_index(["night", "game", "team"]).index.isin(top3)])
show("  one line per player-game (the bigger edge)", up.sort_values("edge_over", ascending=False).drop_duplicates(["night", "player"]))
up = up.assign(band=pd.cut(up.team_lead, [5, 9, 14, 100], labels=["6-9", "10-14", "15+"]))
for b, x in up.groupby("band", observed=True):
    show(f"  up {b}", x)
A2 = allup.assign(band=pd.cut(allup.team_lead, [5, 9, 14, 100], labels=["6-9", "10-14", "15+"]))
for b, x in A2.groupby("band", observed=True):
    show(f"  everything graded, up {b}", x)
print("losses by one:", int(((~up.won) & (up.line - up.final <= 1)).sum()), "of", int((~up.won).sum()),
      "| wins by one:", int((up.won & (up.final - up.line <= 1)).sum()), "of", int(up.won.sum()))

print("\n== 4. the same nights, for comparison (Dec 20-31)")
pb = []
for d in (21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32):
    x = pd.read_csv(R(d) + "halftime_graded.csv")
    x = x[~x.stale.astype(bool)].copy()
    x["team_lead"] = [live.team_lead_of(r) for _, r in x.iterrows()]
    x["ok"] = [not live.halftime_why(r) for _, r in x.iterrows()]
    pb.append(x.assign(night=f"2026-12-{d - 1:02d}", game=x.game.str.split(" \\(").str[0], won=x.over_won.astype(bool), ret=x.over_profit))
P = pd.concat(pb, ignore_index=True)
show("playbook overs (team within 5)", P[P.ok])
show("down 6+", down)
show("every over, team up 6+, no filter", P[(P.team_lead > 5) & P.over.notna()])
show("every over, team within 5, no filter", P[P.team_lead.abs() <= 5])

print("\n== 5. the coded live stake, weight", staking.model_weight(live=True), "bankroll", staking.BANKROLL)
s = [staking.single(m_, o, other=u, side="over", live=True) for m_, o, u in zip(up.model_over, up.over, up.under)]
print("up 6+: lines with a stake:", sum(x["stake"] > 0 for x in s), "of", len(s), "| shrunk edge: mean", round(np.mean([x["edge"] for x in s]), 4),
      "max", max(x["edge"] for x in s))
for w in (0.10, 0.20, 0.30, 0.50):
    k = [round(min(staking.KELLY * staking.kelly_fraction(w * m_ + (1 - w) * staking.fair_prob(o, u), o), staking.CAP_LIVE) * staking.BANKROLL)
         for m_, o, u in zip(up.model_over, up.over, up.under)]
    print(f"  weight {w:.2f}: {sum(x > 0 for x in k)} staked, ${sum(k)} in all, P/L ${sum(a * b for a, b in zip(k, up.ret)):+.0f}")
print("  flat $5 (the 1% cap) on every line:", f"${5 * up.ret.sum():+.0f}")
k_all = [staking.single(m_, o, other=u, side="over", live=True)["stake"] for m_, o, u in zip(P[P.ok].model_over, P[P.ok].over, P[P.ok].under)]
print("playbook overs, Dec 20-31: staked", sum(x > 0 for x in k_all), "of", len(k_all))
dk = np.array([implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(up.over, up.under)])
mo, y = up.model_over.to_numpy(), up.won.to_numpy().astype(float)
g = np.arange(0, 1.001, 0.05)
print("best weight on the model for these lines alone:", round(g[np.argmin([((w * mo + (1 - w) * dk - y) ** 2).mean() for w in g])], 2),
      f"| model said {mo.mean():.1%}, DK {dk.mean():.1%}, hit {y.mean():.1%}")
up.drop(columns=[c for c in up.columns if c not in C]).to_csv("history/analysis/review-2027-01-01/score_filter_up6.csv", index=False)

print("\n== 6. the proposal: up 6-14 as a WARN, up 15+ still BLOCKed")
for lab, x in [("new lines, up 6-14", up[up.team_lead < 15]), ("  after the bar was set", up[(up.team_lead < 15) & (up.night >= "2026-12-26")]),
               ("build + new, up 6-14", pd.concat([h[(h.team_lead > 5) & (h.team_lead < 15)], up[up.team_lead < 15]])),
               ("build sample alone, up 6-14", h[(h.team_lead > 5) & (h.team_lead < 15)]), ("build sample alone, up 15+", h[h.team_lead >= 15]),
               ("everything graded, up 6-14", allup[allup.team_lead < 15])]:
    show(lab, x)
z = up[up.team_lead < 15]
print("up 6-14, by night:", {k[5:]: f"{int(v.won.sum())}-{int((~v.won).sum())} {v.ret.sum():+.2f}" for k, v in z.groupby("night")})
print("up 6-14 by stat:", {k: f"{int(v.won.sum())}-{int((~v.won).sum())} {v.ret.sum():+.2f}" for k, v in z.groupby("stat")})
F = P[P.over.notna()]
a, b = F[F.team_lead > 5], F[F.team_lead.abs() <= 5]
gn = F.assign(up=F.team_lead > 5, close=F.team_lead.abs() <= 5)
K = gn.groupby(["night", "game"]).apply(lambda x: pd.Series([x.ret[x.up].sum(), x.up.sum(), x.ret[x.close].sum(), x.close.sum()]), include_groups=False).to_numpy()
i = rng.integers(0, len(K), (20000, len(K)))
d = K[i, 0].sum(1) / K[i, 1].sum(1) - K[i, 2].sum(1) / np.maximum(K[i, 3].sum(1), 1)
print(f"all overs, up 6+ minus within 5: {a.ret.mean() - b.ret.mean():+.1%} (95% by game {np.percentile(d, 2.5):+.1%} to {np.percentile(d, 97.5):+.1%})")
g2 = F[(F.team_lead > 5) & (F.team_lead < 15)]
show("every over, up 6-14, no filter", g2)
show("every over, up 15+, no filter", F[F.team_lead >= 15])
