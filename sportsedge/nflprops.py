"""NFL player props: nflverse weekly stats (+ ESPN box scores for weeks nflverse hasn't posted yet),
priced against DraftKings main lines.

Model per stat:
- yards (pass / rush / receiving): normal, mean = (0.6 season + 0.4 last-3) x opponent-allowed factor,
  sd blends the player's own game-to-game spread with a typical spread for that stat.
- receptions: negative binomial (variance = mu + 0.10 mu^2).
- anytime TD: Poisson on TDs per game, shrunk toward 0.25 with 3 games of prior.
Rules (NFL version of RULES.md): volume players only (starting QB, RB with 12+ carries, receivers
with 6+ targets), anytime TDs and unders are singles, no backups, questionable players are swaps,
no passing/receiving overs outdoors in 20+ mph wind, no favorite rushing overs in an upset spot,
and a main-line edge of 15%+ is treated as missing news, not a bet.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import nbinom, norm

from . import store
from .props import _norm
from .sources.espn import get_json

SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"
INJURIES = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"
STATS = ["pass_yds", "rush_yds", "rec_yds", "rec", "tds"]
CV = {"pass_yds": 0.28, "rush_yds": 0.45, "rec_yds": 0.55}

NFL_TEAMS = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX", "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "San Francisco 49ers": "SF",
    "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
ESPN_TO_NFLVERSE = {"WSH": "WAS", "LAR": "LA"}


SKILL_POS = {"WR", "TE", "RB", "FB", "HB"}
NON_OFFENSE = {"LB", "ILB", "OLB", "MLB", "CB", "SAF", "S", "FS", "SS", "DB", "DT", "DE", "DL", "NT", "EDGE",
               "K", "P", "LS"}


def offense_only(w: pd.DataFrame) -> pd.DataFrame:
    """MISTAKES #25 (Dec 10): a Browns LB named Justin Jefferson put zero rows into the Vikings WR's history (lookups
    go by name). Props are offensive only, so defensive and special-teams rows are dropped. Applied in `weekly`
    (before the zero-game fill, so filled rows take the offensive player's position), so preflight, grading and
    `load` all see one player; `load` and `nfllive.check` apply it again for other sources."""
    if "pos" not in w.columns:
        return w
    out = w[~w.pos.isin(NON_OFFENSE)].reset_index(drop=True)
    out.attrs = dict(w.attrs)
    return out


def weekly(season: int, fill_zeros: bool = True) -> pd.DataFrame:
    import nflreadpy as nfl
    s = nfl.load_player_stats([season]).to_pandas()
    s = s[s.season_type == "REG"]
    w = pd.DataFrame(dict(
        player=s.player_display_name, pos=s.position, team=s.team, opp=s.opponent_team, week=s.week,
        attempts=s.attempts, pass_yds=s.passing_yards, carries=s.carries, rush_yds=s.rushing_yards,
        completions=s.completions, ints=s.passing_interceptions, pass_tds=s.passing_tds,
        targets=s.targets, rec=s.receptions, rec_yds=s.receiving_yards,
        tds=s.rushing_tds.fillna(0) + s.receiving_tds.fillna(0))).fillna(0)
    w = offense_only(w)
    filled = False
    if fill_zeros:
        try:
            snaps = nfl.load_snap_counts([season]).to_pandas()
            w = fill_zero_games(w, snaps[snaps.game_type == "REG"])
            filled = True
        except Exception:   # snap counts unavailable: keep the rows we have (preflight WARNs on the gaps)
            pass
    w.attrs["zero_filled"] = filled
    return w


def fill_zero_games(w: pd.DataFrame, snaps: pd.DataFrame) -> pd.DataFrame:
    """MISTAKES #13: nflverse has no row for a game in which a player had no target, carry or pass, so a fringe
    receiver's zero games vanish and his averages and hit rates run high (Dec 7: Horton's 0-target games).
    Snap counts say who was on the field: a skill player with offensive snaps and no stat row gets a row of
    zeros. A player with no snaps (inactive, injured) gets nothing, so an injury absence is not a zero."""
    if snaps is None or snaps.empty or w.empty:
        return w
    s = snaps[snaps.position.isin(SKILL_POS) & (snaps.offense_snaps.fillna(0) > 0)]
    have = set(zip(w.player.map(_norm), w.team, w.week))
    known = w.assign(_n=w.player.map(_norm)).drop_duplicates("_n", keep="last").set_index("_n")
    rows = []
    for r in s.itertuples(index=False):
        n = _norm(r.player)
        if n not in known.index or (n, r.team, r.week) in have:
            continue
        row = {c: 0 for c in w.columns}
        row.update(player=known.at[n, "player"], pos=known.at[n, "pos"], team=r.team, opp=r.opponent,
                   week=r.week)
        rows.append(row)
        have.add((n, r.team, r.week))
    if not rows:
        return w
    return pd.concat([w, pd.DataFrame(rows, columns=w.columns)], ignore_index=True)


def missing_team_games(w: pd.DataFrame, player: str) -> tuple[int, int, str]:
    """(games missing, team games in his span, team): team games since his first game for his current team in
    which he has no row. After `fill_zero_games` these are mostly games he didn't play (inactive), or zero
    games the snap data hasn't covered yet; either way his averages only count the games he shows up in."""
    g = w[w.player.map(_norm) == _norm(player)].sort_values("week")
    if g.empty:
        return 0, 0, "?"
    team = g.team.iloc[-1]
    mine = set(g.loc[g.team == team, "week"])
    weeks = sorted(w.loc[w.team == team, "week"].unique())
    span = [wk for wk in weeks if wk >= min(mine)]
    return sum(wk not in mine for wk in span), len(span), team


