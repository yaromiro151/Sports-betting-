"""News-speed test (user OK Dec 27): when a regular is ruled out or cleared, is DraftKings slow to move? PAPER ONLY.

The user bets only on DraftKings, so the other books are used to see whether DK is late, not to bet there.

`watch` polls two free sources, ESPN's injury list (every minute) and the official NBA injury report (each 15-minute
issue as it appears). When a 20+ minute player's play status flips for a game that hasn't started, it pulls that game's
props at all 8 books in one call (4 credits): at once, +3 and +10 minutes, and 5 minutes before the tip. Everything is
saved to history/newslag/. Nothing is bet and no alert goes to the user while this is a test.

Rules fixed before any data (Dec 27):
- T1, main: at the first pull after the news, a DK side at least 2 points better than fair (the average of Pinnacle and
  3+ other books at DK's line, as in fun mode). $1 paper bet per player, stat and game.
- T2: a fresh absence of a 25+ minute regular (he played one of the team's last 2 games), and a 20+ minute teammate's
  points, rebounds or assists line that DK hasn't moved since the last pull before the news (same line, price within
  10 cents). $1 on the over.
- Also recorded: whether the price was still there at +3 minutes (a person has to place it), and DK's no-vig price at
  the last pull against the price taken.
- Judge T1 at 150 bets or on Jan 17, 2027, whichever is first. Keep going only if the return and the closing-price test
  are both positive. Otherwise stop.

    python -m sportsedge.newslag watch 1.95     # hours; run it in the background, restart until the last tip
    python -m sportsedge.newslag grade          # morning review
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from . import config
from .consensus import BOOKS, SHARP, compare
from .newsfeed import ET, UA, name_key, parse_report, pdf_text, report_url
from .pricing import decimal, implied_prob
from .props import _norm

DIR = config.HISTORY_DIR / "newslag"
EVENTS, STATE = DIR / "events.csv", config.DATA_DIR / "newslag_state.json"
MIN_REG, FOLLOW_UP, CLOSE_MIN = 20, (0, 3, 10), 5
DAY_CREDITS, CALL_COST = 240, 4
STATE_MAX_AGE_MIN = 20
EDGE, T2_MIN, PRICE_BAND, MIN_BOOKS = 0.02, 25, 10, 3
JUDGE_N, JUDGE_BY = 150, "2027-01-17"
OUT_ST = {"out", "doubtful", "suspension", "injured reserve"}
Q_ST = {"questionable", "day-to-day"}
ECOLS = ["day", "ts", "source", "game", "event_id", "commence", "team", "player", "old", "new", "avg_min", "fresh"]


def play_class(status) -> str:
    s = str(status or "").strip().lower()
    return "out" if s in OUT_ST else "q" if s in Q_ST else "in"


def flips(prev: dict, cur: dict, known: dict, listed_only: bool) -> list[tuple[str, str, str]]:
    """[(key, old, new)]: players whose class changed on this source and differs from what any source already said.
    `known` ({key: class}) is updated. listed_only: a player missing from this source says nothing (the official report,
    where a team may not have filed yet); on ESPN a player who drops off the list is cleared. "Questionable" isn't a
    trigger: it doesn't settle whether he plays."""
    out = []
    keys = set(cur) if listed_only else set(cur) | set(prev)
    for k in sorted(keys):
        new, was = cur.get(k, "in"), prev.get(k, None if listed_only else "in")
        if new == was:
            continue
        old = known.get(k, "in")
        known[k] = new
        if new != "q" and new != old:
            out.append((k, old, new))
    return out


def merge_known(espn: dict, official: dict) -> dict:
    """The starting picture: the official report where it lists a player, else ESPN. ESPN lists some questionable
    players as Out (23 of 33 such players played, Dec 27 review); starting them as out would miss a later ruling."""
    return {**espn, **official}


