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


def main(argv=None):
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