def _espn_box(espn_id: str, week: int) -> list[dict]:
    data = get_json(SUMMARY, {"event": espn_id})
    teams = [t["team"]["abbreviation"] for t in data["boxscore"]["players"]]
    rows: dict[tuple, dict] = {}
    for side in data["boxscore"]["players"]:
        team = ESPN_TO_NFLVERSE.get(side["team"]["abbreviation"], side["team"]["abbreviation"])
        opp = ESPN_TO_NFLVERSE.get(next(t for t in teams if t != side["team"]["abbreviation"]),
                                   next(t for t in teams if t != side["team"]["abbreviation"]))
        for cat in side["statistics"]:
            keys = cat.get("keys", [])
            for a in cat.get("athletes", []):
                v = dict(zip(keys, a.get("stats", [])))
                r = rows.setdefault((a["athlete"]["displayName"], team), dict(
                    player=a["athlete"]["displayName"], pos="", team=team, opp=opp, week=week, attempts=0,
                    pass_yds=0, carries=0, rush_yds=0, targets=0, rec=0, rec_yds=0, tds=0))
                f = lambda k: float(str(v.get(k, 0)).replace("--", "0") or 0)
                if cat["name"] == "passing":
                    r["pass_yds"] = f("passingYards")
                    ca = str(v.get("completions/passingAttempts", "0/0")).split("/")
                    r["attempts"] = float(ca[1]) if len(ca) == 2 else 0
                elif cat["name"] == "rushing":
                    r["carries"], r["rush_yds"] = f("rushingAttempts"), f("rushingYards")
                    r["tds"] += f("rushingTouchdowns")
                elif cat["name"] == "receiving":
                    r["rec"], r["rec_yds"], r["targets"] = f("receptions"), f("receivingYards"), f("receivingTargets")
                    r["tds"] += f("receivingTouchdowns")
    return list(rows.values())


def load(season: int = 2026) -> pd.DataFrame:
    """nflverse weeks plus any completed later weeks from ESPN box scores."""
    w = offense_only(weekly(season))   # MISTAKES #25 (again here in case `weekly` is swapped out)
    games = store.load_games("nfl")
    games = games[(games.season == season) & (games.status == "final") & games.espn_id.notna()]
    games = games.assign(week=games.game_id.str.split("_").str[1].astype(int))
    todo = games[games.week > w.week.max()]
    with ThreadPoolExecutor(max_workers=8) as pool:
        extra = [r for rows in pool.map(lambda g: _espn_box(g.espn_id, g.week), todo.itertuples()) for r in rows]
    if extra:
        e = pd.DataFrame(extra)
        # MISTAKES #25 (audit): ESPN box scores list every athlete (tackles, returns, kicks) with no position, and
        # the position below is mapped by name, so a defensive namesake came back as "WR". Keep a row only if it
        # has an offensive stat or belongs to a known offensive player on that team.
        known = set(zip(w.player.map(_norm), w.team))
        has_stat = e[["attempts", "carries", "targets", "rec"]].fillna(0).sum(axis=1) > 0
        e = e[has_stat | pd.Series([(n, t) in known for n, t in zip(e.player.map(_norm), e.team)], index=e.index)]
        pos = w.drop_duplicates("player", keep="last").set_index("player").pos
        e["pos"] = e.player.map(pos).fillna("")
        w = pd.concat([w, e], ignore_index=True)
    return w


