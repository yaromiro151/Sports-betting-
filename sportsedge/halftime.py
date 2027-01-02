"""Halftime props run (Dec 10 playbook, RULES.md). One call:
1. live prices for the named teams' games (`live.check(force=teams)`), first half / halftime rows only
2. saves the snapshot to data/nba_live_<date>_<tag>.csv
3. the halftime playbook (`live.halftime_playbook`): close game, need <= projection, no assists, best tier first;
   then overs that miss it only because the team is up 6-14 (`ht_caution`: WARN, $0 stake; user OK Dec 30)
4. stakes from `staking.single(..., live=True)` (live cap 1%); always $0 on a caution line
5. `preflight --live` on both lists; the pick-auditor runs after this, before anything reaches the user

    python -m sportsedge.halftime NY,CHA,CHI,ORL --tag 7pm

    python -m sportsedge.halftime watch CLE,BOS --tag clebos      # wait for the late 2nd quarter, then the same run
    python -m sportsedge.halftime half CLE,BOS --tag clebos_ht    # wait for the actual half (one game per job), then run

Fun mode may bet a caution line (5% of the Challenge balance, user OK Jan 1): only from a `half` snapshot, after the
pick-auditor, through `python -m sportsedge.funmode halftime <day> <tag> <audit.csv>`, before the 3rd quarter starts.

Coverage (MISTAKES #71, #73, #84): `plan <date>` lists the tip waves (one watcher per row, `start_from` = the earliest
start that still lasts to the half), `watch <teams> --tag <tag>` is the watcher, `due <teams>` is a watcher's
trigger (exit 0 once every listed game is in the last 4 minutes of the 2nd quarter or at halftime, or as soon as one
reaches halftime or the 3rd; Dec 22 review), and `gaps <date>` lists games with no snapshot the next morning.
"""
from __future__ import annotations

import argparse
import os
import time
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
        if bool(r.get("ht_caution", False)):       # team up 6-14: shown, never staked (user OK Dec 30)
            s = dict(s, stake=0.0)
        out.append(s)
    return picks.assign(p_shrunk=[s["p_shrunk"] for s in out], stake_edge=[s["edge"] for s in out],
                        stake=[s["stake"] for s in out])


HALF_DUE_MIN = 4.0        # MISTAKES #73: a game is due from the last 4 minutes of the 2nd quarter through halftime


def half_state(g: dict, due_min: float = HALF_DUE_MIN) -> str:
    """MISTAKES #73. Where a live game (a `live.live_games()` row: period, played minutes) stands against its half:
    'early' before the last `due_min` minutes of the 2nd quarter, 'due' from then through the halftime break (ESPN
    keeps period 2 and 24 minutes played at the break), 'past' from the 3rd quarter on."""
    period = int(g.get("period", 0) or 0)
    played = float(g.get("played", 0) or 0)
    if period >= 3:
        return "past"
    if period == 2 and played >= 24 - due_min:
        return "due"
    return "early"


def wave_status(games: list[dict] | None, teams: list[str], due_min: float = HALF_DUE_MIN) -> dict[str, list[str]]:
    """MISTAKES #73: the listed teams' live games by `half_state`, each as 'AWAY @ HOME (detail)'. On Dec 20 the wave 1
    snapshot was taken with HOU @ TOR at 2:35 of the 2nd and WSH @ BKN (tipped 30 minutes earlier) at 9:01 of the 3rd.
    `run` keeps period <= 2 only, so WSH @ BKN dropped out of the snapshot without a word."""
    want = {t.upper() for t in teams}
    out: dict[str, list[str]] = {"early": [], "due": [], "past": []}
    for g in games or []:
        if g.get("away") in want or g.get("home") in want:
            out[half_state(g, due_min)].append(f"{g.get('away')} @ {g.get('home')} ({g.get('detail', '')})")
    return out


