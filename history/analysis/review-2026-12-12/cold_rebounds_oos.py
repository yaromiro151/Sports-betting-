"""MISTAKES #32 check, out of sample: after a cold rebounding run (last 5 at most 0.7x the season, season 2+ reb,
10+ games), how did the next game compare with the model's rebounds base (0.6 season + 0.4 last 5)?
In sample (2026-27, the audit's numbers): 1.17x on 212 player-games, 0.99x for all. Out of sample: 2025-26.
Also: how often did the player go UNDER the rung nearest the model base (the under bet the WARN is about)?
Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import nbinom
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import props as P  # noqa: E402


def rows(box):
    box = box[box["min"] > 0].sort_values("game_date")
    out = []
    for pid, g in box.groupby("pid"):
        r, m = g.reb.to_numpy(float), g["min"].to_numpy(float)
        for i in range(10, len(g)):
            s, l5 = r[:i].mean(), r[i - 5:i].mean()
            ms, ml5 = m[:i].mean(), m[i - 5:i].mean()
            out.append((pid, s, l5, 0.6 * s + 0.4 * l5, r[i], ms, ml5, m[i]))
    return pd.DataFrame(out, columns=["pid", "season", "l5", "base", "actual", "min_s", "min_l5", "min_next"])


def p_under(mu, line):
    k = P.DISPERSION["reb"]; rr = 1 / k
    return float(nbinom.cdf(int(np.floor(line)), rr, rr / (rr + mu)))


for season in (2026, 2027):
    D = rows(P.load_boxscores(season))
    D = D[D.season >= 2]
    cold = D[D.l5 <= 0.7 * D.season]
    steady = cold[(cold.min_l5 / cold.min_s).between(0.9, 1.1)]
    print(f"\n== season {season}: all {len(D)} ratio {D.actual.sum() / D.base.sum():.3f}; cold {len(cold)} ratio "
          f"{cold.actual.sum() / cold.base.sum():.3f} (vs season avg {cold.actual.sum() / cold.season.sum():.3f}); "
          f"steady minutes {len(steady)} ratio {steady.actual.sum() / steady.base.sum():.3f}")
    for lo, hi in [(0.6, 0.7), (0, 0.6)]:
        c = cold[(cold.l5 / cold.season > lo) & (cold.l5 / cold.season <= hi)]
        print(f"   l5/season in ({lo}, {hi}]: n={len(c)} ratio {c.actual.sum() / c.base.sum():.3f}")
    # The under bet: line at the half-rung just above the model base (where the model would show an under edge),
    # model P(under) vs how often it happened
    for lab, X in [("cold", cold), ("not cold", D[D.l5 > 0.7 * D.season])]:
        line = np.floor(X.base) + 0.5
        pm = np.array([p_under(mu, ln) for mu, ln in zip(X.base, line)])
        hit = (X.actual < line).to_numpy()
        print(f"   {lab}: under at floor(base)+0.5, n={len(X)}, model said {pm.mean():.3f}, happened {hit.mean():.3f}")


def rows_dated(box):
    box = box[box["min"] > 0].sort_values("game_date")
    out = []
    for pid, g in box.groupby("pid"):
        r, m, dts = g.reb.to_numpy(float), g["min"].to_numpy(float), g.game_date.to_numpy()
        for i in range(10, len(g)):
            s, l5 = r[:i].mean(), r[i - 5:i].mean()
            out.append((dts[i], s, l5, 0.6 * s + 0.4 * l5, r[i], m[:i].mean(), m[i - 5:i].mean()))
    return pd.DataFrame(out, columns=["date", "season", "l5", "base", "actual", "min_s", "min_l5"])


D = rows_dated(P.load_boxscores(2026))
D = D[D.season >= 2]
for lab, m in [("2025-26 regular season (to Apr 12)", D.date <= "2026-04-12"),
               ("2025-26 Oct-Dec (same window as 2026-27)", D.date <= "2025-12-31"),
               ("2025-26 Jan-Apr 12", (D.date > "2025-12-31") & (D.date <= "2026-04-12"))]:
    X = D[m]; c = X[X.l5 <= 0.7 * X.season]
    st = c[(c.min_l5 / c.min_s).between(0.9, 1.1)]
    line = np.floor(c.base) + 0.5
    pm = np.array([p_under(mu, ln) for mu, ln in zip(c.base, line)])
    print(f"{lab}: all {len(X)} {X.actual.sum() / X.base.sum():.3f}; cold {len(c)} {c.actual.sum() / c.base.sum():.3f};"
          f" steady {len(st)} {st.actual.sum() / st.base.sum():.3f}; cold under: model {pm.mean():.3f} happened "
          f"{(c.actual < line).mean():.3f}")
