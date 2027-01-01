"""Shadow news signal (user OK Dec 15): the official NBA injury report and Rotowire's lineups and
projected minutes, logged next to ESPN's status. Nothing here feeds pricing or bets. Each morning the
review grades it (did the player play, his real minutes); after 100+ graded rows we decide whether it
earns a place in the model.

Run:  python -m sportsedge.newsfeed snapshot [YYYY-MM-DD]
      python -m sportsedge.newsfeed grade YYYY-MM-DD
"""
from __future__ import annotations

import io
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from .usage import NBA_TEAM_NAMES

ET = ZoneInfo("America/New_York")
REPORT_URL = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{hh:02d}_{mm:02d}{ap}.pdf"
LINEUPS_URL = "https://www.rotowire.com/basketball/nba-lineups.php"
MINUTES_URL = "https://www.rotowire.com/basketball/projected-minutes.php"
UA = {"User-Agent": "Mozilla/5.0"}
ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "history" / "shadow_news.csv"
GRADED = ROOT / "history" / "shadow_news_graded.csv"
STATUSES = ("Out", "Doubtful", "Questionable", "Probable", "Available")
# Dec 24 review: the report prints two-way and assigned players as "Available GLeague-Two-Way" or "Available
# GLeague-OnAssignment". They rarely play (Dec 23: 7 of the 8 Available rows that didn't play; Dec 15-23: 1 of 13
# played), so the morning grade shows them apart from the rotation.
GLEAGUE = re.compile(r"G\s*League", re.I)
COLS = ["ts_utc", "day", "source", "report", "gdate", "game", "team", "player", "key", "status", "reason",
        "starter", "pct_play", "proj_min"]