def run(teams: list[str], tag: str, date: str | None = None, min_edge: float = L.LIVE_MIN_EDGE,
        priced: pd.DataFrame | None = None, games: list[dict] | None = None) -> dict:
    date = date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    teams = [t.upper() for t in teams]
    games, credits = list(games or []), None
    if priced is None:
        if not os.environ.get("ODDS_API_KEY"):
            raise SystemExit("ODDS_API_KEY not set")
        games, priced, credits = L.check(force=teams)
    missed = wave_status(games, teams)["past"]     # listed games already in the 3rd: no halftime rows (MISTAKES #73)
    if priced.empty:
        return dict(games=games, snapshot=None, board=priced, picks=priced, cautions=priced, preflight=pd.DataFrame(),
                    credits=credits, missed=missed)
    priced = priced[priced.team.isin(teams)]
    if "period" in priced:
        priced = priced[priced.period <= 2]
    snap = ROOT / f"data/nba_live_{date}_{tag}.csv"
    priced.to_csv(snap, index=False)
    board = L.halftime_playbook(priced, min_edge=min_edge)
    picks = stakes(board[board.ht_ok]) if board.ht_ok.any() else board[board.ht_ok].assign(stake=[])
    cautions = stakes(board[board.ht_caution]) if board.ht_caution.any() else board[board.ht_caution].assign(stake=[])
    pf = pd.DataFrame()
    gate = pd.concat([x for x in (picks, cautions) if len(x)], ignore_index=True) if len(picks) + len(cautions) else picks
    if len(gate):
        pcsv = ROOT / f"history/preflight/{date}-ht-{tag}-picks.csv"
        pd.DataFrame(dict(sport="nba", game=gate.game.map(_game_key), player=gate.player, stat=gate.stat,
                          side="over", line=gate.line)).to_csv(pcsv, index=False)
        from . import preflight as PF
        pf = PF.run(date, extra_csv=str(pcsv), live_csv=str(snap))
        pf = pf[pf.source == "extra"]
        pf.to_csv(ROOT / f"history/preflight/{date}-live-{snap.stem}.csv", index=False)
    anyway = L.props_anyway(board, min_edge=min_edge) if not len(picks) else board.iloc[0:0]
    if len(anyway):
        anyway = anyway[~anyway.ht_caution]        # already shown in the caution list
    return dict(games=games, snapshot=snap, board=board, picks=picks, cautions=cautions, preflight=pf, credits=credits,
                anyway=anyway, missed=missed)


HALF_AFTER_MIN = 70        # minutes from tip to the late 2nd quarter (Dec 18 snapshots: 01:10Z tips, half ~02:07Z)
WATCH_LIMIT_MIN = 120      # a background watcher runs at most 2 hours
HALF_SLACK_MIN = 15        # keep watching this long past the expected late 2nd quarter


def waves(board: pd.DataFrame) -> pd.DataFrame:
    """MISTAKES #71: one row per tip time on the day's props board (data/props_<date>.csv: commence, away, home), with
    every team in that wave, when its late 2nd quarter comes, and when to start a watcher for it. On Dec 18 LAC @ MIA
    (tip 01:10Z, with four other games) has no halftime snapshot, the second night running a game was missed (ATL @
    DEN, Dec 17), and a 2-hour watcher started at the 00:10Z first tip ends before the 01:10Z games reach the half.
    Pass a wave's `teams` straight to `run` so no team is typed from memory."""
    cols = ["tip_utc", "tip_et", "games", "teams", "half_et", "start_from", "first_tip_watcher_covers"]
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
                         start_from=watch_start(tip).strftime("%H:%MZ"),
                         first_tip_watcher_covers=bool(half + pd.Timedelta(minutes=HALF_SLACK_MIN)
                                                       <= first + pd.Timedelta(minutes=WATCH_LIMIT_MIN))))
    return pd.DataFrame(rows, columns=cols)


HALF_SETTLE_S = 45         # DK needs a moment to repost its lines at the break


