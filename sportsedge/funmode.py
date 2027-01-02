"""Fun mode for the Challenge Account (user OK Dec 27): $443 to $1,500 by Feb 27, 2027, or lose it all.

No edge is claimed. My NBA/NFL prop model has none (reviews to Dec 26) and neither does betting DK's lagging prices
(history/analysis/dk-lag-2026-12-27). Fun mode bets where DK takes the smallest cut and sizes the bets to have a real
chance at the goal: with no edge, small bets can't get there, they just pay DK's margin more often.

- NBA props only (against Pinnacle NBA was +2%, NFL -20%): one pregame single a day, plus up to HT_MAX halftime overs
  (user OK Jan 1: "let's start adding overs that you tracked ... and add half times as well").
- A side qualifies when DK's price is at least fair by the other books at DK's line. Fair = the average of Pinnacle and
  the 3+ other US books (either alone will do); when both price it, neither may be worse than -1%.
- DK price -150 to +130. Best edge first.
- Preflight still runs. News and role problems (its INFORMATION BLOCKs and any WAIT) drop a pick; caution-only BLOCKs
  (bet-type switches, raw edge, rule, the 1.5% bar) are about the model and don't apply.
- Stake: STAKE_F of the balance (25% through Jan 1), never more than the goal needs. No drawdown brake. No top-ups.
- Halftime overs: HT_STAKE_F of the balance each, one per game, at most HT_MAX a day. Only `live.lead_caution` lines (team
  up 6-14, nothing else wrong) from a snapshot at the actual half, a KEEP from the pick-auditor, and DK still HT edge
  (the live minimum, 10%) at a second look before the 3rd quarter. After HT_REVIEW graded ones they stop if they've lost money.
  Evidence: 37-15, +32% on new lines Dec 20 - Jan 1, but 6-5, +1% since they were first shown (Dec 30).
- Stops at the goal, below MIN_BANK, or after END.
- Why one bigger bet: simulated for 62 days at -3% a bet, 1 a day at 25-30% reaches the goal more often than 2 a day at
  20% for about the same risk of going broke (fewer bets pay less margin). 2% stakes never got there.
- On the saved midday snapshots (Dec 4-25) the day's top side went 6-12: small sample, and no sign of an edge.

    python -m sportsedge.funmode status
    python -m sportsedge.funmode shortlist <day> [snapshot.csv]    # -> history/fun/<day>.csv
    python -m sportsedge.preflight <day> --csv history/fun/<day>.csv
    python -m sportsedge.funmode select <day> ["Held Player" ...]  # looks at DK again, logs to history/challenge_bets.csv
    python -m sportsedge.funmode halftime <day> <tag> <audit.csv>  # data/nba_live_<day>_<tag>.csv + the auditor's KEEPs
    python -m sportsedge.funmode final <day> ["AWY @ HOM"]         # waits for the game(s) to end, then grades
"""
from __future__ import annotations

import json
import re
import sys
import time

import numpy as np
import pandas as pd

from . import challenge, config
from .pricing import decimal, implied_prob
from .props import _norm

START, END, GOAL, MIN_BANK = "2026-12-27", "2027-02-27", 1500.0, 10.0
STAKE_F, MAX_BETS = 0.15, 1           # the pregame pick: 0.25 through Jan 1 (user OK Jan 1)
HT_STAKE_F, HT_MAX, HT_REVIEW, HT_START = 0.05, 2, 30, "2027-01-02"
MIN_EDGE, WORST_READ, MIN_BOOKS = 0.0, -0.01, 3
PRICE_LO, PRICE_HI = -150, 130
SHORTLIST = 14
OVER_MIN = 150                        # tip to final, with some room (`overdue`)
TAG = "Fun mode"                      # `why` starts with it: learn.py leaves these bets out of the model's record
HT_TAG = TAG + " halftime"
DIR = config.HISTORY_DIR / "fun"


def is_halftime(df: pd.DataFrame) -> pd.Series:
    return df.why.fillna("").astype(str).str.startswith(HT_TAG)


