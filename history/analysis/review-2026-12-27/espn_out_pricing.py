"""Dec 27 review: did the ESPN "Out" players who played on Dec 26 move a price or a side, and is there a better read of ESPN's
"Out"? The pricing's usage layer (usage.league_factors) treats every ESPN "Out" as out and boosts his teammates.
1. Dec 26 boards: the box through Dec 25 and the ESPN list saved in history/shadow_news.csv (16:49Z for the 11:47 board,
   17:31Z for -pretip and -pretip2) are re-priced as they were (checked against the saved mu / usage columns), then with
   the ESPN "Out" players dropped whose own ESPN note says questionable / probable / doubtful. Every prop whose mean, model
   side or coded stake (staking.single, $1+) changes is listed and graded.
2. Pooled Dec 15-26 (history/shadow_news_graded.csv, last snapshot before the tip): ESPN "Out" split by that note, all
   players and 15+ minute ones (the only ones the usage layer counts).
3. Every NBA night with a news snapshot and a saved board (data/props_<date>.csv; the day's last snapshot): each prop
   whose mean changes when the soft-note Outs are dropped ("note") or the official report replaces ESPN's Out list
   ("official": playable there = not out, Out there = out), graded both ways. 95% ranges resample team-games.
4. Fresh absences (25+ minute regulars who played one of the team's last 2 games) among ESPN's Outs: how many played.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-27/espn_out_pricing.py"""
import re
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sportsedge import props, usage, staking
from sportsedge.pricing import implied_prob

warnings.filterwarnings("ignore")
A = "history/analysis/review-2026-12-27"
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
NOTE = r"questionable|probable|doubtful"
N = props._norm
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
log = pd.read_csv("history/shadow_news.csv")
log = log[log.source == "espn"]
names = usage.NBA_TEAM_NAMES


def espn_list(day, ts=None):
    d = log[log.day == day]
    if d.empty:
        return None
    ts = ts or d.ts_utc.max()
    d = d[d.ts_utc == ts]
    return pd.DataFrame(dict(team_name=d.team.map(names), player=d.player, status=d.status, note=d.reason.fillna("")))


def reprice(board, day, inj):
    h = box[box.game_date < day]
    prev = str((pd.Timestamp(day) - pd.Timedelta(days=1)).date())
    b2b = set(box[box.game_date == prev].team)
    teams = sorted(set(board.home) | set(board.away))
    uf = usage.league_factors(h, inj, teams, names)
    return props.price_board(board, h, props.team_defense(h), set(), b2b, set(), usage_factors=uf)


def stake(mp, price, other):
    if pd.isna(price) or pd.isna(other):
        return 0
    return staking.single(mp, price, other=other)["stake"]


def soft(inj):
    return inj[(inj.status == "Out") & inj.note.str.contains(NOTE, case=False)]


K = ["player", "stat", "line"]
fin = box.assign(k=box.player.map(N)).drop_duplicates(["game_date", "k"]).set_index(["game_date", "k"])


def final(day, player, stat):
    try:
        r = fin.loc[(day, N(player))]
    except KeyError:
        return np.nan
    return float(r[stat]) if r["min"] > 0 else np.nan


