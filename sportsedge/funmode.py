"""Fun mode for the Challenge Account (user OK Dec 27): $443 to $1,500 by Feb 27, 2027, or lose it all.

No edge is claimed. My NBA/NFL prop model has none (reviews to Dec 26) and neither does betting DK's lagging prices
(history/analysis/dk-lag-2026-12-27). Fun mode bets where DK takes the smallest cut and sizes the bets to have a real
chance at the goal: with no edge, small bets can't get there, they just pay DK's margin more often.

- NBA props only (against Pinnacle NBA was +2%, NFL -20%), one single a day.
- A side qualifies when DK's price is at least fair by the other books at DK's line. Fair = the average of Pinnacle and
  the 3+ other US books (either alone will do); when both price it, neither may be worse than -1%.
- DK price -150 to +130. Best edge first.
- Preflight still runs. News and role problems (its INFORMATION BLOCKs and any WAIT) drop a pick; caution-only BLOCKs
  (bet-type switches, raw edge, rule, the 1.5% bar) are about the model and don't apply.
- Stake: STAKE_F of the balance, never more than the goal needs. No drawdown brake. No top-ups.
- Stops at the goal, below MIN_BANK, or after END.
- Why one bigger bet: simulated for 62 days at -3% a bet, 1 a day at 25-30% reaches the goal more often than 2 a day at
  20% for about the same risk of going broke (fewer bets pay less margin). 2% stakes never got there.
- On the saved midday snapshots (Dec 4-25) the day's top side went 6-12: small sample, and no sign of an edge.

    python -m sportsedge.funmode status
    python -m sportsedge.funmode shortlist <day> [snapshot.csv]    # -> history/fun/<day>.csv
    python -m sportsedge.preflight <day> --csv history/fun/<day>.csv
    python -m sportsedge.funmode select <day> ["Held Player" ...]  # looks at DK again, logs to history/challenge_bets.csv
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

from . import challenge, config
from .pricing import decimal, implied_prob
from .props import _norm

START, END, GOAL, MIN_BANK = "2026-12-27", "2027-02-27", 1500.0, 10.0
STAKE_F, MAX_BETS = 0.25, 1
MIN_EDGE, WORST_READ, MIN_BOOKS = 0.0, -0.01, 3
PRICE_LO, PRICE_HI = -150, 130
SHORTLIST = 14
OVER_MIN = 150                        # tip to final, with some room (`overdue`)
TAG = "Fun mode"                      # `why` starts with it: learn.py leaves these bets out of the model's record
DIR = config.HISTORY_DIR / "fun"


def status(df: pd.DataFrame | None = None, day: str | None = None) -> dict:
    bank = challenge.bankroll(df)
    state = ("goal" if bank >= GOAL else "bust" if bank < MIN_BANK else "ended" if day and day > END else "on")
    return dict(bankroll=bank, goal=GOAL, end=END, state=state, stake=stake(bank))


def stake(bank: float, price: float = -110) -> float:
    """STAKE_F of the balance in whole dollars, capped at what the goal still needs at this price."""
    if bank < MIN_BANK or bank >= GOAL:
        return 0.0
    need = np.ceil((GOAL - bank) / (decimal(price) - 1))
    return float(min(max(1.0, round(STAKE_F * bank)), need, np.floor(bank)))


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
    """Pick, size and log the day's bets in the Challenge ledger (once a day)."""
    df = challenge.load()
    if (df.date == day).any():
        return df[df.date == day]
    if (df.status == "pending").any():
        raise RuntimeError("grade the pending Challenge bets first: the stake depends on the balance")
    st = status(df, day)
    if day < START or st["state"] != "on":
        print(f"fun mode is not betting: {st}")
        return df.iloc[0:0]
    new = pd.DataFrame([{**r, "date": day, "status": "pending", "why":
                         f"{TAG}: DK {r['price']:+.0f} ({implied_prob(r['price']):.1%}) vs {r['fair']:.1%} fair at "
                         f"{fair_source(r)}; no bet below {worst_price(r['fair']):+d}"} for r in choose(c, st["bankroll"], gate)]).reindex(columns=challenge.COLS)
    if len(new):
        new["id"] = [f"{day}-{i + 1}" for i in range(len(new))]
        challenge.save(pd.concat([df, new], ignore_index=True))
    return new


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


def grade_final(day: str) -> pd.DataFrame | None:
    """Grade the day's pending bet right after its game (user, Dec 30: "Why isn't challenge account updated yet?").
    None while the game is on; the morning run grades anything left."""
    from . import tracker
    df = challenge.load()
    mine = df[(df.date == day) & (df.sport == "nba")]
    todo = mine[mine.status == "pending"]
    if todo.empty:
        return mine
    done, out = espn_box(todo.game.iloc[0], day)
    if not done:
        return None
    saved = tracker._nba_finals, tracker.final_games
    tracker._nba_finals, tracker.final_games = (lambda d: out), (lambda sport, d: {todo.game.iloc[0]} if d == day else set())
    try:
        challenge.grade()
    finally:
        tracker._nba_finals, tracker.final_games = saved
    df = challenge.load()
    return df[(df.date == day) & (df.sport == "nba")]


def overdue(now: pd.Timestamp | None = None) -> str:
    """MISTAKES #87: a pending bet whose game tipped more than OVER_MIN minutes ago should be graded by now. `status` and
    every halftime snapshot print it."""
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    df = challenge.load()
    for r in df[df.status == "pending"].itertuples(index=False):
        f = DIR / f"{r.date}.csv"
        c = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=CAND_COLS)
        t = pd.to_datetime(c[c.game == r.game].commence, utc=True)
        if len(t) and now > t.iloc[0] + pd.Timedelta(minutes=OVER_MIN):
            return (f"GRADE THE FUN-MODE BET: {r.game} ({r.player}) should be over and the bet is still pending. "
                    f"`python -m sportsedge.funmode final {r.date}`, then tell the user (MISTAKES #87)")
    return ""


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(status(day=pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d")))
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
        if not (challenge.load().date == day).any():
            c = confirm(c, status(day=day)["bankroll"], gate)
        new = select(day, c, gate)
        print(status(day=day))
        print(new[["id", "game", "player", "stat", "side", "line", "price", "stake", "status", "why"]].to_string(index=False)
              if len(new) else "no bets")
        if len(new):
            tip = pd.to_datetime(c[c.game == new.game.iloc[0]].commence.iloc[0], utc=True)
            print(f"send_later at {tip + pd.Timedelta(minutes=140):%Y-%m-%dT%H:%MZ}: `python -m sportsedge.funmode final {day}` "
                  "in the background with the tool's limit at 7,200,000 ms (the default is 30 minutes), then the dashboard row, "
                  "day row, commit and a one-line message")
    elif cmd == "final":        # waits for the game to end (up to 100 minutes), then grades it
        day = sys.argv[2]
        for _ in range(100):
            try:
                g = grade_final(day)
            except Exception as e:
                g = print(f"not graded yet ({type(e).__name__}), trying again")
            if g is not None:
                print(g[["id", "player", "stat", "side", "line", "final", "status", "profit"]].to_string(index=False))
                print(status(day=day))
                break
            time.sleep(60)
        else:
            print("the game isn't final after 100 minutes: check it by hand")