def halftime_record(df: pd.DataFrame | None = None) -> dict:
    """The halftime bets' own record. `on` turns False once HT_REVIEW are graded and they have lost money (user OK Jan 1:
    "Review after 30 halftime bets. If they're losing money, I stop them")."""
    df = challenge.load() if df is None else df
    h = df[is_halftime(df) & df.status.isin(["won", "lost"])]
    w, profit = int((h.status == "won").sum()), round(float(pd.to_numeric(h.profit, errors="coerce").sum()), 2)
    return dict(n=len(h), won=w, lost=len(h) - w, profit=profit, review_at=HT_REVIEW,
                on=not (len(h) >= HT_REVIEW and profit < 0))


def status(df: pd.DataFrame | None = None, day: str | None = None) -> dict:
    bank = challenge.bankroll(df)
    state = ("goal" if bank >= GOAL else "bust" if bank < MIN_BANK else "ended" if day and day > END else "on")
    return dict(bankroll=float(bank), goal=GOAL, end=END, state=state, stake=stake(bank),
                halftime_stake=stake(bank, f=HT_STAKE_F))


def stake(bank: float, price: float = -110, f: float | None = None) -> float:
    """`f` (STAKE_F) of the balance in whole dollars, capped at what the goal still needs at this price."""
    f = STAKE_F if f is None else f
    if bank < MIN_BANK or bank >= GOAL:
        return 0.0
    need = np.ceil((GOAL - bank) / (decimal(price) - 1))
    return float(min(max(1.0, round(f * bank)), need, np.floor(bank)))


CAND_COLS = ["sport", "game", "player", "stat", "side", "line", "price", "fair", "edge", "reads", "n_books", "commence",
             "books_fair"]


