"""Dec 31 review: every 15-minute issue of the NBA's official injury report for Dec 30 (free PDFs, 15:00Z Dec 30 to 03:45Z
Dec 31), parsed with sportsedge.newsfeed, one row per player and issue -> official_reports.csv.gz. Used to check the
news-speed test's events and starting picture, and to grade the official status at each game's own tip.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-31/official_reports.py"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import pandas as pd
import requests
from sportsedge.newsfeed import UA, parse_report, pdf_text, report_url

A, DAY = "history/analysis/review-2026-12-31", "2026-12-30"
t0 = datetime(2026, 12, 30, 15, 0, tzinfo=timezone.utc)
marks = [t0 + timedelta(minutes=15 * i) for i in range(52)]


def one(t):
    r = requests.get(report_url(t), headers=UA, timeout=30)
    if r.status_code != 200 or r.content[:4] != b"%PDF":
        return t, None
    d = parse_report(pdf_text(r.content))
    return t, d[d.gdate == DAY].assign(issue=t.strftime("%Y-%m-%dT%H:%MZ"))


with ThreadPoolExecutor(6) as ex:
    got = list(ex.map(one, marks))
print("missing issues:", [t.strftime("%H:%M") for t, d in got if d is None])
D = pd.concat([d for _, d in got if d is not None], ignore_index=True)
D.to_csv(f"{A}/official_reports.csv.gz", index=False)
print(len(D), "rows,", D.issue.nunique(), "issues")
