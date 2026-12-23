"""Grade every saved NBA live snapshot line against final box scores."""
import glob, re, subprocess
import numpy as np, pandas as pd
from sportsedge import props as P
from sportsedge.props import _norm
from sportsedge.pricing import implied_prob, decimal

box = P.load_boxscores(2027)
box["_n"] = box.player.map(_norm)
files = sorted(glob.glob("data/nba_live_*.csv")) + ["data/live_afterq1.csv", "data/live_half_late.csv",
                                                      "data/live_mia_phi.csv", "data/live_sat_more.csv"]
rows = []
for f in files:
    d = pd.read_csv(f)
    if "game" not in d or "player" not in d: continue
    m = re.search(r"(\d{4}-\d{2}-\d{2})", f)
    if m:
        dates = [m.group(1)]
    else:
        dates = None   # matched by teams below
    if dates is None:
        mu = d.game.str.extract(r"^(\S+) @ (\S+)")
        dd = []
        for a, h in zip(mu[0], mu[1]):
            g = box[(box.team == h) & (box.opp == a) & (box.home == 1)] if "home" in box else box[(box.team == h) & (box.opp == a)]
            dd.append(sorted(g.game_date.unique())[-1:] if len(g) else [])
        d["cand_dates"] = dd
    else:
        d["cand_dates"] = [dates] * len(d)
    d["file"] = f
    rows.append(d)
L = pd.concat(rows, ignore_index=True)
L = L[L.stat.isin(["pts", "reb", "ast", "3pm"])].copy()
if "stale" in L: L = L[L.stale.fillna(False) != True]

def parse(g):
    s = re.search(r"\((.*)\)", g).group(1)
    sc = re.search(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\s*$", s)
    a, h = (float(sc.group(1)), float(sc.group(2))) if sc else (np.nan, np.nan)
    if "Halftime" in s: ph = "half"
    elif "1st" in s: ph = "q1"
    elif "2nd" in s: ph = "q2"
    elif "3rd" in s: ph = "q3"
    elif "4th" in s: ph = "q4"
    else: ph = "other"
    return ph, a, h
L[["phase", "away_pts", "home_pts"]] = L.game.apply(lambda g: pd.Series(parse(g)))
L["matchup"] = L.game.str.extract(r"^(\S+ @ \S+)")[0]
L["away"] = L.matchup.str.split(" @ ").str[0]; L["home"] = L.matchup.str.split(" @ ").str[1]
L["pn"] = L.player.map(_norm)
finals, gdate, starter, fmins = [], [], [], []
for r in L.itertuples():
    b = box[(box._n == r.pn) & (box.game_date.isin(r.cand_dates)) & (box.team == r.team)]
    if b.empty:
        b = box[(box._n == r.pn) & (box.game_date.isin(r.cand_dates))]
    if b.empty: finals.append(np.nan); gdate.append(None); starter.append(np.nan); fmins.append(np.nan); continue
    b = b.iloc[-1]; finals.append(b[r.stat]); gdate.append(b.game_date); starter.append(b.starter); fmins.append(b["min"])
L["final"], L["date"], L["starter_box"], L["final_min"] = finals, gdate, starter, fmins
L = L.dropna(subset=["final"])
L = L.drop_duplicates(["date", "player", "stat", "line", "phase"])
L["lead"] = np.where(L.team == L.home, L.home_pts - L.away_pts, L.away_pts - L.home_pts)  # team's lead at snapshot
L["over_win"] = (L.final > L.line).astype(int)
L["under_win"] = (L.final < L.line).astype(int)
def ret(win, price):
    return np.where(win == 1, [decimal(p) - 1 if pd.notna(p) else np.nan for p in price], -1.0)
L["ret_over"] = ret(L.over_win, L.over)
L["ret_under"] = np.where(L.under.notna(), ret(L.under_win, L.under.fillna(-110)), np.nan)
L["imp_over"] = [implied_prob(p) for p in L.over]
L["imp_under"] = [implied_prob(p) if pd.notna(p) else np.nan for p in L.under]
L["fair_over"] = np.where(L.under.notna(), L.imp_over / (L.imp_over + L.imp_under), np.nan)
L.drop(columns=["cand_dates"]).to_csv("/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad/live_graded.csv", index=False)
print(len(L), L.phase.value_counts().to_dict(), L.date.value_counts().sort_index().to_dict())