def espn_classes() -> dict:
    from .props import load_injuries
    d = load_injuries()
    return {name_key(p): play_class(s) for p, s in zip(d.player, d.status)}


def official_classes(day: str, t: datetime) -> dict | None:
    """The report issued at t's 15-minute mark; None when it isn't up yet."""
    try:
        r = requests.get(report_url(t), headers=UA, timeout=20)
    except requests.RequestException:
        return None
    if r.status_code != 200 or r.content[:4] != b"%PDF":
        return None
    d = parse_report(pdf_text(r.content))
    d = d[d.player.notna() & (d.gdate == day)]
    return {k: play_class(s) for k, s in zip(d.key, d.status)}


def regulars(box: pd.DataFrame) -> dict:
    """{name key: (player, team, usual minutes, fresh)}. fresh = he played one of his team's last 2 games."""
    from .preflight import regular_minutes
    out = {}
    box = box.sort_values("game_date")
    last2 = {t: set(sorted(g.game_date.unique())[-2:]) for t, g in box.groupby("team")}
    for _, g in box.groupby(box.player.map(_norm)):
        m = regular_minutes(g)
        if m >= MIN_REG:
            t = g.team.iloc[-1]
            out[name_key(g.player.iloc[-1])] = (g.player.iloc[-1], t, round(float(m), 1),
                                                g.game_date.max() in last2[t])
    return out


def pull(event: dict, tag: str, now: datetime) -> tuple[pd.DataFrame, int]:
    """One call, 8 books, 4 markets. Returns (rows, credits spent)."""
    from .sources import oddsapi as O
    r = requests.get(f"{O.BASE}/events/{event['id']}/odds", timeout=30, params=dict(
        apiKey=O._key(), bookmakers=",".join(BOOKS + [SHARP]), markets=",".join(O.MARKETS), oddsFormat="american"))
    cost = int(float(r.headers.get("x-requests-last") or CALL_COST))
    if r.status_code != 200:
        return pd.DataFrame(), cost
    rows = []
    for b in r.json().get("bookmakers", []):
        for m in b["markets"]:
            sides: dict = {}
            for o in m["outcomes"]:
                sides.setdefault((o["description"], o.get("point")), {})[o["name"]] = o["price"]
            for (p, ln), s in sides.items():
                rows.append(dict(ts=now.strftime("%Y-%m-%dT%H:%M:%SZ"), tag=tag, event_id=event["id"], game=event["game"],
                                 commence=event["commence_time"], book=b["key"], upd=m.get("last_update"), player=p,
                                 stat=O.MARKETS[m["key"]], line=ln, over=s.get("Over"), under=s.get("Under")))
    return pd.DataFrame(rows), cost


def _append_quotes(d: pd.DataFrame, day: str) -> None:
    if d.empty:
        return
    f = DIR / f"quotes_{day}.csv.gz"
    with gzip.open(f, "at") as h:                       # gzip members concatenate; pandas reads them as one file
        d.to_csv(h, header=not f.exists() or f.stat().st_size == 0, index=False)


def _load_state(now: datetime, day: str) -> dict | None:
    if not STATE.exists():
        return None
    s = json.loads(STATE.read_text())
    age = (now - datetime.fromisoformat(s["ts"])).total_seconds() / 60
    return s if s.get("day") == day and age <= STATE_MAX_AGE_MIN else None


def _carried(day: str, games: list[dict]) -> tuple[int, list]:
    """(credits spent today, pulls still owed) from the last watcher, however old its status picture is."""
    if not STATE.exists():
        return 0, []
    s = json.loads(STATE.read_text())
    if s.get("day") != day:
        return 0, []
    by_id = {g["id"]: g for g in games}
    return int(s.get("spent", 0)), [(datetime.fromisoformat(t), by_id[i], tag) for t, i, tag in s.get("queue", [])
                                    if i in by_id]


