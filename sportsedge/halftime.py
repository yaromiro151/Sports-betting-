"""Halftime props run (Dec 10 playbook, RULES.md). One call:
1. live prices for the named teams' games (`live.check(force=teams)`), first half / halftime rows only
2. saves the snapshot to data/nba_live_<date>_<tag>.csv
3. the halftime playbook (`live.halftime_playbook`): close game, need <= projection, no assists, best tier first
4. stakes from `staking.single(..., live=True)` (live cap 1%)
5. `preflight --live` on the playbook overs; the pick-auditor runs after this, before anything reaches the user

    python -m sportsedge.halftime NY,CHA,CHI,ORL --tag 7pm
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import live as L

ROOT = Path(__file__).resolve().parents[1]


def _game_key(game: str) -> str:
    return str(game).split(" (")[0]


def stakes(picks: pd.DataFrame) -> pd.DataFrame:
    from .staking import single
    out = []
    for _, r in picks.iterrows():
        s = single(float(r.model_over), float(r.over), other=None if pd.isna(r.under) else float(r.under),
                   side="over", live=True)
        out.append(s)
    return picks.assign(p_shrunk=[s["p_shrunk"] for s in out], stake_edge=[s["edge"] for s in out],
                        stake=[s["stake"] for s in out])


def run(teams: list[str], tag: str, date: str | None = None, min_edge: float = L.LIVE_MIN_EDGE,
        priced: pd.DataFrame | None = None) -> dict:
    date = date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    teams = [t.upper() for t in teams]
    games, credits = [], None
    if priced is None:
        if not os.environ.get("ODDS_API_KEY"):
            raise SystemExit("ODDS_API_KEY not set")
        games, priced, credits = L.check(force=teams)
    if priced.empty:
        return dict(games=games, snapshot=None, board=priced, picks=priced, preflight=pd.DataFrame(), credits=credits)
    priced = priced[priced.team.isin(teams)]
    if "period" in priced:
        priced = priced[priced.period <= 2]
    snap = ROOT / f"data/nba_live_{date}_{tag}.csv"
    priced.to_csv(snap, index=False)
    board = L.halftime_playbook(priced, min_edge=min_edge)
    picks = stakes(board[board.ht_ok]) if board.ht_ok.any() else board[board.ht_ok].assign(stake=[])
    pf = pd.DataFrame()
    if len(picks):
        pcsv = ROOT / f"history/preflight/{date}-ht-{tag}-picks.csv"
        pd.DataFrame(dict(sport="nba", game=picks.game.map(_game_key), player=picks.player, stat=picks.stat,
                          side="over", line=picks.line)).to_csv(pcsv, index=False)
        from . import preflight as PF
        pf = PF.run(date, extra_csv=str(pcsv), live_csv=str(snap))
        pf = pf[pf.source == "extra"]
        pf.to_csv(ROOT / f"history/preflight/{date}-live-{snap.stem}.csv", index=False)
    anyway = L.props_anyway(board, min_edge=min_edge) if not len(picks) else board.iloc[0:0]
    return dict(games=games, snapshot=snap, board=board, picks=picks, preflight=pf, credits=credits, anyway=anyway)


HALF_AFTER_MIN = 70        # minutes from tip to the late 2nd quarter (Dec 18 snapshots: 01:10Z tips, half ~02:07Z)
WATCH_LIMIT_MIN = 120      # a background watcher runs at most 2 hours


def waves(board: pd.DataFrame) -> pd.DataFrame:
    """MISTAKES #71: one row per tip time on the day's props board (data/props_<date>.csv: commence, away, home), with
    every team in that wave, when its late 2nd quarter comes, and when to start a watcher for it. On Dec 18 LAC @ MIA
    (tip 01:10Z, with four other games) has no halftime snapshot, the second night running a game was missed (ATL @
    DEN, Dec 17), and a 2-hour watcher started at the 00:10Z first tip ends before the 01:10Z games reach the half.
    Pass a wave's `teams` straight to `run` so no team is typed from memory."""
    cols = ["tip_utc", "tip_et", "games", "teams", "half_et", "first_tip_watcher_covers"]
    if board is None or board.empty or not {"commence", "away", "home"} <= set(board.columns):
        return pd.DataFrame(columns=cols)
    g = board.drop_duplicates(["away", "home"]).assign(tip=lambda d: pd.to_datetime(d.commence, utc=True))
    first = g.tip.min()
    rows = []
    for tip, x in g.groupby("tip"):
        et = tip.tz_convert("America/New_York")
        half = tip + pd.Timedelta(minutes=HALF_AFTER_MIN)
        teams = [t for a, h in zip(x.away, x.home) for t in (a, h)]
        rows.append(dict(tip_utc=tip.strftime("%H:%MZ"), tip_et=et.strftime("%-I:%M %p"),
                         games=", ".join(f"{a} @ {h}" for a, h in zip(x.away, x.home)), teams=",".join(teams),
                         half_et=half.tz_convert("America/New_York").strftime("%-I:%M %p"),
                         first_tip_watcher_covers=bool(half + pd.Timedelta(minutes=15)
                                                       <= first + pd.Timedelta(minutes=WATCH_LIMIT_MIN))))
    return pd.DataFrame(rows, columns=cols)