def half_ready(games: list[dict] | None, teams: list[str]) -> tuple[bool, str]:
    """(take the snapshot now?, where the games stand). Ready once every listed game is at the half, or one is already in
    the 3rd quarter. With one game per job nobody waits for a slower game."""
    want = {t.upper() for t in teams}
    listed = [g for g in games or [] if g.get("away") in want or g.get("home") in want]
    txt = ", ".join(f"{g.get('away')} @ {g.get('home')} ({g.get('detail', '')})" for g in listed) or "no listed game is live yet"
    return bool(listed) and (all(at_half(g) for g in listed) or any(half_state(g) == "past" for g in listed)), txt


def watch_half(teams: list[str], date: str, poll_s: int = 15) -> bool:
    """Wait for the actual half (at most `watch_seconds`), then let DK repost. True = take the snapshot now."""
    f = ROOT / f"data/props_{date}.csv"
    secs, msg = watch_seconds(pd.read_csv(f) if f.exists() else pd.DataFrame(), teams, pd.Timestamp.now(tz="UTC"))
    print(msg, flush=True)
    end, txt = time.time() + secs, ""
    while time.time() < end:
        try:
            ready, txt = half_ready(L.live_games(), teams)
        except Exception as ex:                                   # one failed poll isn't the end of the watch
            ready, txt = False, f"poll failed: {type(ex).__name__}"
        if ready:
            print(f"at the half: {txt}", flush=True)
            time.sleep(HALF_SETTLE_S)
            return True
        time.sleep(poll_s)
    if secs:
        print(f"TIMEOUT, no snapshot taken: {txt}", flush=True)
    return False


def watch_start(tip: pd.Timestamp) -> pd.Timestamp:
    """MISTAKES #84: the earliest a 2-hour watcher can start and still be running HALF_SLACK_MIN after this tip's late
    2nd quarter."""
    return tip + pd.Timedelta(minutes=HALF_AFTER_MIN + HALF_SLACK_MIN - WATCH_LIMIT_MIN)


def watch_seconds(board: pd.DataFrame, teams: list[str], now: pd.Timestamp) -> tuple[int, str]:
    """MISTAKES #84: (how long a watcher for `teams` must wait, what to say). The wait comes from the board's tip time,
    never a typed number: on Dec 28 the CLE @ BOS watcher (tip 01:10Z) was started at 00:01Z with a typed 7,100 seconds
    and ran out at 01:59Z with 6:06 left in the 2nd quarter. 0 seconds = don't start: the teams aren't on the board, the
    half is over, or a 2-hour watcher started now would end too early (the message says when to start it)."""
    want = {t.upper() for t in teams}
    if board is None or board.empty or not {"commence", "away", "home"} <= set(board.columns):
        return 0, "no props board to read the tip from"
    g = board[board.away.isin(want) | board.home.isin(want)]
    gone = want - set(g.away) - set(g.home)
    if gone or g.empty:
        return 0, f"not on the day's props board: {', '.join(sorted(gone or want))}"
    last = pd.to_datetime(g.commence, utc=True).max()
    end = last + pd.Timedelta(minutes=HALF_AFTER_MIN + HALF_SLACK_MIN)
    secs = int((end - now).total_seconds())
    if secs <= 0:
        return 0, f"the half is over (tip {last:%H:%M}Z)"
    if secs > WATCH_LIMIT_MIN * 60:
        return 0, (f"TOO EARLY for a {last:%H:%M}Z tip: a watcher lasts {WATCH_LIMIT_MIN} minutes and the half needs one "
                   f"until {end:%H:%M}Z. Start it at {watch_start(last):%H:%M}Z or later (MISTAKES #84)")
    return secs, f"watching {', '.join(sorted(want))} until {end:%H:%M}Z (tip {last:%H:%M}Z)"