def watch(hours: float, poll_s: int = 60) -> None:
    from .props import load_boxscores
    from .sources import oddsapi as O
    utc = lambda: datetime.now(timezone.utc)
    start = utc()
    day = start.astimezone(ET).strftime("%Y-%m-%d")
    DIR.mkdir(parents=True, exist_ok=True)
    games = []
    for e in O.events():
        t = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
        if t.astimezone(ET).strftime("%Y-%m-%d") == day and t > start:
            a, h = (O.TEAM_ABBR.get(e[k], e[k]) for k in ("away_team", "home_team"))
            games.append({**e, "t": t, "game": f"{a} @ {h}", "teams": {a, h}})
    if not games:
        print("no NBA games left to watch today")
        return
    regs = regulars(load_boxscores(2027))
    st = _load_state(start, day)
    spent, queue = _carried(day, games)
    if st:
        espn, off, known = st["espn"], st["official"], st["known"]
    else:                                              # first look today: the current picture is the baseline, not news
        espn, off = espn_classes(), {}
        for back in range(8):
            got = official_classes(day, start - timedelta(minutes=15 * back))
            if got is not None:
                off = got
                break
        known = merge_known(espn, off)
    seen_report, closing, n_news = None, {q[1]["id"] for q in queue if q[2] == "close"}, 0
    last_tip = max(g["t"] for g in games)
    stop = min(start + timedelta(hours=hours), last_tip)
    print(f"{start:%H:%M}Z watching {len(games)} games to {stop:%H:%M}Z (last tip {last_tip:%H:%M}Z), {spent} credits used")
    while utc() < stop:
        now = utc()
        found = []
        try:
            cur = espn_classes()
            if len(cur) >= 0.7 * max(len(espn), 1):       # a half-empty answer isn't news
                found += [("espn", *x) for x in flips(espn, cur, known, False)]
                espn = cur
        except Exception as ex:
            print(f"{now:%H:%M}Z espn failed: {type(ex).__name__}")
        mark = report_url(now)
        if mark != seen_report:
            try:
                cur = official_classes(day, now)
            except Exception as ex:
                cur = None
                print(f"{now:%H:%M}Z official report failed: {type(ex).__name__}")
            if cur is not None:
                seen_report = mark
                found += [("official", *x) for x in flips(off, cur, known, True)]
                off = {**off, **cur}
        rows = []
        for src, k, old, new in found:
            if k not in regs:
                continue
            who, team, mins, fresh = regs[k]
            g = next((g for g in games if team in g["teams"] and g["t"] > now), None)
            if g is None:
                continue
            rows.append(dict(day=day, ts=now.strftime("%Y-%m-%dT%H:%M:%SZ"), source=src, game=g["game"], event_id=g["id"],
                             commence=g["commence_time"], team=team, player=who, old=old, new=new, avg_min=mins,
                             fresh=fresh))
            print(f"{now:%H:%M}Z {src}: {who} ({team}, {mins:.0f} min) {old} -> {new} | {g['game']}")
            for i in FOLLOW_UP:
                at = now + timedelta(minutes=i)
                if at < g["t"] and not any(q[1]["id"] == g["id"] and abs((q[0] - at).total_seconds()) < 60 for q in queue):
                    queue.append((at, g, f"news+{i}"))
            if g["id"] not in closing:
                closing.add(g["id"])
                queue.append((max(now, g["t"] - timedelta(minutes=CLOSE_MIN)), g, "close"))
        if rows:
            n_news += len(rows)
            pd.DataFrame(rows, columns=ECOLS).to_csv(EVENTS, mode="a", header=not EVENTS.exists(), index=False)
        due = [q for q in queue if q[0] <= utc()]
        queue = [q for q in queue if q[0] > utc()]
        for _, g, tag in due:
            if spent + CALL_COST > DAY_CREDITS or utc() >= g["t"]:
                print(f"{utc():%H:%M}Z skipped a pull ({g['game']} {tag}): {'budget' if utc() < g['t'] else 'started'}")
                continue
            try:
                d, cost = pull(g, tag, utc())
                spent += cost
                _append_quotes(d, day)
            except requests.RequestException as ex:
                print(f"{utc():%H:%M}Z pull failed: {type(ex).__name__}")
        # pulls still owed (mostly the closing ones) carry over to the next watcher
        STATE.write_text(json.dumps(dict(day=day, ts=utc().isoformat(), espn=espn, official=off, known=known, spent=spent,
                                         queue=[(q[0].isoformat(), q[1]["id"], q[2]) for q in queue])))
        time.sleep(max(1.0, poll_s - (utc() - now).total_seconds()))
    print(f"{utc():%H:%M}Z done: {n_news} news items, {spent} credits today; "
          f"{'last tip reached' if utc() >= last_tip else 'RESTART: games left'}")