def snapshot_gaps(date: str, data_dir: Path | None = None) -> list[str]:
    """MISTAKES #71: games on the day's props board with no row in any data/nba_live_<date>_*.csv (RULES Dec 6: save
    every halftime snapshot). The morning grading prints them."""
    d = Path(data_dir) if data_dir is not None else ROOT / "data"
    f = d / f"props_{date}.csv"
    if not f.exists():
        return []
    b = pd.read_csv(f, usecols=lambda c: c in ("away", "home"))
    if not {"away", "home"} <= set(b.columns):
        return []
    games = {f"{a} @ {h}" for a, h in zip(b.away, b.home)}
    seen = set()
    for s in d.glob(f"nba_live_{date}_*.csv"):
        x = pd.read_csv(s, usecols=lambda c: c == "game")
        if "game" in x:
            seen |= {_game_key(g) for g in x.game.dropna()}
    return sorted(games - seen)


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("plan", "gaps"):     # python -m sportsedge.halftime plan|gaps [YYYY-MM-DD]
        date = argv[1] if len(argv) > 1 else datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        if argv[0] == "plan":
            f = ROOT / f"data/props_{date}.csv"
            w = waves(pd.read_csv(f) if f.exists() else pd.DataFrame())
            print(w.to_string(index=False) if len(w) else f"no props board for {date}")
        else:
            gaps = snapshot_gaps(date)
            print(f"games with no halftime snapshot on {date}: " + (", ".join(gaps) if gaps else "none"))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("teams", help="comma separated team abbreviations")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--date", default=None)
    a = ap.parse_args(argv)
    res = run([t for t in a.teams.split(",") if t], a.tag, a.date)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 160)
    for g in res["games"]:
        print(f"{g['away']} {g['away_score']:.0f} @ {g['home']} {g['home_score']:.0f} | {g['detail']} | period {g['period']}")
    b = res["board"]
    if b is None or b.empty:
        print("No first-half live board for these teams.")
        return
    print(f"\nsnapshot: {res['snapshot']}  ({len(b)} lines)")
    cols = ["game", "player", "team", "stat", "line", "over", "now", "need", "exp_left", "team_lead", "ht_tier",
            "model_over", "edge_over"]
    print("\nPlaybook overs:")
    print(res["picks"][cols + ["stake"]].to_string(index=False) if len(res["picks"]) else "none")
    if not len(res["picks"]):
        a = res.get("anyway")
        print("\nProps anyway (fail only the score filter, 10%+ edge; user OK Dec 13; no halftime parlays):")
        print(a[cols + ["ht_why"]].to_string(index=False) if a is not None and len(a) else "none")
    near = b[~b.ht_ok & (b.ht_why.str.count(";") == 0)].head(12)
    print("\nOne reason short:")
    print(near[cols + ["ht_why"]].to_string(index=False) if len(near) else "none")
    if len(res["preflight"]):
        print("\nPreflight:")
        print(res["preflight"][["player", "stat", "line", "verdict", "reasons"]].to_string(index=False))
    if res["credits"] is not None:
        print(f"\nOdds API credits left: {res['credits']}")


if __name__ == "__main__":
    main()