def candidates(cons: pd.DataFrame, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Every qualifying side on a consensus snapshot, best edge first. `now` drops games already started."""
    d = cons[cons.over.notna() & cons.under.notna()].copy()
    if now is not None:
        d = d[pd.to_datetime(d.commence, utc=True) > now]
    books = d.cons_over.where(d.n_books.fillna(0) >= MIN_BOOKS)
    rows = []
    for r, b in zip(d.itertuples(index=False), books):
        for side in ("over", "under"):
            price = getattr(r, side)
            if not PRICE_LO <= price <= PRICE_HI:
                continue
            reads = [x if side == "over" else 1 - x for x in (r.sharp_over, b) if pd.notna(x)]
            if not reads:
                continue
            imp = implied_prob(price)
            fair = float(np.mean(reads))
            if fair - imp < MIN_EDGE or min(reads) - imp < WORST_READ:
                continue
            rows.append(dict(sport="nba", game=r.game, player=r.player, stat=r.stat, side=side, line=r.line, price=price,
                             fair=round(fair, 4), edge=round(fair - imp, 4), reads=len(reads),
                             n_books=int(r.n_books) if pd.notna(r.n_books) else 0, commence=r.commence,
                             books_fair=np.nan if pd.isna(r.cons_over) else round(
                                 r.cons_over if side == "over" else 1 - r.cons_over, 4)))
    # an empty list keeps its header: Dec 30's shortlist had no side, and the gate crashed on a file with no columns
    c = pd.DataFrame(rows, columns=CAND_COLS)
    return c.sort_values(["edge", "reads"], ascending=False).reset_index(drop=True)


def worst_price(fair: float) -> int:
    """The lowest American price still at least fair: don't bet below it if DK has moved."""
    a = -100 * fair / (1 - fair) if fair >= 0.5 else 100 * (1 - fair) / fair
    return int(np.ceil(a))


def fair_source(r: dict) -> str:
    """Who the fair number comes from. MISTAKES #82: a number from Pinnacle alone was quoted as "the other books" (Clingan
    59.2% with two books at 54%, Goodwin 57.1% with two at 53%). Changes the label only, never the pick."""
    n, b = int(r.get("n_books") or 0), r.get("books_fair")
    if int(r["reads"]) == 2:
        return f"Pinnacle and {n} other books"
    if n >= MIN_BOOKS:
        return f"{n} other books"
    return "Pinnacle alone" + (f" ({n} other book{'s' if n > 1 else ''} at this line: {b:.1%})" if n and pd.notna(b) else "")


UNFILED = "no official injury report yet"        # preflight's words for it


def news_problem(reasons: str) -> bool:
    """Preflight found news or a role change (an INFORMATION BLOCK) or a WAIT, or a team hasn't filed its official injury
    report yet (MISTAKES #77's hold; Dec 31: `select` would have logged Dejounte Murray before NY and PHX filed)."""
    parts = [p.strip() for p in str(reasons).split(" | ")]
    return any("INFORMATION BLOCK" in p or p.startswith("WAIT") or UNFILED in p for p in parts)


def choose(c: pd.DataFrame, bank: float, gate: pd.DataFrame | None = None, n: int = MAX_BETS) -> list[dict]:
    """The day's bets: best edge first, one per player and per game, news problems dropped. A side missing from the
    gate record is dropped too: nothing is bet unchecked."""
    ok = None
    if gate is not None:
        ok = {(_norm(g.player), g.stat, g.side, float(g.line)) for g in gate.itertuples(index=False)
              if not news_problem(g.reasons)}
    out, players, games, left = [], set(), set(), bank
    for r in c.to_dict("records") if len(c) else []:
        k = (_norm(r["player"]), r["stat"], r["side"], float(r["line"]))
        if len(out) >= n or k[0] in players or r["game"] in games or (ok is not None and k not in ok):
            continue
        s = min(stake(bank, r["price"]), left)
        if s < 1:
            continue
        players.add(k[0]), games.add(r["game"])
        left -= s
        out.append({**r, "stake": s})
    return out


def dk_now(game: str) -> pd.DataFrame:
    """DK's main prop lines for one game right now (4 credits)."""
    from .sources import oddsapi as O
    ids = [e["id"] for e in O.events()
           if f"{O.TEAM_ABBR.get(e['away_team'])} @ {O.TEAM_ABBR.get(e['home_team'])}" == game]
    return O.props(ids)[0] if ids else pd.DataFrame()


def confirm(c: pd.DataFrame, bank: float, gate: pd.DataFrame, quotes=dk_now) -> pd.DataFrame:
    """MISTAKES #91: the user places the bet by hand, so the price must still be up when it is logged. Looks at DK again
    for the side `choose` would take: its price is refreshed, or the side is dropped and the next one is looked at."""
    c = c.copy()
    while True:
        pick = choose(c, bank, gate)
        if not pick:
            return c
        r = pick[0]
        i = c[(c.player == r["player"]) & (c.stat == r["stat"]) & (c.side == r["side"]) & (c.line == r["line"])].index[0]
        q = quotes(r["game"])
        q = q[(q.player.map(_norm) == _norm(r["player"])) & (q.stat == r["stat"]) & (q.line == r["line"])] if len(q) else q
        price = float(q[r["side"]].iloc[0]) if len(q) and pd.notna(q[r["side"]].iloc[0]) else np.nan
        # the lower of the two reads, as in `candidates` (fair is their average when there are two)
        low = min(r["books_fair"], 2 * r["fair"] - r["books_fair"]) if r["reads"] == 2 else r["fair"]
        if (pd.notna(price) and PRICE_LO <= price <= PRICE_HI and r["fair"] - implied_prob(price) >= MIN_EDGE
                and low - implied_prob(price) >= WORST_READ):
            c.loc[i, ["price", "edge"]] = [price, round(r["fair"] - implied_prob(price), 4)]
            return c
        print(f"dropped {r['player']} {r['stat']} {r['side']} {r['line']}: DK was {r['price']:+.0f}, now "
              + (f"{price:+.0f}, worse than {worst_price(r['fair']):+d}" if pd.notna(price) else "the line is gone"))
        c = c.drop(index=i)


def select(day: str, c: pd.DataFrame, gate: pd.DataFrame) -> pd.DataFrame:
    """Pick, size and log the day's pregame bet in the Challenge ledger (once a day)."""
    df = challenge.load()
    if pregame(df, day).any():
        return df[pregame(df, day)]
    if ((df.status == "pending") & (df.date != day)).any():
        raise RuntimeError("grade the pending Challenge bets first: the stake depends on the balance")
    st = status(df, day)
    if day < START or st["state"] != "on":
        print(f"fun mode is not betting: {st}")
        return df.iloc[0:0]
    new = pd.DataFrame([{**r, "date": day, "status": "pending", "why":
                         f"{TAG}: DK {r['price']:+.0f} ({implied_prob(r['price']):.1%}) vs {r['fair']:.1%} fair at "
                         f"{fair_source(r)}; no bet below {worst_price(r['fair']):+d}"} for r in choose(c, st["bankroll"], gate)]).reindex(columns=challenge.COLS)
    return _log(df, new, day)


def pregame(df: pd.DataFrame, day: str) -> pd.Series:
    """The day's pregame rows: a halftime bet on an early game doesn't use up the day's pick."""
    return (df.date == day) & ~is_halftime(df)


def _log(df: pd.DataFrame, new: pd.DataFrame, day: str) -> pd.DataFrame:
    if len(new):
        used = [int(str(x).rsplit("-", 1)[1]) for x in df[df.date == day].id]
        new["id"] = [f"{day}-{max(used, default=0) + i + 1}" for i in range(len(new))]
        challenge.save(pd.concat([df, new], ignore_index=True))
    return new


_AT_HALF = re.compile(r"\((Halftime|0\.0 - 2nd|End of 2nd)", re.I)


def halftime_bets(day: str, snap: pd.DataFrame, audit: pd.DataFrame, quotes=dk_now, games=None) -> pd.DataFrame:
    """Size and log halftime overs (user OK Jan 1). Every rule is in the module docstring; each dropped line is printed.
    `snap` is a halftime snapshot, `audit` the pick-auditor's verdicts on it: only a KEEP is bet."""
    from . import live as L
    from .halftime import _game_key
    df = challenge.load()
    st, rec, none = status(df, day), halftime_record(df), df.iloc[0:0]
    if day < HT_START or st["state"] != "on":
        return print(f"no halftime bets: {st}") or none
    if not rec["on"]:
        return print(f"halftime bets are off: {rec['won']}-{rec['lost']}, ${rec['profit']:+.2f} after {rec['n']} "
                     "(the review the user agreed to on Jan 1)") or none
    mine = df[df.date == day]
    room = HT_MAX - int(is_halftime(mine).sum())
    if room <= 0:
        return print(f"no halftime bets: {HT_MAX} already today") or none
    board = L.halftime_playbook(snap)
    c = board[board.ht_caution.astype(bool)] if len(board) else board
    keep = {(_norm(a.player), a.stat, float(a.line)) for a in audit.itertuples(index=False)
            if str(a.verdict).strip().upper() == "KEEP" and a.side == "over"}
    now = {f"{g['away']} @ {g['home']}": int(g.get("period", 0) or 0) for g in (L.live_games() if games is None else games)}
    bet_games = set(mine[is_halftime(mine)].game)
    players = {_norm(x) for x in mine.player}
    open_risk = float(pd.to_numeric(df[df.status == "pending"].stake, errors="coerce").sum())
    rows, seen = [], {}
    for r in c.to_dict("records"):
        g, k = _game_key(r["game"]), (_norm(r["player"]), r["stat"], float(r["line"]))
        name, why = f"{r['player']} {r['stat']} over {r['line']:g}", None
        if len(rows) >= room:
            break
        if not _AT_HALF.search(str(r["game"])):
            why = "the snapshot isn't from the actual half"
        elif k not in keep:
            why = "no KEEP from the pick-auditor"
        elif g in bet_games:
            why = f"already a halftime bet on {g}"
        elif k[0] in players:
            why = "already a bet on him today"
        elif now.get(g, 0) != 2:
            why = "the 3rd quarter has started" if now.get(g, 0) > 2 else "the game isn't live"
        if why:
            print(f"dropped {name}: {why}")
            continue
        if g not in seen:
            seen[g] = quotes(g)
        q = seen[g]
        q = q[(q.player.map(_norm) == k[0]) & (q.stat == r["stat"]) & (q.line == r["line"])] if len(q) else q
        price = float(q.over.iloc[0]) if len(q) and pd.notna(q.over.iloc[0]) else np.nan
        floor = worst_price(r["model_over"] - L.LIVE_MIN_EDGE)
        ok = pd.notna(price) and L.lead_caution({**r, "over": price, "edge_over": r["model_over"] - implied_prob(price)})
        if not ok:
            print(f"dropped {name}: DK was {r['over']:+.0f}, now "
                  + (f"{price:+.0f} (needs {floor:+d} or better, and not +111 to +150)" if pd.notna(price) else "the line is gone"))
            continue
        s = min(stake(st["bankroll"], price, HT_STAKE_F), np.floor(st["bankroll"] - open_risk))
        if s < 1:
            continue
        open_risk += s
        bet_games.add(g), players.add(k[0])
        rows.append(dict(date=day, sport="nba", game=g, player=r["player"], stat=r["stat"], side="over", line=r["line"],
                         price=price, stake=s, status="pending", why=(
                             f"{HT_TAG}: team up {L.team_lead_of(r):.0f}, has {r['now']:g}, needs {r['need']:g}; live model "
                             f"{r['model_over']:.1%} vs DK {price:+.0f} ({implied_prob(price):.1%}); no bet below {floor:+d}")))
    return _log(df, pd.DataFrame(rows).reindex(columns=challenge.COLS), day) if rows else none


def latest_snapshot(day: str):
    fs = sorted((config.HISTORY_DIR / "consensus").glob(f"nba_{day}T*.csv"))
    return fs[-1] if fs else None


def espn_box(game: str, day: str) -> tuple[bool, dict]:
    """(is it final, {(player, stat): value}) for one game from ESPN's box score."""
    from .sources.espn import get_json
    base = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
    stats, out = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PT": "3pm"}, {}
    for e in get_json(f"{base}/scoreboard", {"dates": day.replace("-", "")}).get("events", []):
        t = {c["homeAway"]: c["team"]["abbreviation"] for c in e["competitions"][0]["competitors"]}
        if game != f"{t.get('away')} @ {t.get('home')}":
            continue
        if not e["status"]["type"].get("completed"):
            return False, {}
        for tm in get_json(f"{base}/summary", {"event": e["id"]})["boxscore"]["players"]:
            for a in tm["statistics"][0]["athletes"]:
                if a.get("stats"):
                    d = dict(zip(tm["statistics"][0]["labels"], a["stats"]))
                    out.update({(_norm(a["athlete"]["displayName"]), s): float(str(d[k]).split("-")[0])
                                for k, s in stats.items() if k in d})
        return bool(out), out
    return False, {}


def grade_final(day: str, game: str | None = None) -> pd.DataFrame | None:
    """Grade the day's pending bets as their games end (user, Dec 30: "Why isn't challenge account updated yet?"), or only
    `game`'s. None while any of them is still playing (the finished ones are graded); the morning run grades anything left."""
    from . import tracker

    def rows():
        d = challenge.load()
        return d[(d.date == day) & (d.sport == "nba") & ((d.game == game) if game else True)]
    todo = rows()
    todo = sorted(set(todo[todo.status == "pending"].game))
    over, out = set(), {}
    for g in todo:
        done, box = espn_box(g, day)
        if done:
            over.add(g), out.update(box)
    if over:
        saved = tracker._nba_finals, tracker.final_games
        tracker._nba_finals, tracker.final_games = (lambda d: out), (lambda sport, d: over if d == day else set())
        try:
            challenge.grade()
        finally:
            tracker._nba_finals, tracker.final_games = saved
    return rows() if len(over) == len(todo) else None


def tip_of(day: str, game: str) -> pd.Timestamp | None:
    """A game's tip from the day's shortlist or, for a halftime bet, the day's consensus snapshots."""
    for f in [DIR / f"{day}.csv", *sorted((config.HISTORY_DIR / "consensus").glob(f"nba_{day}T*.csv"))]:
        if f.exists():
            c = pd.read_csv(f)
            t = pd.to_datetime(c[c.game == game].commence, utc=True) if "commence" in c and len(c) else []
            if len(t):
                return t.iloc[0]
    return None


def overdue(now: pd.Timestamp | None = None) -> str:
    """MISTAKES #87: a pending bet whose game tipped more than OVER_MIN minutes ago should be graded by now. `status` and
    every halftime snapshot print it."""
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    df = challenge.load()
    for r in df[df.status == "pending"].itertuples(index=False):
        t = tip_of(r.date, r.game)
        if t is not None and now > t + pd.Timedelta(minutes=OVER_MIN):
            return (f"GRADE THE FUN-MODE BET: {r.game} ({r.player}) should be over and the bet is still pending. "
                    f"`python -m sportsedge.funmode final {r.date}`, then tell the user (MISTAKES #87)")
    return ""


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(status(day=pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d")))
        print("halftime bets:", halftime_record())
        if overdue():
            print(overdue())
    elif cmd == "shortlist":
        day = sys.argv[2]
        f = sys.argv[3] if len(sys.argv) > 3 else latest_snapshot(day)
        if f is None:
            sys.exit(f"no NBA consensus snapshot for {day}: run `python -m sportsedge.consensus nba` first")
        snap = pd.read_csv(f)
        tip = pd.to_datetime(snap.commence, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        c = candidates(snap[tip == day], pd.Timestamp.now(tz="UTC"))
        DIR.mkdir(parents=True, exist_ok=True)
        c.head(SHORTLIST).to_csv(DIR / f"{day}.csv", index=False)
        print(f"{len(c)} qualifying sides from {f}; top {min(len(c), SHORTLIST)} -> history/fun/{day}.csv")
        print(c.head(SHORTLIST).drop(columns=["sport", "commence"]).to_string(index=False) if len(c) else "none")
        for r in c.head(SHORTLIST).to_dict("records"):
            if fair_source(r).startswith("Pinnacle alone"):
                print(f"  {r['player']} {r['stat']} {r['side']} {r['line']}: fair {r['fair']:.1%} is {fair_source(r)}")
    elif cmd == "select":
        day = sys.argv[2]
        c = pd.read_csv(DIR / f"{day}.csv")
        if c.empty:
            sys.exit("no bets: no side qualifies on the shortlist")
        gate = pd.read_csv(config.HISTORY_DIR / "preflight" / f"{day}-extra-{day}.csv")
        skip = [_norm(x) for x in sys.argv[3:] if not x.startswith("--")]        # sides the pick-auditor holds or drops
        c = c[~c.player.map(_norm).isin(skip)]
        if not pregame(challenge.load(), day).any():
            c = confirm(c, status(day=day)["bankroll"], gate)
        new = select(day, c, gate)
        print(status(day=day))
        print(new[["id", "game", "player", "stat", "side", "line", "price", "stake", "status", "why"]].to_string(index=False)
              if len(new) else "no bets")
        if len(new):
            tip = pd.to_datetime(c[c.game == new.game.iloc[0]].commence.iloc[0], utc=True)
            print(f"send_later at {tip + pd.Timedelta(minutes=140):%Y-%m-%dT%H:%MZ}: `python -m sportsedge.funmode final {day} \"{new.game.iloc[0]}\"` "
                  "in the background with the tool's limit at 7,200,000 ms (the default is 30 minutes), then the dashboard row, "
                  "day row, commit and a one-line message")
    elif cmd == "halftime":     # after `python -m sportsedge.halftime half <teams> --tag <tag>` and the pick-auditor
        day, tag, audit = sys.argv[2:5]
        new = halftime_bets(day, pd.read_csv(config.ROOT / "data" / f"nba_live_{day}_{tag}.csv"), pd.read_csv(audit))
        print(status(day=day))
        print(new[["id", "game", "player", "stat", "side", "line", "price", "stake", "why"]].to_string(index=False)
              if len(new) else "no halftime bet")
        docs = challenge.dashboard_docs()["bets"]
        for r in new.itertuples(index=False):
            k = f"data/challenge/bets/{r.id}"
            print("dashboard:", json.dumps({k: docs[k]}, default=float))
            print(f"send_later in 65 minutes: `python -m sportsedge.funmode final {day} \"{r.game}\"` in the background")
    elif cmd == "final":        # waits for the game(s) to end (up to 100 minutes), then grades
        day, game = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else None)
        for _ in range(100):
            try:
                g = grade_final(day, game)
            except Exception as e:
                g = print(f"not graded yet ({type(e).__name__}), trying again")
            if g is not None:
                print(g[["id", "player", "stat", "side", "line", "final", "status", "profit"]].to_string(index=False))
                print(status(day=day))
                break
            time.sleep(60)
        else:
            print("the game isn't final after 100 minutes: check it by hand")