# ---------- grading ----------

def _baseline(day: str, event_id: str, before: pd.Timestamp) -> pd.DataFrame:
    """DK's last saved prices for the game before the news: this test's own pulls and the full-book snapshots."""
    fr = []
    f = DIR / f"quotes_{day}.csv.gz"
    if f.exists():
        fr.append(pd.read_csv(f))
    for b in sorted((config.HISTORY_DIR / "books").glob(f"nba_{day}T*.csv.gz")):
        fr.append(pd.read_csv(b))
    if not fr:
        return pd.DataFrame()
    q = pd.concat(fr, ignore_index=True)
    q = q[(q.event_id == event_id) & (q.book == "draftkings")]
    q = q.assign(t=pd.to_datetime(q.ts, utc=True, format="ISO8601"))
    q = q[q.t < before]
    return q[q.t == q.t.max()]


def paper_bets(ev: pd.DataFrame, quotes: pd.DataFrame, regs: dict, baseline=_baseline) -> pd.DataFrame:
    """T1 and T2 bets for one day. One per rule, player, stat and game: the first news that qualifies."""
    out = []
    q = quotes.assign(t=pd.to_datetime(quotes.ts, utc=True))
    for e in ev.assign(t=pd.to_datetime(ev.ts, utc=True)).sort_values("t").itertuples(index=False):
        g = q[(q.event_id == e.event_id) & (q.t >= e.t)]
        if g.empty:
            continue
        times = sorted(g.t.unique())
        first = g[g.t == times[0]]
        if (times[0] - e.t).total_seconds() > 180:
            continue                                                  # no pull at the news (budget or a gap)
        later = g[(g.t >= times[0] + pd.Timedelta(minutes=2)) & (g.book == "draftkings")]
        plus3 = later[later.t == later.t.min()].set_index(["player", "stat"]) if len(later) else None
        close = g[(g.t == times[-1]) & (g.book == "draftkings")].set_index(["player", "stat", "line"]) \
            if len(times) > 1 else None

        def add(rule, r, side, fair):
            price = getattr(r, side)
            still = clv = np.nan
            if plus3 is not None:
                x = plus3.loc[[(r.player, r.stat)]] if (r.player, r.stat) in plus3.index else None
                still = float(x is not None and ((x.line == r.line) & (x[side] >= price)).any())
            if close is not None and (r.player, r.stat, r.line) in close.index:
                x = close.loc[[(r.player, r.stat, r.line)]].iloc[0]
                if pd.notna(x.over) and pd.notna(x.under):
                    po, pu = implied_prob(x.over), implied_prob(x.under)
                    clv = (po if side == "over" else pu) / (po + pu) - implied_prob(price)
            out.append(dict(rule=rule, day=e.day, news_ts=e.ts, source=e.source, game=e.game, news=f"{e.player} {e.old}->{e.new}",
                            fresh=e.fresh, player=r.player, stat=r.stat, side=side, line=r.line, price=price,
                            fair=fair, still_there=still, clv=clv))

        c = compare(first.drop(columns=["t", "ts", "tag", "upd"]))
        if len(c):
            books = c.cons_over.where(c.n_books.fillna(0) >= MIN_BOOKS)
            for r, b in zip(c.itertuples(index=False), books):
                reads = [x for x in (r.sharp_over, b) if pd.notna(x)]
                if not reads or pd.isna(r.over) or pd.isna(r.under) or _norm(r.player) == _norm(e.player):
                    continue
                fo = float(np.mean(reads))
                for side, f in (("over", fo), ("under", 1 - fo)):
                    if f - implied_prob(getattr(r, side)) >= EDGE:
                        add("T1", r, side, round(f, 4))
        if e.new == "out" and bool(e.fresh) and e.avg_min >= T2_MIN:
            base = baseline(e.day, e.event_id, e.t)
            base = base.drop_duplicates(["player", "stat"]).set_index(["player", "stat"]) if len(base) else base
            for r in first[(first.book == "draftkings") & first.stat.isin(["pts", "reb", "ast"])].itertuples(index=False):
                reg = regs.get(name_key(r.player))
                if reg is None or reg[1] != e.team or _norm(r.player) == _norm(e.player) or pd.isna(r.over) \
                        or not len(base) or (r.player, r.stat) not in base.index:
                    continue
                b = base.loc[(r.player, r.stat)]
                cents = lambda p: p - 100 if p > 0 else p + 100
                if b.line == r.line and pd.notna(b.over) and abs(cents(b.over) - cents(r.over)) <= PRICE_BAND:
                    add("T2", r, "over", np.nan)
    d = pd.DataFrame(out)
    return d.drop_duplicates(["rule", "game", "player", "stat"]) if len(d) else d


