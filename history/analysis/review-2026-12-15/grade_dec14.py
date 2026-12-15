"""Dec 14: grade all twelve late-2nd-quarter NBA snapshots against the final box, and re-price every line at the
player's season rate and at his last-10 rate (tonight's first-half rate given weight 0), the auditor's Dec 14 re-price.

Run from the repo root:  python history/analysis/review-2026-12-15/grade_dec14.py
Writes history/analysis/review-2026-12-15/dec14_graded.csv
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from sportsedge import live as LV, props as P                     # noqa: E402
from sportsedge.pricing import implied_prob, decimal               # noqa: E402

OUT = Path(__file__).resolve().parent
NIGHT = "2026-12-14"
TAGS = ["tor", "orl", "det", "bos", "dal", "mem", "chi", "hou", "phx", "utah", "lal", "lal2"]
CLK = re.compile(r"\((?:(\d+):(\d+)|([\d.]+)) - 2nd")

BOX = P.load_boxscores(2027)
BOX["_n"] = BOX.player.map(P._norm)


def rates(night: str) -> pd.DataFrame:
    """Per player and stat: the season rate and the last-10 rate per minute, from games before `night`."""
    b = BOX[BOX.game_date < night].sort_values("game_date")
    rows = []
    for n, g in b.groupby("_n"):
        l10 = g.tail(10)
        for s in ("pts", "reb", "ast", "3pm"):
            rows.append(dict(_n=n, stat=s,
                             season_rate=g[s].sum() / g["min"].sum() if g["min"].sum() > 0 else np.nan,
                             l10_rate=l10[s].sum() / l10["min"].sum() if l10["min"].sum() > 0 else np.nan))
    return pd.DataFrame(rows)


def p_over(exp_left, need, stat):
    if need <= 0:
        return 1.0
    if not exp_left or exp_left <= 0 or pd.isna(exp_left):
        return 0.0
    rr = 1 / (P.DISPERSION[stat] * 2.0)
    return float(nbinom.sf(need - 1, rr, rr / (rr + exp_left)))


def reprice(L: pd.DataFrame, night_col: str = "night") -> pd.DataFrame:
    """Adds season/l10 re-priced exp_left, p and edge. The ratio keeps whatever minutes, calibration and hot-assist cut
    the snapshot used; only the per-minute rate changes."""
    L = L.copy()
    L["_n"] = L.player.map(P._norm)
    parts = []
    for night, g in L.groupby(night_col):
        parts.append(g.merge(rates(night), on=["_n", "stat"], how="left"))
    L = pd.concat(parts, ignore_index=True)
    w = L.mins / (L.mins + np.where(L.stat.isin(["pts", "3pm"]), 60.0, 40.0))
    tonight = np.where(L.mins > 0, L.now / L.mins.where(L.mins > 0, 1), L.season_rate)
    L["blend_rate"] = w * tonight + (1 - w) * L.season_rate
    for k in ("season", "l10"):
        ratio = (L[f"{k}_rate"] / L.blend_rate).where(L.blend_rate > 0, 1.0)
        L[f"exp_{k}"] = L.exp_left * ratio
        L[f"p_{k}"] = [p_over(e, n, s) for e, n, s in zip(L[f"exp_{k}"], L.need, L.stat)]
        L[f"edge_{k}"] = L[f"p_{k}"] - [implied_prob(x) for x in L.over]
    L["p_check"] = [p_over(e, n, s) for e, n, s in zip(L.exp_left, L.need, L.stat)]
    L["edge_min_base"] = L[["edge_season", "edge_l10"]].min(axis=1)
    L["edge_max_base"] = L[["edge_season", "edge_l10"]].max(axis=1)
    return L


def load_night() -> pd.DataFrame:
    tonight = BOX[BOX.game_date == NIGHT].set_index("_n")
    frames = []
    for t in TAGS:
        d = pd.read_csv(ROOT / f"data/nba_live_{NIGHT}_{t}.csv")
        m = CLK.search(d.game.iloc[0])
        left = int(m.group(1)) + int(m.group(2)) / 60 if m.group(1) else float(m.group(3)) / 60
        d["played"] = 24 - left
        d["snap"] = t
        pb = LV.halftime_playbook(d)
        pb["snap"] = t
        pb["played"] = d.played.iloc[0]
        frames.append(pb)
    L = pd.concat(frames, ignore_index=True)
    L["pn"] = L.player.map(P._norm)
    L["final"] = [tonight.loc[n, s] if n in tonight.index else np.nan for n, s in zip(L.pn, L.stat)]
    L["final_min"] = [tonight.loc[n, "min"] if n in tonight.index else np.nan for n in L.pn]
    L = L[L.final.notna()].copy()
    L["over_win"] = (L.final > L.line).astype(int)
    L["under_win"] = (L.final < L.line).astype(int)
    L["ret_over"] = np.where(L.over_win == 1, [decimal(p) - 1 for p in L.over], -1.0)
    L["ret_under"] = np.where(L.under_win == 1, [decimal(p) - 1 if pd.notna(p) else np.nan for p in L.under], -1.0)
    L["imp_over"] = [implied_prob(p) for p in L.over]
    L["imp_under"] = [implied_prob(p) if pd.notna(p) else np.nan for p in L.under]
    L["fair_over"] = L.imp_over / (L.imp_over + L.imp_under)
    L["actual_left"] = L.final - L.now
    L["mins_actual_left"] = L.final_min - L.mins
    L["other_ok"] = [not [w for w in LV.halftime_why(r, LV.LIVE_MIN_EDGE) if not w.startswith(("team up", "team down"))]
                     for _, r in L.iterrows()]
    L["anyway"] = [bool(w) and all(x.startswith(("team up", "team down")) for x in w)
                   for w in (LV.halftime_why(r, LV.LIVE_MIN_EDGE) for _, r in L.iterrows())]
    L["night"] = NIGHT
    return reprice(L)


if __name__ == "__main__":
    L = load_night()
    L.to_csv(OUT / "dec14_graded.csv", index=False)
    print("lines", len(L), "non-stale", int((~L.stale).sum()), "p_check max abs diff",
          round(float((L.p_check - L.model_over).abs().max()), 3))