# Rotowire abbreviations that differ from ours (ESPN's)
RW_ABBR = {"SAS": "SA", "GSW": "GS", "NYK": "NY", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH", "PHO": "PHX"}
_SUFFIX = re.compile(r"(iii|ii|iv|jr|sr)$")
# "first last" in plain letters -> the box score's name, where the two differ (MISTAKES #90; DraftKings' are in
# props.NICKNAMES). `same_man` prints the next one.
SPELLINGS = {"christopher cenac": "Chris Cenac", "yanickonan niederhauser": "Yanic Konan Niederhauser"}
NOT_THE_SAME = {"jordanmiller"}   # shares a team and last name with a player in the box (Baba Miller); looked up Jan 1


def _letters(s: str) -> str:
    return re.sub(r"[^a-z]", "", str(s).lower())


def name_key(name: str) -> str:
    """One key for 'De'Aaron Fox', 'Fox,De'Aaron' and 'HolmesII,DaRon' / 'DaRon Holmes II'."""
    name = str(name).strip()
    if "," in name:
        last, first = name.split(",", 1)
    else:
        parts = name.split()
        first, last = (parts[0], " ".join(parts[1:])) if len(parts) > 1 else ("", name)
    from .props import NICKNAMES
    plain = f"{_letters(first)} {_SUFFIX.sub('', _letters(last))}"
    if plain in SPELLINGS or plain in NICKNAMES:
        first, last = (SPELLINGS.get(plain) or NICKNAMES[plain]).split(" ", 1)
    # order-free, so 'Yang,Hansen' (report: family name first) meets Rotowire's 'Yang Hansen'
    return "".join(sorted([_letters(first), _SUFFIX.sub("", _letters(last))]))


def same_man(listed: pd.DataFrame, box: pd.DataFrame) -> list[str]:
    """MISTAKES #90: a listed player (columns player, team, key) whose key no box score has, while the box has the same letters
    in another order, or the same last name on his team under a key nobody listed has: most likely one man written two ways,
    so every news check misses him. Players who haven't played this season and Rotowire's initials don't count."""
    b = box.sort_values("game_date").drop_duplicates("player", keep="last")
    def last(n):
        n = re.sub(r"(?<=[a-z.])\s*(Jr|Sr|II|III|IV)\.?$", "", str(n)).split()
        return _letters(n[-1]) if n else ""
    rows = [(p, t, name_key(p)) for p, t in zip(b.player, b.team)]
    have, here, out = {k for _, _, k in rows}, set(listed.key.dropna()), set()
    for r in listed[listed.player.notna()].itertuples():
        if r.key in have or r.key in NOT_THE_SAME or _INITIAL.match(str(r.player)):
            continue
        for p, t, k in rows:
            if sorted(k) == sorted(str(r.key)) or (t == r.team and k not in here and last(p) == last(r.player)):
                out.add(f"{r.player} ({r.team}) is probably {p}")
    return sorted(out)


def team_abbr(name: str) -> str | None:
    """'SanAntonioSpurs', 'San Antonio Spurs', 'Spurs', 'SAS' or 'SA' -> 'SA'."""
    n = str(name).strip()
    if n.upper() in NBA_TEAM_NAMES:
        return n.upper()
    if n.upper() in RW_ABBR:
        return RW_ABBR[n.upper()]
    k = _letters(n)
    for ab, full in NBA_TEAM_NAMES.items():
        if len(k) >= 4 and (_letters(full) == k or _letters(full).endswith(k)):
            return ab
    return None


# ---------- official injury report ----------

def report_url(t: datetime) -> str:
    """URL of the report published at ET time t (reports come every 15 minutes)."""
    t = t.astimezone(ET)
    hh = t.hour % 12 or 12
    return REPORT_URL.format(d=t.strftime("%Y-%m-%d"), hh=hh, mm=t.minute - t.minute % 15,
                             ap="AM" if t.hour < 12 else "PM")


def latest_report(now: datetime | None = None, back_steps: int = 48) -> tuple[str, bytes] | None:
    """Newest report PDF at or before now, walking back 15 minutes at a time (up to 12 hours)."""
    now = (now or datetime.now(timezone.utc)).astimezone(ET)
    t = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    for _ in range(back_steps):
        url = report_url(t)
        try:
            r = requests.get(url, headers=UA, timeout=20)
        except requests.RequestException:
            r = None
        if r is not None and r.status_code == 200 and r.content[:4] == b"%PDF":
            return url, r.content
        t -= timedelta(minutes=15)
    return None


def pdf_text(content: bytes) -> str:
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


_ENTRY = re.compile(r"(?P<name>[^\s,]+,[^\s]+)\s+(?P<status>" + "|".join(STATUSES) + r")(?:\s+(?P<reason>.+))?$")
_DATE = re.compile(r"^(?P<m>\d{2})/(?P<d>\d{2})/(?P<y>\d{4})\s+")
_TIME = re.compile(r"^\d{1,2}:\d{2}\s*\(ET\)\s+")
_GAME = re.compile(r"^(?P<a>[A-Z]{2,4})@(?P<h>[A-Z]{2,4})\s+")
_SKIP = re.compile(r"^(Injury Report:|GameDate|Page\s*\d+\s*of\s*\d+)")


def parse_report(text: str) -> pd.DataFrame:
    """Rows (game, team, player, status, reason) from the report's extracted text.

    Long reasons wrap onto a line above and/or below the row; those orphan lines go to the nearest
    row with no reason of its own, else to the row above."""
    rows: list[dict] = []
    game = team = gdate = None
    pending: list[str] = []
    open_row = None  # row whose reason came from wrapped lines and may continue below
    for raw in text.splitlines():
        line = raw.strip()
        if not line or _SKIP.match(line):
            continue
        m = _DATE.match(line)
        if m:
            gdate = f"{m['y']}-{m['m']}-{m['d']}"
            line = line[m.end():]
        line = _TIME.sub("", line)
        m = _GAME.match(line)
        if m:
            game = f"{team_abbr(m['a']) or m['a']}@{team_abbr(m['h']) or m['h']}"
            line = line[m.end():]
        if "NOTYETSUBMITTED" in line.replace(" ", "").upper():
            team = line.split()[0]
            rows.append(dict(gdate=gdate, game=game, team=team, player=None, status="Not submitted", reason=""))
            continue
        e = _ENTRY.search(line)
        if e:
            head = line[:e.start()].strip()
            if head:
                team = head.split()[-1]
            r = dict(gdate=gdate, game=game, team=team, player=e["name"], status=e["status"], reason=(e["reason"] or "").strip())
            if not r["reason"] and pending:
                r["reason"] = " ".join(pending)
                open_row = r
            else:
                open_row = None if r["reason"] else r
            pending = []
            rows.append(r)
            continue
        # an orphan line: a team-only header or a wrapped reason
        if re.fullmatch(r"[A-Za-z0-9.]+", line) and team_abbr(line) and not line.startswith("Injury"):
            team = line
            continue
        if open_row is not None and open_row["reason"]:
            open_row["reason"] += " " + line
            open_row = None
        elif open_row is not None:
            open_row["reason"] = line
        else:
            pending.append(line)
    d = pd.DataFrame(rows, columns=["gdate", "game", "team", "player", "status", "reason"])
    if len(d):
        d["team"] = d.team.map(lambda t: team_abbr(t) if isinstance(t, str) else None)
        d["key"] = d.player.map(lambda p: name_key(p) if isinstance(p, str) else None)
        # the PDF text runs words together: 'PorterJr.,Michael' -> 'Michael Porter Jr.'
        d["player"] = d.player.map(lambda p: " ".join(reversed(re.sub(r"(?<=[a-z])(Jr\.?|Sr\.?|II|III|IV),", r" \1,", p).split(",", 1)))
                                   if isinstance(p, str) else None)
    return d


# ---------- Rotowire lineups and projected minutes ----------

def parse_lineups(html: str) -> pd.DataFrame:
    """Expected/confirmed starters, play chance (0-100) and injury tag for each team."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "lxml")
    rows = []
    for g in s.select("div.lineup.is-nba"):
        ab = [x.get_text(strip=True) for x in g.select(".lineup__abbr")]
        if len(ab) != 2:
            continue
        away, home = (team_abbr(a) or a for a in ab)
        game = f"{away}@{home}"
        for lst in g.select("ul.lineup__list"):
            team = home if "is-home" in (lst.get("class") or []) else away
            st = lst.select_one(".lineup__status")
            conf = "confirmed" if st and "is-confirmed" in (st.get("class") or []) else "expected"
            section = "starter"
            seen = set()
            for li in lst.select("li"):
                cls = li.get("class") or []
                if "lineup__title" in cls:
                    section = "may_not_play"
                    continue
                if "lineup__player" not in cls:
                    continue
                a = li.select_one("a")
                name = (a.get("title") if a else None) or li.get_text(" ", strip=True)
                pct = next((int(c.split("-")[-1]) for c in cls if c.startswith("is-pct-play-")), None)
                inj = li.select_one(".lineup__inj")
                k = name_key(name)
                if section == "may_not_play" and k in seen:
                    continue  # a questionable starter is listed twice
                seen.add(k)
                rows.append(dict(game=game, team=team, player=name, key=k,
                                 status=inj.get_text(strip=True) if inj else "",
                                 reason=conf, starter=section == "starter", pct_play=pct))
    return pd.DataFrame(rows)


def parse_minutes(html: str) -> pd.DataFrame:
    """Projected minutes for the teams the free page shows (the rest sit behind a paywall)."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "lxml")
    rows = []
    for box in s.select("div.lineup.proj-min"):
        if box.select(".lineups-viz-wall"):
            continue
        ab = [x.get_text(strip=True) for x in box.select(".lineup__abbr")]
        team = team_abbr(ab[0]) if ab else None
        for p in box.select(".lineups-viz__player"):
            nm = p.select_one(".lineups-viz__player-name")
            a = nm.select_one("a") if nm else None
            name = a.select_one("span").get_text(strip=True) if a and a.select_one("span") else (
                nm.get_text(strip=True) if nm else "")
            r = p.select_one(".minutes-meter__range")
            proj = r.get("data-proj") if r is not None else None
            inj = p.select_one(".lineups-viz__inj")
            rows.append(dict(team=team, player=name, key=name_key(name),
                             status=inj.get_text(strip=True) if inj else "",
                             proj_min=float(proj) if proj not in (None, "") else None))
    return pd.DataFrame(rows)


# ---------- snapshot and grading ----------

def _get(url: str) -> str | None:
    try:
        r = requests.get(url, headers=UA, timeout=30)
        return r.text if r.status_code == 200 else None
    except requests.RequestException:
        return None


UNFILED = "official_unfiled"


def snapshot(day: date | None = None, now: datetime | None = None, save: bool = True) -> pd.DataFrame:
    now = now or datetime.now(timezone.utc)
    day = day or now.astimezone(ET).date()
    ts = now.strftime("%Y-%m-%dT%H:%MZ")
    parts = []
    rep = latest_report(now)
    if rep:
        url, content = rep
        d = parse_report(pdf_text(content))
        d = d[d.gdate == str(day)].assign(report=url.split("Injury-Report_")[-1][:-4])
        parts.append(d[d.player.notna()].assign(source="official"))
        # teams that haven't filed yet: "not listed" says nothing about them (MISTAKES #77)
        parts.append(d[d.status == "Not submitted"].assign(source=UNFILED))
    html = _get(LINEUPS_URL)
    if html:
        parts.append(parse_lineups(html).assign(source="lineups", report="rotowire"))
    html = _get(MINUTES_URL)
    if html:
        parts.append(parse_minutes(html).assign(source="minutes", report="rotowire"))
    try:
        from .props import load_injuries
        inj = load_injuries()
        inj = inj.assign(team=inj.team_name.map(team_abbr), key=inj.player.map(name_key), reason=inj.comment,
                         source="espn", report="espn")
        parts.append(inj[["team", "player", "key", "status", "reason", "source", "report"]])
    except Exception as ex:  # ESPN down: log the other sources anyway
        print("espn injuries failed:", type(ex).__name__)
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLS)
    out = out.assign(ts_utc=ts, day=str(day)).reindex(columns=COLS)
    if save and len(out):
        out.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
    return out