def grade() -> pd.DataFrame:
    from .props import load_boxscores
    if not EVENTS.exists():
        return pd.DataFrame()
    ev = pd.read_csv(EVENTS)
    box = load_boxscores(2027)
    fin = {(d, _norm(p)): r for d, p, r in zip(box.game_date, box.player, box.to_dict("records"))}
    days, out = set(box.game_date), []
    for day, e in ev.groupby("day"):
        f = DIR / f"quotes_{day}.csv.gz"
        if day not in days or not f.exists():
            continue
        out.append(paper_bets(e, pd.read_csv(f), regulars(box[box.game_date < day])))
    d = pd.concat([x for x in out if len(x)], ignore_index=True) if any(len(x) for x in out) else pd.DataFrame()
    if d.empty:
        return d
    d["actual"] = [fin.get((a, _norm(p)), {}).get(s, np.nan) for a, p, s in zip(d.day, d.player, d.stat)]
    ok = d.actual.notna() & (d.actual != d.line)
    won = np.where(d.side == "over", d.actual > d.line, d.actual < d.line)
    d["profit"] = np.where(ok, np.where(won, d.price.map(decimal) - 1, -1.0), np.nan)
    d.to_csv(DIR / "paper_bets.csv", index=False)
    return d


def report(d: pd.DataFrame) -> str:
    if d.empty:
        return "news-speed test: no paper bets yet"
    lines = []
    for rule, g in d.groupby("rule"):
        x = g[g.profit.notna()]
        lines.append(f"{rule}: {len(x)} graded, hit {(x.profit > 0).mean():.1%}, return {x.profit.mean():+.1%}, close vs price "
                     f"{g.clv.mean():+.1%} ({g.clv.notna().sum()}), still there at +3 min {g.still_there.mean():.0%}")
    return "\n".join(lines) + f"\n(judge T1 at {JUDGE_N} bets or {JUDGE_BY})"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "grade"
    if cmd == "watch":
        watch(float(sys.argv[2]) if len(sys.argv) > 2 else 1.95)
    elif cmd == "grade":
        if EVENTS.exists():
            print("news items by day:", pd.read_csv(EVENTS).groupby("day").size().to_dict())
        print(report(grade()))