def defense(w: pd.DataFrame) -> pd.DataFrame:
    """Per opponent: yards and catches allowed per game, as a factor of league average."""
    cols = [c for c in ["pass_yds", "rush_yds", "rec_yds", "rec", "tds", "attempts", "completions", "ints",
                        "pass_tds", "carries"] if c in w.columns]
    g = w.groupby(["opp", "week"])[cols].sum().reset_index()
    per = g.groupby("opp")[cols].mean()
    return per / per.mean()


def injuries() -> pd.DataFrame:
    data = get_json(INJURIES)
    rows = []
    for t in data.get("injuries", []):
        for i in t.get("injuries", []):
            rows.append(dict(team=t.get("displayName"), player=i.get("athlete", {}).get("displayName"),
                             status=i.get("status"), comment=i.get("shortComment")))
    return pd.DataFrame(rows)


RECV_STATS = ("rec", "rec_yds")
MIN_QB_GAMES = 3
SD_FLOOR = {"attempts": 6.0, "completions": 4.5}   # Dec 9 (user OK): three tight starts can't make a sure thing


def _starting_qbs(w: pd.DataFrame, board: pd.DataFrame | None) -> tuple[pd.DataFrame, dict]:
    """(each team-week's main passer, {team: today's starting QB}). Today's QB is the one with a pass_att prop
    on the board, else the team's main passer in its latest game."""
    recent = w[w.attempts > 0]
    if recent.empty:
        return pd.DataFrame(columns=["team", "week", "player", "_n"]), {}
    main = recent.loc[recent.groupby(["team", "week"]).attempts.idxmax(), ["team", "week", "player"]]
    main = main.assign(_n=main.player.map(_norm))
    cur = {t: gg.sort_values("week").player.iloc[-1] for t, gg in main.groupby("team")}
    if board is not None and not board.empty and "stat" in board:
        team_of = w.sort_values("week").assign(_n=w.player.map(_norm)).groupby("_n").team.last()
        for pl in board.loc[board.stat == "pass_att", "player"].unique():
            t = team_of.get(_norm(pl))
            if t is not None:
                cur[t] = pl
    return main, cur


QB_STATS = ("attempts", "completions", "pass_yds", "pass_tds", "ints")
RELIEF_MAX_ATT = 10  # fewer attempts than this = a relief cameo, not a start
RUSH_STATS = ("rush_yds", "carries")
MIN_SHARED_GAMES = 3


def _board_rbs(w: pd.DataFrame, board: pd.DataFrame | None) -> dict:
    """{team: {normalized RB names with a rushing prop on today's board}}."""
    if board is None or board.empty or "stat" not in board:
        return {}
    ww = w.sort_values("week").assign(_n=w.player.map(_norm))
    team_of, pos_of = ww.groupby("_n").team.last(), ww.groupby("_n").pos.last() if "pos" in ww else {}
    out = {}
    for pl in board.loc[board.stat.isin(["rush_yds", "rush_att"]), "player"].unique():
        n = _norm(pl)
        if team_of.get(n) is not None and (not len(pos_of) or pos_of.get(n) == "RB"):
            out.setdefault(team_of[n], set()).add(n)
    return out