def name_warning(listed: pd.DataFrame) -> str:
    """The line to print after a snapshot when a listed player looks like someone in the box scores under another spelling."""
    try:
        from .props import load_boxscores
        d = datetime.now(ET).date()
        hit = same_man(listed, load_boxscores(d.year + (d.month >= 7)))
    except Exception as ex:
        return f"name check not run ({type(ex).__name__})"
    return (f"NAME CHECK, no news check can see these until they're in newsfeed.SPELLINGS: {'; '.join(hit)}") if hit else ""


def unfiled(day: str, log: pd.DataFrame | None = None) -> set:
    """Teams playing on `day` that hadn't filed an official injury report at the day's latest snapshot (MISTAKES #77)."""
    if log is None:
        if not LOG.exists():
            return set()
        log = pd.read_csv(LOG)
    d = log[log.day == day]
    if d.empty:
        return set()
    return set(d[(d.ts_utc == d.ts_utc.max()) & (d.source == UNFILED)].team.dropna())


def official_status(day: str, log: pd.DataFrame | None = None, now: datetime | None = None) -> dict:
    """{name key: (status, hours old)} from the day's latest saved official injury report; {} when none was saved."""
    if log is None:
        if not LOG.exists():
            return {}
        log = pd.read_csv(LOG)
    d = log[(log.source == "official") & (log.day == day)]
    if d.empty:
        return {}
    d = d[d.ts_utc == d.ts_utc.max()]
    now = now or datetime.now(timezone.utc)
    age = (now - pd.to_datetime(d.ts_utc.iloc[0], utc=True).to_pydatetime()).total_seconds() / 3600
    return {k: (s, round(age, 1)) for k, s in zip(d.key, d.status)}


SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d}"
_INITIAL = re.compile(r"^([A-Za-z])\.\s*(.+)$")


def tip_times(day: str) -> dict:
    """{team: scheduled tip, UTC ISO} from ESPN's scoreboard; {} when it can't be read."""
    try:
        j = requests.get(SCOREBOARD_URL.format(d=day.replace("-", "")), headers=UA, timeout=20).json()
    except Exception:
        return {}
    out = {}
    for e in j.get("events", []):
        for c in (e.get("competitions") or [{}])[0].get("competitors", []):
            ab = c.get("team", {}).get("abbreviation")
            if ab and e.get("date"):
                out[ab] = e["date"]
    return out


def _resolve_initials(log: pd.DataFrame, box: pd.DataFrame) -> pd.DataFrame:
    """Rotowire's minutes page shortens some first names ('V. Wembanyama', 'D. Melton'). Match them to the box by team,
    first initial and last name, so they aren't graded as 'did not play' (Dec 17 review: 11 rows on Dec 16)."""
    hit = log.player.astype(str).str.match(_INITIAL.pattern)
    if not hit.any():
        return log
    roster = box.drop_duplicates(["team", "player"])[["team", "player", "key"]]
    keys = log.key.copy()
    for i in log.index[hit]:
        ini, last = _INITIAL.match(str(log.at[i, "player"])).groups()
        want = _SUFFIX.sub("", _letters(last))
        cand = roster[roster.team == log.at[i, "team"]]
        # a boolean Series, not a bare list: an empty list would select zero *columns* and drop `key` (Dec 22 crash)
        cand = cand[pd.Series([p.split()[0][:1].lower() == ini.lower() and len(p.split()) > 1
                               and _SUFFIX.sub("", _letters(" ".join(p.split()[1:]))).endswith(want)
                               for p in cand.player.astype(str)], index=cand.index, dtype=bool)]
        if cand.key.nunique() == 1:
            keys.at[i] = cand.key.iloc[0]
    return log.assign(key=keys)


