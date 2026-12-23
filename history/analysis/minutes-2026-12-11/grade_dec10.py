"""Grade every Dec 10 halftime snapshot with the halftime playbook."""
import glob, re
import numpy as np, pandas as pd
from sportsedge import props as P, live as LV
from sportsedge.props import _norm
from sportsedge.pricing import implied_prob, decimal
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 40)
SP = "/tmp/claude-0/-home-user-Sports-betting-/9c2d0255-0817-5d35-b8bd-1b31612e6e7d/scratchpad"
box = P.load_boxscores(2027); box["_n"] = box.player.map(_norm)
tb = box[box.game_date == "2026-12-10"].set_index(["_n", "team"])
files = sorted(glob.glob("data/nba_live_2026-12-10_*.csv"))
out = []
for f in files:
    d = pd.read_csv(f)
    pb = LV.halftime_playbook(d)
    pb["file"] = f.split("nba_live_2026-12-10_")[1].replace(".csv", "")
    out.append(pb)
L = pd.concat(out, ignore_index=True)
L["matchup"] = L.game.str.extract(r"^(\S+ @ \S+)")[0]
L["clock"] = L.game.str.extract(r"\((.*?),")[0]
L["pn"] = L.player.map(_norm)
fin, fmin, st = [], [], []
for r in L.itertuples():
    try:
        b = tb.loc[(r.pn, r.team)]
        if isinstance(b, pd.DataFrame): b = b.iloc[0]
        fin.append(b[r.stat]); fmin.append(b["min"]); st.append(b["starter"])
    except KeyError:
        fin.append(np.nan); fmin.append(np.nan); st.append(np.nan)
L["final"], L["final_min"], L["starter_box"] = fin, fmin, st
print("unmatched:", L[L.final.isna()][["file", "player", "team"]].drop_duplicates().to_string())
L = L.dropna(subset=["final"])
L["over_win"] = (L.final > L.line).astype(int)
L["push"] = (L.final == L.line).astype(int)
L["ret_over"] = np.where(L.over_win == 1, [decimal(p) - 1 for p in L.over], -1.0)
L["imp_over"] = [implied_prob(p) for p in L.over]
L["imp_under"] = [implied_prob(p) if pd.notna(p) else np.nan for p in L.under]
L["fair_over"] = L.imp_over / (L.imp_over + L.imp_under)
L.to_csv(f"{SP}/dec10_graded.csv", index=False)
print("lines per snapshot:", L.groupby("file").size().to_dict())
print("playbook passes per snapshot:", L[L.ht_ok].groupby("file").size().to_dict())
