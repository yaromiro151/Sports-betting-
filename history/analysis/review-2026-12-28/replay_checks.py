"""Dec 28 review: the gate's new and changed teammate notes (MISTAKES #80, #81) on last night's sides, replayed on the saved
injury snapshots: the 11:47 sides at 16:53Z, the 1:47 PM fun-mode list at 20:07Z, and the same list once Shamet was cleared.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-28/replay_checks.py"""
import pandas as pd
from sportsedge import newsfeed, preflight as PF, props, usage

box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
h = box[box.game_date < "2026-12-27"]
log = pd.read_csv("history/shadow_news.csv")
D = "2026-12-27"


def lists(ts):
    x = log[log.ts_utc == ts]
    e, o = x[x.source == "espn"], x[x.source == "official"]
    inj = pd.DataFrame(dict(team_name=e.team.map(usage.NBA_TEAM_NAMES), player=e.player, status=e.status, comment=e.reason, date=ts))
    return inj, {k: (s, 0.0) for k, s in zip(o.key, o.status)}, set(x[x.source == newsfeed.UNFILED].team)


def show(lab, picks, board, ts, clear=None):
    inj, off, unf = lists(ts)
    if clear:
        inj, off = inj[inj.player != clear], {**off, newsfeed.name_key(clear): ("Available", 0.0)}
    print(f"== {lab}")
    for p, _, out in PF.nba_checks(picks.assign(source="extra"), pd.read_csv(board), h, inj, usage.NBA_TEAM_NAMES,
                                   now=pd.Timestamp(ts), official=off, unfiled=unf):
        for lvl, m in out:
            if m.startswith(("cleared teammate", "no official")) or "if he returns" in m or m.startswith("official injury"):
                print(f"  {p.player} {p.stat} {p.side} {p.line}: {lvl} {m[:210]}")


gate = pd.read_csv(f"history/preflight/{D}-extra-daily1227.csv")
show("11:47 sides, 16:53Z lists", gate[gate.source == "extra"], f"data/priced_{D}.csv", f"{D}T16:53Z")
fun = pd.read_csv(f"history/fun/{D}.csv")
show("fun-mode list, 20:07Z lists", fun, f"data/priced_{D}-pretip.csv", f"{D}T20:07Z")
show("the same, Shamet cleared", fun, f"data/priced_{D}-pretip.csv", f"{D}T20:07Z", clear="Landry Shamet")
