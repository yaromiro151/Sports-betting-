"""How much of the NBA halftime model's edge over DK's no-vig is real? Fit y - dk = k (model - dk), all non-stale
overs with both DK prices, one row per line, Nov 25 - Dec 14; and on the "props anyway" lines (fail only the lead
filter, 10% edge). Bootstrap by night. Run grade_dec14.py and anyway_reprice.py first. Run from the repo root."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV  # noqa: E402
from sportsedge.pricing import implied_prob  # noqa: E402
src = open(Path(__file__).resolve().parent / "anyway_reprice.py").read()
exec(src.split("from grade_dec14 import reprice")[1].split("L = pd.concat")[0])
cols = ["night", "player", "stat", "line", "over", "under", "need", "exp_left", "model_over", "edge_over", "stale",
        "team_lead", "over_win", "ret_over"]
L = pd.concat([X[cols] for X in (A, B, C, D, E)], ignore_index=True)
L = L[(L.stale != True) & L.under.notna() & L.over_win.notna()].drop_duplicates(["night", "player", "stat", "line"],
                                                                                  keep="last")
io = np.array([implied_prob(x) for x in L.over]); iu = np.array([implied_prob(x) for x in L.under])
L["dk"] = io / (io + iu)
L["anyway"] = [bool(w) and all(x.startswith(("team up", "team down")) for x in w)
               for w in (LV.halftime_why(r, LV.LIVE_MIN_EDGE) for _, r in L.iterrows())]
rng = np.random.default_rng(7)


def fit(H, lab):
    x = (H.model_over - H.dk).values; y = (H.over_win - H.dk).values
    k = (x * y).sum() / (x * x).sum()
    nights = H.night.unique(); idx = {n: np.where(H.night.values == n)[0] for n in nights}
    ks = []
    for _ in range(2000):
        s = np.concatenate([idx[n] for n in rng.choice(nights, len(nights))])
        ks.append((x[s] * y[s]).sum() / (x[s] * x[s]).sum())
    b = lambda p: float(((p - H.over_win) ** 2).mean())
    print(f"{lab}: n={len(H)} nights={len(nights)} model {H.model_over.mean():.3f} DK {H.dk.mean():.3f} hit "
          f"{H.over_win.mean():.3f} | Brier model {b(H.model_over):.4f} DK {b(H.dk):.4f} | k={k:.2f} "
          f"(90% {np.percentile(ks, 5):.2f}-{np.percentile(ks, 95):.2f}) | roi {H.ret_over.mean():+.1%}")


fit(L, "all halftime overs")
fit(L[L.edge_over >= 0.10], "10%+ edge overs")
fit(L[L.anyway], "props anyway (lead-only, 10%)")
fit(L[L.anyway & (L.night < "2026-12-14")], "props anyway before Dec 14")
fit(L[L.anyway & (L.night == "2026-12-14")], "props anyway Dec 14")
A_ = L[L.anyway]
A_ = A_.assign(real=0.2 * A_.model_over + 0.8 * A_.dk)
print(f"anyway lines at the 0.2 weight: 'realistic' {A_.real.mean():.3f}, hit {A_.over_win.mean():.3f}")
for lab, m in [("up 6+", A_.team_lead >= 6), ("down 6+", A_.team_lead <= -6)]:
    g = A_[m]; print(f"  {lab}: n={len(g)} hit {g.over_win.mean():.1%} roi {g.ret_over.mean():+.1%} DK {g.dk.mean():.1%}")