def watch(teams: list[str], date: str, poll_s: int = 60) -> bool:
    """MISTAKES #73 / #84: wait for the `due_report` trigger, at most `watch_seconds`. True = take the snapshot now."""
    f = ROOT / f"data/props_{date}.csv"
    secs, msg = watch_seconds(pd.read_csv(f) if f.exists() else pd.DataFrame(), teams, pd.Timestamp.now(tz="UTC"))
    print(msg, flush=True)
    end, lines = time.time() + secs, []
    while time.time() < end:
        try:
            code, lines = due_report(L.live_games(), teams)
        except Exception as ex:                                   # one failed poll isn't the end of the watch
            code, lines = 1, [f"poll failed: {type(ex).__name__}"]
        if code == 0:
            print("\n".join(lines), flush=True)
            return True
        time.sleep(poll_s)
    if secs:
        print("TIMEOUT, no snapshot taken: " + " | ".join(lines), flush=True)
    return False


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


WATCHER_NOTE = ("One watcher per row: a watcher fires once and takes one snapshot, so every tip time needs its own, even "
                "when first_tip_watcher_covers is True (that only says a watcher started at the first tip is still "
                "running at that row's half). Dec 20: one watcher for WSH @ BKN and HOU @ TOR, 30 minutes apart, "
                "missed WSH @ BKN's half (MISTAKES #73).\nWatcher for a row: python -m sportsedge.halftime watch <teams> --tag "
                "<tag>, in the background, at start_from or later: it lasts 2 hours at most, so an earlier one can end "
                "before the half (Dec 28, MISTAKES #84). Don't put a wait in front of it: the wait counts against the "
                "same 2 hours. It polls `halftime due`, then takes the snapshot.")


def plan_text(board: pd.DataFrame, date: str = "") -> str:
    """MISTAKES #71 / #73: the `plan` printout, the waves table and the one-watcher-per-row note."""
    w = waves(board)
    if not len(w):
        return f"no props board for {date}".strip()
    return w.to_string(index=False) + "\n\n" + WATCHER_NOTE


WAVE_GAP_MIN = 3.0    # Dec 22 review: a listed game more than this many game minutes short of its due window when the
#                      row fires is another tip wave. Games of one tip were 0.4-1.3 minutes short when the first was due
#                      (Dec 21); a tip 30 minutes later is about 6-8 short at the first game's halftime (Dec 20)


def at_half(g: dict) -> bool:
    """The halftime break (ESPN: period 2, 24 minutes played) or later."""
    period = int(g.get("period", 0) or 0)
    return period >= 3 or (period == 2 and float(g.get("played", 0) or 0) >= 24)