print("== 1. Dec 26 boards")
D = "2026-12-26"
for tag, ts in [("", "2026-12-26T16:49Z"), ("-pretip", "2026-12-26T17:31Z"), ("-pretip2", "2026-12-26T17:31Z")]:
    b = pd.read_csv(f"data/props_{D}{tag}.csv")
    saved = pd.read_csv(f"data/priced_{D}{tag}.csv")
    inj = espn_list(D, ts)
    s = soft(inj)
    h = box[box.game_date < D]
    m = h.groupby("player")["min"].mean()
    print(f"\nboard {tag or '11:47'}: 'Out' with a questionable-type note:",
          [(p, round(m.get(p, np.nan), 1)) for p in s.player])
    a = reprice(b, D, inj).drop_duplicates(K)
    c = reprice(b, D, inj.drop(s.index)).drop_duplicates(K)
    chk = a.merge(saved.drop_duplicates(K)[K + ["mu", "usage", "model_over"]], on=K, suffixes=("", "_saved"))
    print(f"  reproduction: {len(chk)} props, mean equal on {int((chk.mu - chk.mu_saved).abs().lt(0.051).sum())}, "
          f"usage equal on {int((chk.usage - chk.usage_saved).abs().lt(0.0015).sum())}")
    x = a.merge(c[K + ["mu", "usage", "model_over"]], on=K, suffixes=("", "_fix"))
    x = x[(x.usage - x.usage_fix).abs() > 1e-9].copy()
    for lab, mo in [("old", x.model_over), ("fix", x.model_over_fix)]:
        x[f"so_{lab}"] = [stake(p, o, u) for p, o, u in zip(mo, x.over, x.under)]
        x[f"su_{lab}"] = [stake(1 - p, u, o) for p, o, u in zip(mo, x.over, x.under)]
    x["final"] = [final(D, p, st) for p, st in zip(x.player, x.stat)]
    g = x[x.final.notna()]
    print(f"  props with a changed mean factor: {len(x)} ({x.player.nunique()} players, teams {sorted(x.team.unique())}); "
          f"max mean change {(x.mu - x.mu_fix).abs().max() if len(x) else 0:.1f}; staked sides before "
          f"{int((x.so_old > 0).sum() + (x.su_old > 0).sum())}, after {int((x.so_fix > 0).sum() + (x.su_fix > 0).sum())}")
    if len(g):
        print(f"  graded {len(g)}: abs error of the mean, as priced {(g.mu - g.final).abs().mean():.3f}, fixed "
              f"{(g.mu_fix - g.final).abs().mean():.3f}; sum of finals / means {g.final.sum() / g.mu.sum():.3f} -> "
              f"{g.final.sum() / g.mu_fix.sum():.3f}")
    ch = x[(x.so_old > 0) | (x.su_old > 0) | (x.so_fix > 0) | (x.su_fix > 0)]
    print(ch[["player", "team", "stat", "line", "over", "under", "mu", "mu_fix", "usage", "usage_fix", "model_over",
              "model_over_fix", "so_old", "so_fix", "su_old", "su_fix", "final"]].to_string(index=False))
    x.to_csv(f"{A}/espn_out_props{tag}.csv", index=False)

print("\n== 2. pooled ESPN Out by its own note")
g = pd.read_csv("history/shadow_news_graded.csv")
e = g[(g.source == "espn") & (g.status == "Out")].copy()
o = g[g.source == "official"].drop_duplicates(["day", "key"]).set_index(["day", "key"]).status
e["official"] = [o.get((d, k), "not listed") for d, k in zip(e.day, e.key)]
e["soft"] = e.reason.fillna("").str.contains(NOTE, case=False)
e["reg"] = e.l10_min >= usage.ROTATION_MIN
for lab, x in [("all", e), ("15+ min", e[e.reg])]:
    for s_, y in x.groupby("soft"):
        print(f"{lab}, note {'questionable/probable/doubtful' if s_ else 'out'}: played {int(y.played.sum())} of {len(y)}")
print("by official status (soft notes):")
print(e[e.soft].groupby("official").played.agg(["sum", "size"]).to_string())
print("by official status (note says out):")
print(e[~e.soft].groupby("official").played.agg(["sum", "size"]).to_string())

print("\n== 1b. where the re-price didn't match the saved -pretip2 usage")
b = pd.read_csv(f"data/props_{D}-pretip2.csv")
sv = pd.read_csv(f"data/priced_{D}-pretip2.csv").drop_duplicates(K)
a = reprice(b, D, espn_list(D)).drop_duplicates(K).merge(sv[K + ["mu", "usage"]], on=K, suffixes=("", "_saved"))
q = a[(a.usage - a.usage_saved).abs() > 0.0015]
print(q.groupby("team").agg(n=("player", "size"), usage=("usage", "mean"), saved=("usage_saved", "mean")).round(3).to_string())

print("\n== 3. three ways to read who is out, every night with both sources and a board (last snapshot of the day)")
allog = pd.read_csv("history/shadow_news.csv")
from sportsedge.newsfeed import name_key          # noqa: E402
rows = []
for day in sorted(set(allog[allog.source == "official"].day) & set(allog[allog.source == "espn"].day)):
    f = Path(f"data/props_{day}.csv")
    if not f.exists():
        continue
    board = pd.read_csv(f)
    inj = espn_list(day)
    of = allog[(allog.source == "official") & (allog.day == day)]
    of = of[of.ts_utc == of.ts_utc.max()].drop_duplicates("key").set_index("key").status
    k_ = inj.player.map(name_key)
    st_ = k_.map(of)
    b_inj = inj.drop(soft(inj).index)
    c_inj = inj.assign(status=np.where((inj.status == "Out") & st_.isin(["Available", "Probable", "Questionable"]),
                                       "Day-To-Day", np.where(st_.eq("Out"), "Out", inj.status)))
    miss = [k for k, v in of.items() if v == "Out" and k not in set(k_)]           # official Out, not on ESPN's list
    pl = box[box.game_date < day].assign(k=lambda x: x.player.map(name_key)).drop_duplicates("k", keep="last").set_index("k")
    add = pd.DataFrame([dict(team_name=names.get(pl.loc[k].team), player=pl.loc[k].player, status="Out", note="")
                        for k in miss if k in pl.index])
    c_inj = pd.concat([c_inj, add], ignore_index=True)
    p = {n: reprice(board, day, i).drop_duplicates(K) for n, i in [("espn", inj), ("note", b_inj), ("official", c_inj)]}
    m = p["espn"].merge(p["note"][K + ["mu", "usage", "model_over"]], on=K, suffixes=("", "_note")).merge(
        p["official"][K + ["mu", "usage", "model_over"]], on=K, suffixes=("", "_official"))
    m["final"] = [final(day, a_, s_) for a_, s_ in zip(m.player, m.stat)]
    rows.append(m.assign(day=day))