def _still_listed(log: pd.DataFrame, day_log: pd.DataFrame, tips: dict) -> pd.Series:
    """MISTAKES #79 (Dec 28 review): ESPN and the official report clear a player by dropping him from the list. Grading each
    player's last listing kept the dropped status: 14 "Out" rows Dec 15-27 (13 played), Grayson Allen and Anthony Davis on
    Dec 27 (and Rotowire starters since replaced). True where the row comes from its source's last snapshot before that
    team's tip. Rotowire minutes always pass (the free page shows other teams at other times)."""
    t = lambda x: pd.to_datetime(x, utc=True, errors="coerce")
    seen = {s: t(pd.Series(x.ts_utc.unique())) for s, x in day_log.groupby("source")}
    tip_of = {k: t(v) for k, v in (tips or {}).items()}
    last: dict = {}
    for src, team in set(zip(log.source, log.team)):
        x, tip = seen[src], tip_of.get(team)
        last[(src, team)] = (x[x < tip] if tip is not None and pd.notna(tip) else x).max()
    return pd.Series([s == "minutes" or ts >= last[(s, k)]
                      for s, k, ts in zip(log.source, log.team, t(log.ts_utc))], index=log.index, dtype=bool)


def grade(day: str, box: pd.DataFrame | None = None, log: pd.DataFrame | None = None,
          save: bool = True, tips: dict | None = None) -> dict:
    """Score the day's last snapshot per player and source against the box scores. With `tips` ({team: tip time,
    UTC}), only snapshots taken before that team's tip count: what we could have known before the game. Dec 17 review:
    the day's last snapshot (01:40Z on Dec 16) came after 12 of the 13 tips, which flattered the late sources."""
    log = log if log is not None else pd.read_csv(LOG)
    log = day_log = log[log.day == day]
    if tips:
        ts = pd.to_datetime(log.ts_utc, utc=True, errors="coerce")
        tip = pd.to_datetime(log.team.map(tips), utc=True, errors="coerce")
        log = log[tip.isna() | (ts < tip)]
    log = log[_still_listed(log, day_log, tips)]
    if box is None:
        from .props import load_boxscores
        box = load_boxscores(int(day[:4]) + (1 if int(day[5:7]) >= 7 else 0))
    box = box.assign(key=box.player.map(name_key))
    today = box[box.game_date == day]
    if not len(log) or not len(today):
        return {"day": day, "rows": 0}
    log = _resolve_initials(log, box)
    teams_played = set(today.team)
    hist = box[box.game_date < day].sort_values("game_date")
    l10 = hist.groupby("key")["min"].apply(lambda m: m.tail(10).mean())
    last = log.sort_values("ts_utc").groupby(["source", "key"]).tail(1)
    last = last[last.team.isin(teams_played)]
    mins = today.set_index("key")["min"]
    g = last.assign(played=last.key.map(lambda k: bool(mins.get(k, 0) and mins.get(k, 0) > 0)),
                    actual_min=last.key.map(lambda k: float(mins.get(k, 0) or 0)),
                    l10_min=last.key.map(l10))
    if save:  # re-grading a day replaces its rows (a second run used to append duplicates, Dec 17)
        old = pd.read_csv(GRADED) if GRADED.exists() else pd.DataFrame()
        if len(old):
            old = old[old.day != day]
        pd.concat([old, g], ignore_index=True).to_csv(GRADED, index=False)
    res: dict = {"day": day, "rows": int(len(g)), "pre_tip": bool(tips)}
    for src in ("official", "espn"):
        s = g[g.source == src]
        res[src] = {st: f"{int(x.played.sum())}/{len(x)} played" for st, x in s.groupby("status")}
    o_rows = g[g.source == "official"]
    reason = o_rows["reason"] if "reason" in o_rows else pd.Series("", index=o_rows.index)
    gl = reason.fillna("").astype(str).str.contains(GLEAGUE)
    if gl.any():   # the same counts with two-way / assigned players apart (Dec 24 review)
        res["official_gleague"] = {st: f"{int(x.played.sum())}/{len(x)} played" for st, x in o_rows[gl].groupby("status")}
        res["official_ex_gleague"] = {st: f"{int(x.played.sum())}/{len(x)} played"
                                      for st, x in o_rows[~gl].groupby("status")}
    # where the official report and ESPN disagreed, who was right about playing
    o = g[g.source == "official"].set_index("key")
    e = g[g.source == "espn"].set_index("key")
    both = o.join(e[["status"]], rsuffix="_espn", how="inner")
    res["disagree"] = both.loc[both.status != both.status_espn, ["player", "status", "status_espn", "played"]] \
        .to_dict("records")
    m = g[(g.source == "minutes") & g.proj_min.notna() & g.played]
    if len(m):
        res["minutes_mae_rotowire"] = round(float((m.proj_min - m.actual_min).abs().mean()), 2)
        mm = m[m.l10_min.notna()]
        res["minutes_mae_last10"] = round(float((mm.l10_min - mm.actual_min).abs().mean()), 2)
        res["minutes_n"] = int(len(m))
    lu = g[(g.source == "lineups") & g.starter]
    if len(lu):
        st = today.set_index("key")["starter"]
        res["starters_right"] = f"{int(sum(bool(st.get(k, False)) for k in lu.key))}/{len(lu)}"
    names = same_man(log, box)
    if names:
        res["name_check"] = names
    return res


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "snapshot"
    if cmd == "snapshot":
        d = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else None
        out = snapshot(d)
        print(out.groupby("source").size().to_string())
        q = out[(out.source == "official") & out.status.isin(["Questionable", "Doubtful"])]
        print(q[["game", "team", "player", "status"]].to_string(index=False))
        warn = name_warning(out)
        if warn:
            print(warn)
    elif cmd == "grade":
        import json
        tips = tip_times(sys.argv[2])   # grade what was known before each tip; {} falls back to the day's last snapshot
        print(json.dumps(grade(sys.argv[2], tips=tips), indent=1, default=str))