def due_report(games: list[dict] | None, teams: list[str], due_min: float = HALF_DUE_MIN) -> tuple[int, list[str]]:
    """MISTAKES #73: the watcher's trigger. Exit code 0 when every listed live game is due (last `due_min` minutes of
    the 2nd quarter or halftime), or as soon as one listed game reaches halftime or the 3rd (snapshot at once; a game
    past the half is printed as a miss); 1 otherwise.
    Dec 22 review: on Dec 21 the trigger fired when the first game of each multi-game row was due, so the other games
    of the same tip were snapshotted 0.4-1.3 game minutes before their own window (4:21-5:17 of the 2nd), and each was
    called "a separate wave". Now the row waits for its slower games, but never past the first game's halftime, and only
    a game more than WAVE_GAP_MIN game minutes short of its window when the row fires is called a separate wave."""
    want = {t.upper() for t in teams}
    listed = [g for g in games or [] if g.get("away") in want or g.get("home") in want]
    st = wave_status(listed, teams, due_min)
    lines = [f"{k}: {g}" for k in ("due", "past", "early") for g in st[k]] or ["no listed game is live yet"]
    if st["past"]:
        lines.append("past the half: no halftime snapshot for " + ", ".join(st["past"]) + " (MISTAKES #73)")
    fire = bool(listed) and (any(at_half(g) for g in listed) or not st["early"])
    early = [g for g in listed if half_state(g, due_min) == "early"]
    name = lambda g: f"{g.get('away')} @ {g.get('home')} ({g.get('detail', '')})"
    if fire:
        far = [name(g) for g in early if (24 - due_min) - float(g.get("played", 0) or 0) > WAVE_GAP_MIN]
        if far:
            lines.append("not at the half yet: " + ", ".join(far) + ": a separate wave, keep a watcher on it "
                         "(one watcher per wave, MISTAKES #73)")
    elif st["due"]:
        lines.append("waiting for " + ", ".join(name(g) for g in early) + ": the row fires when every listed game is "
                     "due or one reaches halftime")
    return (0 if fire else 1), lines


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "due":                # python -m sportsedge.halftime due WSH,BKN (exit 0 = snapshot now)
        code, lines = due_report(L.live_games(), [t for t in (argv[1] if len(argv) > 1 else "").split(",") if t])
        print("\n".join(lines))
        raise SystemExit(code)
    if argv and argv[0] in ("plan", "gaps"):     # python -m sportsedge.halftime plan|gaps [YYYY-MM-DD]
        date = argv[1] if len(argv) > 1 else datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        if argv[0] == "plan":
            f = ROOT / f"data/props_{date}.csv"
            print(plan_text(pd.read_csv(f) if f.exists() else pd.DataFrame(), date))
        else:
            gaps = snapshot_gaps(date)
            print(f"games with no halftime snapshot on {date}: " + (", ".join(gaps) if gaps else "none"))
        return
    wait = bool(argv) and argv[0] in ("watch", "half")     # python -m sportsedge.halftime watch CLE,BOS --tag clebos
    waiter = watch_half if wait and argv[0] == "half" else watch
    argv = argv[1:] if wait else argv
    ap = argparse.ArgumentParser()
    ap.add_argument("teams", help="comma separated team abbreviations")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--date", default=None)
    a = ap.parse_args(argv)
    if wait and not waiter([t for t in a.teams.split(",") if t],
                           a.date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")):
        raise SystemExit(1)
    res = run([t for t in a.teams.split(",") if t], a.tag, a.date)
    from .funmode import overdue
    if overdue():
        print(overdue())
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 160)
    for g in res["games"]:
        print(f"{g['away']} {g['away_score']:.0f} @ {g['home']} {g['home_score']:.0f} | {g['detail']} | period {g['period']}")
    for m in res.get("missed", []):
        print(f"NO HALFTIME SNAPSHOT: {m} is past the half, so it isn't in this snapshot (MISTAKES #73). Name it in "
              "the commit; the morning `halftime gaps` lists it.")
    b = res["board"]
    if b is None or b.empty:
        print("No first-half live board for these teams.")
        return
    print(f"\nsnapshot: {res['snapshot']}  ({len(b)} lines)")
    cols = ["game", "player", "team", "stat", "line", "over", "now", "need", "exp_left", "team_lead", "ht_tier",
            "model_over", "edge_over"]
    print("\nPlaybook overs:")
    print(res["picks"][cols + ["stake"]].to_string(index=False) if len(res["picks"]) else "none")
    c = res["cautions"]
    print("\nWith a caution (team up 6-14, nothing else wrong; $0 coded stake; user OK Dec 30):")
    print(c[cols + ["stake"]].to_string(index=False) if len(c) else "none")
    if len(c):
        print("Fun mode (user OK Jan 1): send these to the pick-auditor now, save its verdicts as history/preflight/<day>-ht-"
              f"{a.tag}-audit.csv, then `python -m sportsedge.funmode halftime <day> {a.tag} <audit.csv>` before the 3rd quarter.")
    if not len(res["picks"]):
        a = res.get("anyway")
        print("\nProps anyway (fail only the score filter, 10%+ edge; user OK Dec 13; no halftime parlays):")
        print(a[cols + ["ht_why"]].to_string(index=False) if a is not None and len(a) else "none")
    near = b[~b.ht_ok & ~b.ht_caution & (b.ht_why.str.count(";") == 0)].head(12)
    print("\nOne reason short:")
    print(near[cols + ["ht_why"]].to_string(index=False) if len(near) else "none")
    if len(res["preflight"]):
        print("\nPreflight:")
        print(res["preflight"][["player", "stat", "line", "verdict", "reasons"]].to_string(index=False))
    if res["credits"] is not None:
        print(f"\nOdds API credits left: {res['credits']}")


if __name__ == "__main__":
    main()