def price(board: pd.DataFrame, w: pd.DataFrame, dfac: pd.DataFrame, inj: pd.DataFrame,
          upset_favorites: set[str], windy_homes: set[str] = frozenset()) -> pd.DataFrame:
    from .pricing import implied_prob
    w = w.assign(_n=w.player.map(_norm))
    status = {_norm(p): s for p, s in zip(inj.player, inj.status)} if not inj.empty else {}
    # QB change: when the team's main passer is out (or today's board prices a different QB),
    # its passing and receiving history no longer applies
    qb_out = set(qb_changes(w, inj, board))
    main_qb, cur_qb = _starting_qbs(w, board)
    rbs = _board_rbs(w, board)
    out = []
    for r in board.dropna(subset=["over"]).itertuples(index=False):
        n = _norm(r.player)
        g = w[w._n == n].sort_values("week")
        if len(g) < 3:
            continue
        st = status.get(n, "")
        if st in ("Out", "Doubtful", "Injured Reserve"):
            continue
        team = g.team.iloc[-1]
        home, away = NFL_TEAMS.get(r.home, r.home), NFL_TEAMS.get(r.away, r.away)
        opp = away if team == home else home
        stat = {"anytime_td": "tds", "pass_att": "attempts", "pass_cmp": "completions",
                "pass_int": "ints", "rush_att": "carries"}.get(r.stat, r.stat)
        if stat not in g.columns:
            continue
        # MISTAKES #21 (Dec 9): a backup turned starter carries his relief cameos (3-7 attempts) in his
        # history, so DeVito priced at 17 attempts against 22-25 in his starts. Passing stats use only
        # games with 10+ attempts once he has two of them.
        if stat in QB_STATS:
            starts = g[g.attempts >= RELIEF_MAX_ATT]
            if 2 <= len(starts) < len(g):
                g = starts
        # Dec 9 (user OK): receiving numbers come only from games with today's starting QB once there are 3+
        # (Jefferson: 5.9 catches a game over the season, 9.2 in Cousins' four starts)
        if stat in RECV_STATS and team in cur_qb:
            weeks = main_qb[(main_qb.team == team) & (main_qb._n == _norm(cur_qb[team]))].week
            # MISTAKES #25 (audit): `weeks` are this team's weeks, so the rows must be this team's too (a namesake
            # or a traded receiver's old-team games in those week numbers aren't games with today's QB)
            with_qb = g[g.week.isin(weeks) & (g.team == team)]
            if MIN_QB_GAMES <= len(with_qb) < len(g):
                g = with_qb
        # MISTAKES #23 (Dec 10): Aaron Jones priced at 48.5 rush yds (66%) from a season that included four
        # games without Jordan Mason (94-113 yds). With Mason he averages 35 on 8 carries. Rushing stats use
        # only games where today's other board RB also played, once there are 3+.
        if stat in RUSH_STATS and rbs.get(team, set()) - {n}:
            mates = rbs[team] - {n}
            mate_weeks = w[w._n.isin(mates) & (w.team == team) & (w.carries > 0)].week
            shared = g[g.week.isin(mate_weeks) & (g.team == team)]
            if MIN_SHARED_GAMES <= len(shared) < len(g):
                g = shared
        season, l3 = g[stat].mean(), g[stat].tail(3).mean()
        fac_key = {"pass_yds": "pass_yds", "rush_yds": "rush_yds", "rec_yds": "rec_yds", "rec": "rec", "tds": "tds",
                   "attempts": "attempts", "completions": "completions", "ints": "ints", "pass_tds": "pass_tds",
                   "carries": "carries"}[stat]
        fac = float(dfac.loc[opp, fac_key]) if opp in dfac.index and fac_key in dfac.columns else 1.0
        # interception rates swing wildly by defense; only use half the opponent effect
        if stat == "ints":
            fac = 1 + 0.5 * (fac - 1)
        mu = (0.6 * season + 0.4 * l3) * fac
        if stat == "tds":
            lam = (len(g) * mu + 3 * 0.25) / (len(g) + 3)
            p_over = 1 - np.exp(-lam)
            line, hit = 0.5, (g.tds > 0)
        elif stat in ("ints", "pass_tds"):
            from scipy.stats import poisson
            p_over = float(poisson.sf(np.floor(r.line), mu))
            line, hit = r.line, g[stat] > r.line
        elif stat in ("attempts", "completions", "carries"):
            sd = max(0.5 * g[stat].std(ddof=0) + 0.5 * 0.18 * mu, SD_FLOOR.get(stat, 1.5))
            p_over = float(1 - norm.cdf((r.line - mu) / sd))
            line, hit = r.line, g[stat] > r.line
        elif stat == "rec":
            r_ = 1 / 0.10
            p_over = float(nbinom.sf(np.floor(r.line), r_, r_ / (r_ + mu))) if mu > 0 else 0.0
            line, hit = r.line, g.rec > r.line
        else:
            sd = 0.5 * g[stat].std(ddof=0) + 0.5 * CV[stat] * mu
            p_over = float(1 - norm.cdf((r.line - mu) / max(sd, 1.0)))
            line, hit = r.line, g[stat] > r.line
        # NFL rules bank
        qb = g.attempts.mean() >= 25
        vol = {"pass_yds": qb, "rush_yds": g.carries.mean() >= 12, "rec_yds": g.targets.mean() >= 6,
               "rec": g.targets.mean() >= 6, "tds": False, "attempts": qb, "completions": qb, "ints": qb,
               "pass_tds": qb, "carries": g.carries.mean() >= 12}[stat]
        note = "" if vol else ("TD = single only" if stat == "tds" else "low volume")
        if vol and team in upset_favorites and stat in ("rush_yds", "carries"):
            vol, note = False, "upset check (favorite may trail and abandon the run)"
        if vol and home in windy_homes and stat in ("pass_yds", "rec_yds", "rec", "completions", "pass_tds"):
            vol, note = False, "wind 20+ mph"
        if team in qb_out and stat in ("pass_yds", "rec_yds", "rec", "completions", "attempts", "pass_tds", "ints"):
            vol, note = False, "QB change: history is with the old starter"
        if p_over - implied_prob(r.over) >= 0.15 and vol:
            vol, note = False, "edge too big: check role/news"
        if st == "Questionable":
            note = (note + "; " if note else "") + "QUESTIONABLE (swap)"
        imp_o = implied_prob(r.over)
        imp_u = implied_prob(r.under) if pd.notna(r.under) else np.nan
        out.append(dict(
            game=f"{away} @ {home}", kickoff=r.commence, player=r.player, team=team, opp=opp,
            stat=r.stat, line=line, over=r.over, under=r.under, mu=round(mu, 1), season=round(season, 1),
            l3=round(l3, 1), model_over=round(p_over, 3), edge_over=round(p_over - imp_o, 3),
            edge_under=round((1 - p_over) - imp_u, 3) if pd.notna(imp_u) else np.nan,
            hit_season=round(hit.mean(), 2), hit_l3=round(hit.tail(3).mean(), 2), games=len(g),
            rule_ok=bool(vol) and st != "Questionable", note=note,
            log=", ".join(str(int(x)) for x in g[stat].tail(5)),
        ))
    return pd.DataFrame(out)


def qb_changes(w: pd.DataFrame, inj: pd.DataFrame, board: pd.DataFrame | None = None) -> dict:
    """{team: main passer} for teams whose main passer (most attempts over the team's last 3 games)
    is out, or whose QB priced on today's board (pass_att prop) is someone else. A backup who threw
    15 passes in relief is not the history the receivers' numbers were built with."""
    status = {_norm(p): s for p, s in zip(inj.player, inj.status)} if not inj.empty else {}
    out_status = ("Out", "Doubtful", "Injured Reserve")
    recent = w[w.attempts > 0].sort_values("week")
    primary = {}
    for t, gg in recent.groupby("team"):
        weeks = sorted(gg.week.unique())[-3:]
        primary[t] = gg[gg.week.isin(weeks)].groupby("player").attempts.sum().idxmax()
    today = {}
    if board is not None and not board.empty:
        team_of = w.sort_values("week").assign(_n=w.player.map(_norm)).groupby("_n").team.last()
        for pl in board.loc[board.stat == "pass_att", "player"].unique():
            t = team_of.get(_norm(pl))
            if t is not None:
                today[t] = pl
    return {t: p for t, p in primary.items()
            if status.get(_norm(p), "") in out_status or (t in today and _norm(today[t]) != _norm(p))}