M = pd.concat(rows, ignore_index=True)
M = M[M.final.notna()].copy()
M["won"] = (M.final > M.line).astype(float)
CH = ((M.usage - M.usage_note).abs() > 1e-9) | ((M.usage - M.usage_official).abs() > 1e-9)
M[CH].drop(columns=["log"]).to_csv(f"{A}/espn_out_pooled.csv", index=False)      # only the props a list changes


def cmp_(lab, x, alt):
    if not len(x):
        print(lab, "none")
        return
    d = (x[f"mu_{alt}"] - x.final).abs() - (x.mu - x.final).abs()
    db = (x[f"model_over_{alt}"] - x.won) ** 2 - (x.model_over - x.won) ** 2
    rng = np.random.default_rng(1227)
    cl = pd.Series(d.values).groupby((x.day + x.team).values)
    s_, n_ = cl.sum().values, cl.size().values
    ix = rng.integers(0, len(s_), (5000, len(s_)))
    lo, hi = np.percentile(s_[ix].sum(1) / n_[ix].sum(1), [2.5, 97.5])
    print(f"{lab}: {len(x)} props, {len(s_)} team-games; abs error {(x.mu - x.final).abs().mean():.3f} -> "
          f"{(x[f'mu_{alt}'] - x.final).abs().mean():.3f} (diff {d.mean():+.3f}, 95% by team-game {lo:+.3f} to {hi:+.3f}); "
          f"finals / means {x.final.sum() / x.mu.sum():.3f} -> {x.final.sum() / x[f'mu_{alt}'].sum():.3f}; "
          f"Brier {((x.model_over - x.won) ** 2).mean():.4f} -> {((x[f'model_over_{alt}'] - x.won) ** 2).mean():.4f}")


print("nights:", M.groupby("day").size().to_dict())
for alt in ("note", "official"):
    x = M[(M.usage - M[f"usage_{alt}"]).abs() > 1e-9]
    cmp_(f"ESPN -> {alt}, props that change", x, alt)
    for day, y in x.groupby("day"):
        cmp_(f"    {day}", y, alt)
    st = 0
    for r in x.itertuples():
        old = (stake(r.model_over, r.over, r.under) > 0, stake(1 - r.model_over, r.under, r.over) > 0)
        nm = getattr(r, f"model_over_{alt}")
        new = (stake(nm, r.over, r.under) > 0, stake(1 - nm, r.under, r.over) > 0)
        if old != new:
            st += 1
            print("      stake flips:", r.day, r.player, r.stat, r.line, "over/under staked", old, "->", new, "final", r.final)
    print(f"  staked sides that flip at the coded weight: {st}")

print("\n== 4. false fresh absences: 'Out' with a soft note, 25+ minute regular who played one of the team's last 2 games")
rr = []
for r in e.itertuples():
    tm = r.team
    h = box[(box.team == tm) & (box.game_date < r.day)]
    ds = sorted(h.game_date.unique())
    ph = h[(h.player.map(name_key) == r.key) & (h["min"] > 0)]
    if len(ds) < 2 or ph.empty:
        continue
    mins = ph.sort_values("game_date")["min"].tail(10).mean()
    if mins >= 25 and ph.game_date.max() in ds[-2:]:
        rr.append(dict(day=r.day, player=r.player, team=tm, soft=r.soft, played=bool(r.played), official=r.official))
F = pd.DataFrame(rr)
print(F.groupby("soft").played.agg(["sum", "size"]).to_string())
print(F[F.soft].to_string(index=False))
