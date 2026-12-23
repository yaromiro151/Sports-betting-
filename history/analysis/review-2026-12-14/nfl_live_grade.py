"""Grade every line on every saved NFL live snapshot (data/nfl_live_<date>_<tag>.csv) against the final box
(nflprops.load: nflverse weeks with snap-count zero games, plus ESPN for weeks nflverse hasn't posted), and compare
the live model with DK's no-vig price. Also grades the 20 logged Dec 13 live picks against their snapshot rows.
Run from the repo root: python history/analysis/review-2026-12-14/nfl_live_grade.py
Writes history/analysis/review-2026-12-14/nfl_live_graded.csv"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from sportsedge import nflprops, store
from sportsedge.pricing import implied_prob
from sportsedge.props import _norm

COL = {"rec": "rec", "rec_yds": "rec_yds", "rush_yds": "rush_yds", "rush_att": "carries", "pass_att": "attempts",
       "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds", "pass_int": "ints",
       "anytime_td": "tds"}
OUT = Path("history/analysis/review-2026-12-14")
w = nflprops.load(2026)
w["_n"] = w.player.map(_norm)
games = store.load_games("nfl")
games = games[games.season == 2026]
wk_of = dict(zip(games.game_date, games.game_id.str.split("_").str[1].astype(int)))
TNF_DATES = {"2026-12-03": 13, "2026-12-10": 14}

rows = []
for f in sorted(Path("data").glob("nfl_live_2026-*.csv")):
    date, tag = f.stem.split("_")[2], f.stem.split("_")[3]
    week = wk_of.get(date, TNF_DATES.get(date))
    d = pd.read_csv(f)
    d = d[d.stat.isin(COL)]
    fin = w[w.week == week]
    look = {(n, t): r for n, t, r in zip(fin._n, fin.team, fin.itertuples(index=False))}
    byname = {}
    for n, r in zip(fin._n, fin.itertuples(index=False)):
        byname.setdefault(n, []).append(r)
    for r in d.itertuples(index=False):
        n = _norm(r.player)
        team = {"LAR": "LA", "WSH": "WAS"}.get(r.team, r.team)
        x = look.get((n, team)) or (byname[n][0] if len(byname.get(n, [])) == 1 else None)
        final = np.nan if x is None else float(getattr(x, COL[r.stat]))
        rows.append(dict(date=date, tag=tag, phase="Q1" if "Q1" in tag else "half", game=getattr(r, "game", ""),
                         team=team, player=r.player, stat=r.stat, line=r.line, over=r.over, under=r.under,
                         now=r.now, need=r.need, exp_left=r.exp_left, model_over=r.model_over, stale=r.stale,
                         final=final, margin=getattr(r, "margin", np.nan)))
G = pd.DataFrame(rows)
G = G[G.final.notna()].copy()
G["y"] = (G.final > G.line).astype(int)
two = G.over.notna() & G.under.notna()
G["dk_over"] = np.nan
G.loc[two, "dk_over"] = [implied_prob(o) / (implied_prob(o) + implied_prob(u)) for o, u in zip(G.over[two], G.under[two])]
G["edge_over"] = G.model_over - G.over.map(implied_prob)
G["edge_under"] = (1 - G.model_over) - G.under.map(lambda u: implied_prob(u) if pd.notna(u) else np.nan)
G.to_csv(OUT / "nfl_live_graded.csv", index=False)

def profit(price, won):
    price = float(price)
    return (price / 100 if price > 0 else 100 / -price) if won else -1.0

# one snapshot per game window: the last one taken (half4b over half4, halfsnf3 over halfsnf/halfsnf2)
SUPERSEDED = {"half4", "halfsnf", "halfsnf2"}     # re-takes of the same games minutes later (half4b, halfsnf3 kept)
H = G[(G.phase == "half") & G.dk_over.notna() & (G.stat != "anytime_td") & ~G.tag.isin(SUPERSEDED)]
print("halftime lines with both DK prices (one snapshot per window, no ATD):", len(H))
for lab, s in [("all", H), ("not stale", H[~H.stale.astype(bool)])]:
    print(f"\n== {lab}: n={len(s)}  Brier model {((s.model_over - s.y) ** 2).mean():.4f}  DK {((s.dk_over - s.y) ** 2).mean():.4f}"
          f"  | mean model {s.model_over.mean():.3f} DK {s.dk_over.mean():.3f} actual {s.y.mean():.3f}")
    print(s.groupby("date").apply(lambda g: pd.Series({"n": len(g), "brier_model": ((g.model_over - g.y) ** 2).mean(),
          "brier_dk": ((g.dk_over - g.y) ** 2).mean(), "model": g.model_over.mean(), "dk": g.dk_over.mean(),
          "hit": g.y.mean()}), include_groups=False).round(4).to_string())

S = H[~H.stale.astype(bool)].copy()
print("\n== Calibration of the side the model likes, by its edge vs DK's vigged price (not stale)")
S["side"] = np.where(S.edge_over >= S.edge_under.fillna(-9), "over", "under")
S["edge"] = np.where(S.side == "over", S.edge_over, S.edge_under)
S["p_model"] = np.where(S.side == "over", S.model_over, 1 - S.model_over)
S["p_dk"] = np.where(S.side == "over", S.dk_over, 1 - S.dk_over)
S["won"] = np.where(S.side == "over", S.y == 1, S.y == 0)
S["price"] = np.where(S.side == "over", S.over, S.under)
S["u"] = [profit(p, wn) for p, wn in zip(S.price, S.won)]
S["b"] = pd.cut(S.edge, [-1, 0, 0.05, 0.10, 0.15, 0.25, 1], labels=["<0", "0-5%", "5-10%", "10-15%", "15-25%", "25%+"])
f = lambda g: pd.Series({"n": len(g), "model": g.p_model.mean(), "dk": g.p_dk.mean(), "hit": g.won.mean(),
                         "roi": g.u.mean()})
print(S.groupby("b", observed=True).apply(f, include_groups=False).round(3).to_string())
print("\n10%+ edge, by side"); print(S[S.edge >= 0.10].groupby("side").apply(f, include_groups=False).round(3).to_string())
print("\n10%+ edge, by date"); print(S[S.edge >= 0.10].groupby("date").apply(f, include_groups=False).round(3).to_string())
print("\n10%+ edge, by stat"); print(S[S.edge >= 0.10].groupby("stat").apply(f, include_groups=False).round(3).to_string())
S["vol"] = S.stat.isin(["rec", "rush_att", "pass_att", "pass_cmp"])
print("\n10%+ edge, volume vs yards/TD stats"); print(S[S.edge >= 0.10].groupby("vol").apply(f, include_groups=False).round(3).to_string())
# rest of game vs the model's projection
S["left_actual"] = S.final - S.now
print("\nrest-of-game actual / projected, by stat (not stale, exp_left > 0)")
r = S[S.exp_left > 0].drop_duplicates(["date", "player", "stat"])
print(r.groupby("stat").apply(lambda g: pd.Series({"n": len(g), "ratio": g.left_actual.sum() / g.exp_left.sum()}),
      include_groups=False).round(3).to_string())
print("by date:", r.groupby("date").apply(lambda g: round(g.left_actual.sum() / g.exp_left.sum(), 3), include_groups=False).to_dict())
S.to_csv(OUT / "nfl_live_sides.csv", index=False)
