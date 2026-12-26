"""Dec 26 review: "Is there an edge?" Every graded logged pick in history/prop_picks.csv (W/L; VOIDs out), 1 unit at the
logged price (the `profit` column). For each bucket: record, units, ROI, the break-even hit rate from the prices, and
95% intervals on the ROI two ways: a bootstrap by pick and a bootstrap by night (picks on one night share news, pace
and line moves, so the night is the honest unit). "Vig drag" is the ROI a bettor with no edge expects at these prices:
the mean of (no-vig probability x payout - 1), with the no-vig probability approximated as the implied probability /
1.0476 (a -110 / -110 market), so about -4.5%.
Also: how many picks it would take to tell a +3% edge from zero, and the gate's counterfactual BLOCK records with the
same intervals (NBA pregame Dec 6-25 from blocked_alltime_nba.csv; NFL Dec 19-25 is reported from gate_sides.py).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/edge.py"""
import numpy as np
import pandas as pd
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-26"
rng = np.random.default_rng(1226)
B = 20000
p = pd.read_csv("history/prop_picks.csv")
g = p[p.result.isin(["W", "L"])].copy()
g["imp"] = g.price.map(implied_prob)
# payout per unit if it wins, from the price (the same for W and L rows)
g["pay"] = np.where(g.price > 0, g.price / 100, 100 / -g.price)
g["drag"] = (g.imp / 1.0476) * (1 + g.pay) - 1
g["d"] = pd.to_datetime(g.date)
print(f"graded logged picks: {len(g)}, {int((g.result == 'W').sum())}-{int((g.result == 'L').sum())}, "
      f"{g.profit.sum():+.2f}u, ROI {g.profit.mean():+.2%}; dates {g.date.min()} to {g.date.max()}")


def boot(x, groups=None):
    x = np.asarray(x, float)
    if groups is None:
        idx = rng.integers(0, len(x), (B, len(x)))
        return np.percentile(x[idx].mean(1), [2.5, 97.5])
    s = pd.Series(x).groupby(np.asarray(groups))
    sums, cnts = s.sum().values, s.size().values
    idx = rng.integers(0, len(sums), (B, len(sums)))
    return np.percentile(sums[idx].sum(1) / cnts[idx].sum(1), [2.5, 97.5])


def show(lab, x):
    n, w = len(x), int((x.result == "W").sum())
    roi = x.profit.mean()
    a, b = boot(x.profit)
    c, d = boot(x.profit.values, x.date.values)
    se = x.profit.std(ddof=1) / np.sqrt(n)
    vs0 = "below 0" if d < 0 else ("above 0" if c > 0 else "not distinguishable from 0")
    drag = x.drag.mean()
    vsd = "below the vig drag" if d < drag else ("above the vig drag" if c > drag else "not distinguishable from the vig drag")
    print(f"{lab}: n {n} ({x.date.nunique()} nights), {w}-{n - w}, {x.profit.sum():+.2f}u, ROI {roi:+.1%}; hit {w / n:.1%} "
          f"vs break-even {x.imp.mean():.1%}; 95% by pick {a:+.1%} to {b:+.1%}, by night {c:+.1%} to {d:+.1%} "
          f"(normal SE {se:.1%}); vig drag {drag:+.1%} -> {vs0}; {vsd}")
    return dict(bucket=lab, n=n, nights=x.date.nunique(), W=w, L=n - w, units=round(x.profit.sum(), 2),
                roi=round(roi, 4), lo_pick=round(a, 4), hi_pick=round(b, 4), lo_night=round(c, 4), hi_night=round(d, 4),
                drag=round(drag, 4))


rows = [show("ALL", g)]
print("\nthe buckets named this morning:")
rows.append(show("live (NBA + NFL)", g[g.kind == "live"]))
rows.append(show("  live NBA", g[(g.kind == "live") & (g.sport == "nba")]))
rows.append(show("  live NBA, halftime era (Dec 10 on)", g[(g.kind == "live") & (g.sport == "nba") & (g.date >= "2026-12-10")]))
rows.append(show("  live NFL", g[(g.kind == "live") & (g.sport == "nfl")]))
rows.append(show("unders (kind 'under', NBA + NFL)", g[g.kind == "under"]))
rows.append(show("  every under-side pick", g[g.side == "under"]))
rows.append(show("NFL (all kinds)", g[g.sport == "nfl"]))
rows.append(show("kind 'pregame' (NBA + NFL)", g[g.kind == "pregame"]))
rows.append(show("  kind 'pregame', NBA only", g[(g.kind == "pregame") & (g.sport == "nba")]))
rows.append(show("NBA pregame, every kind (card, pregame, single, under)", g[(g.sport == "nba") & (g.kind != "live")]))
rows.append(show("placed=True (the user's bets that were logged)", g[g.placed == True]))  # noqa: E712
print("\nby week (Mon-Sun):")
for wk, x in g.groupby(g.d.dt.to_period("W-SUN")):
    print(f"  {wk}: n {len(x)}, {x.profit.sum():+.2f}u, ROI {x.profit.mean():+.1%}")
print("\nby kind and sport:")
for (k, s), x in g.groupby(["kind", "sport"]):
    print(f"  {k} {s}: n {len(x)}, {x.profit.sum():+.2f}u, ROI {x.profit.mean():+.1%}")
pd.DataFrame(rows).to_csv(f"{A}/edge_buckets.csv", index=False)

sd = g.profit.std(ddof=1)
for edge in (0.03, 0.05):
    n0 = (1.96 * sd / edge) ** 2
    n1 = (1.96 * sd / (edge + 0.045)) ** 2
    print(f"\npicks needed for a 95% interval of half-width {edge:.0%} (to tell a +{edge:.0%} edge from 0): {n0:,.0f}; "
          f"to tell it from the -4.5% vig drag: {n1:,.0f} (SD per pick {sd:.2f})")

# the gate's counterfactual BLOCK record (NBA pregame, Dec 6-25)
R = pd.read_csv(f"{A}/blocked_alltime_nba.csv")
b = R[(R.verdict == "BLOCK") & R.price.notna()].copy()
c, d = boot(b.profit.values, b.date.values)
print(f"\nNBA pregame BLOCK sides, Dec 6-25: {len(b)} priced, {int(b.won.sum())}-{int((~b.won.astype(bool)).sum())}, "
      f"{b.profit.sum():+.2f}u, ROI {b.profit.mean():+.1%}; 95% by night {c:+.1%} to {d:+.1%} ({b.date.nunique()} nights)")
nl = b[~b.logged.astype(bool)]
c, d = boot(nl.profit.values, nl.date.values)
print(f"  of which never logged as a pick: {len(nl)}, {nl.profit.sum():+.2f}u, ROI {nl.profit.mean():+.1%}; "
      f"95% by night {c:+.1%} to {d:+.1%}")
