"""Dec 18 review: the news shadow (history/shadow_news_graded.csv, graded at the last snapshot before each tip) for
Dec 17 and pooled Dec 15-17. Who played by status (official vs ESPN), the disagreements, Rotowire minutes vs the
last-10 average, Rotowire starters. Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-18/news.py"""
import pandas as pd
from sportsedge import props
from sportsedge.newsfeed import name_key

g = pd.read_csv("history/shadow_news_graded.csv")
print("rows by day:", g.groupby("day").size().to_dict(), "total", len(g))
print("rows by source:", g.groupby(["day", "source"]).size().unstack(fill_value=0).to_string())
box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
box["key"] = box.player.map(name_key)
for label, x in [("Dec 17", g[g.day == "2026-12-17"]), ("Dec 15-17", g)]:
    print(f"\n==== {label}")
    for src in ("official", "espn"):
        s = x[x.source == src]
        print(f"{src}:", {st: f"{int(y.played.sum())}/{len(y)}" for st, y in s.groupby("status")})
    o = x[x.source == "official"].set_index(["day", "key"])
    e = x[x.source == "espn"].set_index(["day", "key"])
    both = o.join(e[["status", "player"]], rsuffix="_espn", how="inner")
    d = both[both.status != both.status_espn]
    print(f"disagreements (both listed): {len(d)}")
    print(d[["player", "status", "status_espn", "played", "actual_min", "l10_min"]].to_string())
    for a, b in [("Available", "Out"), ("Available", "Day-To-Day"), ("Out", "Day-To-Day"), ("Questionable", "Out"),
                 ("Questionable", "Day-To-Day")]:
        y = d[(d.status == a) & (d.status_espn == b)]
        print(f"  official {a} / ESPN {b}: {int(y.played.sum())}/{len(y)} played")
    m = x[(x.source == "minutes") & x.proj_min.notna() & x.played & x.l10_min.notna()].copy()
    m["err_rw"] = m.proj_min - m.actual_min
    m["err_l10"] = m.l10_min - m.actual_min
    m["err_blend"] = (m.proj_min + m.l10_min) / 2 - m.actual_min
    print(f"minutes: n {len(m)}  MAE rotowire {m.err_rw.abs().mean():.2f}  last-10 {m.err_l10.abs().mean():.2f}  "
          f"blend {m.err_blend.abs().mean():.2f}  rw closer {(m.err_rw.abs() < m.err_l10.abs()).mean():.0%}")
    big = m[(m.proj_min - m.l10_min).abs() >= 5]
    print(f"  where they differ by 5+: n {len(big)}  MAE rotowire {big.err_rw.abs().mean():.2f}  last-10 {big.err_l10.abs().mean():.2f}")
    lu = x[(x.source == "lineups") & (x.starter == True)]
    sta = box.drop_duplicates(["game_date", "key"]).set_index(["game_date", "key"])["starter"].sort_index()
    right = [bool(sta.get((r.day, r.key), False)) for r in lu.itertuples()]
    print(f"rotowire starters: {sum(right)}/{len(lu)}")
    if label == "Dec 17":
        wrong = lu[[not r for r in right]]
        print(wrong[["team", "player", "key"]].to_string())
