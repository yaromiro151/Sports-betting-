"""How much of the NFL live model's edge over DK's no-vig is real? Fit y - dk = k (model - dk) on the halftime board
(not stale, both DK prices, no ATD, one snapshot per window), with a bootstrap by game for the interval.
k = 0.3 is what staking.single uses (0.3 model / 0.7 DK). Run after nfl_live_grade.py."""
import numpy as np, pandas as pd

G = pd.read_csv("history/analysis/review-2026-12-14/nfl_live_graded.csv")
SUP = {"half4", "halfsnf", "halfsnf2"}
H = G[(G.phase == "half") & G.dk_over.notna() & (G.stat != "anytime_td") & ~G.tag.isin(SUP) & ~G.stale].copy()
H["gid"] = H.date + "|" + H.game.fillna("").str.split(" \\(").str[0] + "|" + np.where(H.game.isna(), H.team, "")
H.loc[H.date.isin(["2026-12-03", "2026-12-10"]), "gid"] = H.date      # one game each
x = (H.model_over - H.dk_over).values; y = (H.y - H.dk_over).values
k = (x * y).sum() / (x * x).sum()
rng = np.random.default_rng(7)
gids = H.gid.unique(); idx = {g: np.where(H.gid.values == g)[0] for g in gids}
ks = []
for _ in range(2000):
    s = np.concatenate([idx[g] for g in rng.choice(gids, len(gids))])
    ks.append((x[s] * y[s]).sum() / (x[s] * x[s]).sum())
print(f"lines {len(H)}, games {len(gids)}: k = {k:.2f} (90% by game {np.percentile(ks, 5):.2f} to {np.percentile(ks, 95):.2f})")
for d, g in H.groupby("date"):
    xx = (g.model_over - g.dk_over).values; yy = (g.y - g.dk_over).values
    print(d, len(g), round((xx * yy).sum() / (xx * xx).sum(), 2))
for lab, keep in [("counts (rec, att, cmp, carries)", H.stat.isin(["rec", "rush_att", "pass_att", "pass_cmp"])),
                  ("yards", H.stat.isin(["rec_yds", "rush_yds", "pass_yds"]))]:
    g = H[keep]; xx = (g.model_over - g.dk_over).values; yy = (g.y - g.dk_over).values
    print(lab, len(g), round((xx * yy).sum() / (xx * xx).sum(), 2))
