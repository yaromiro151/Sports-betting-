"""Dec 24 review: the official report's G League rows (two-way / on assignment) in the news shadow, Dec 15-23.
How many of each status they are, and the Out / Available record without them and for rotation players (last-10
minutes 10+), which is what proposal 2b (price from official Out) would act on.
Run from the repo root: python history/analysis/review-2026-12-24/news_gleague.py"""
import pandas as pd

g = pd.read_csv("history/shadow_news_graded.csv")
o = g[g.source == "official"].copy()
o["gl"] = o.reason.fillna("").str.contains(r"G\s*League", case=False, regex=True)
o["rot"] = o.l10_min >= 10


def rec(x):
    return f"{int(x.played.sum())}/{len(x)}"


for lab, x in [("Dec 23", o[o.day == "2026-12-23"]), ("Dec 15-23", o)]:
    print(f"== {lab}")
    for st in ("Out", "Doubtful", "Questionable", "Probable", "Available"):
        y = x[x.status == st]
        if len(y):
            print(f"  {st:12s} all {rec(y):8s} G League {rec(y[y.gl]):7s} other {rec(y[~y.gl]):8s} "
                  f"other, rotation (last-10 10+ min) {rec(y[~y.gl & y.rot])}")
