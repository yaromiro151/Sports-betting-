"""Live NBA props: what has happened so far + what the rest of the game should add, priced against
DraftKings' live lines (rule 10 in RULES.md: live role-player legs for the team in control).

Flow (one call = one check):
1. ESPN scoreboard (free): find games in progress and how lopsided they are.
2. ESPN live box score (free) for each live game: every player's minutes and stats so far.
3. Odds API live props (4 credits per game) only for games worth betting live, i.e. second half
   with a 10+ point lead (the script is clear), or any game you name.
4. For each prop: needed = line + 0.5 - current. Remaining output ~ negative binomial with mean =
   per-minute rate (blend of tonight and season) x expected minutes left. Starters lose minutes in
   blowouts (20+ lead in the 4th: half their remaining minutes).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import nbinom

from . import props as P
from .sources import espn
from .sources.espn import get_json

DISP = P.DISPERSION
GAME_MIN = 48.0


BREAKS = ("STATUS_HALFTIME", "STATUS_END_PERIOD")
CLOCK_SLACK = 2.0      # minutes a box score may run ahead of the clock before the clock is taken as wrong


def clock_wrong(box: pd.DataFrame, game: dict) -> bool:
    """MISTAKES #89: a player can't have played longer than the game has run."""
    return bool(len(box) and "min" in box and float(box["min"].max()) > float(game["played"]) + CLOCK_SLACK)


def game_clock(comp: dict) -> tuple[int, float]:
    st = comp["status"]
    period = int(st.get("period", 0))
    clock = float(st.get("clock", 0.0)) / 60.0          # minutes left in the period
    # MISTAKES #89 (Dec 31): partway through a break ESPN can reset the clock to 12:00 while the period stays the one
    # that just ended. Read as "12 minutes played" at the half, it doubled every projection (Wembanyama +37.6 points).
    if (st.get("type") or {}).get("name") in BREAKS:
        clock = 0.0
    played = min(period - 1, 3) * 12 + (12 - clock) if period <= 4 else 48 + (period - 5) * 5 + (5 - clock)
    return period, max(played, 0.0)


def live_games() -> list[dict]:
    data = espn.scoreboard("nba")
    out = []
    for e in data.get("events", []):
        c = e["competitions"][0]
        if c["status"]["type"].get("state") != "in":
            continue
        sides = {x["homeAway"]: x for x in c["competitors"]}
        period, played = game_clock(c)
        hs, as_ = float(sides["home"]["score"]), float(sides["away"]["score"])
        out.append(dict(espn_id=e["id"], home=sides["home"]["team"]["abbreviation"],
                        away=sides["away"]["team"]["abbreviation"], home_score=hs, away_score=as_,
                        period=period, played=round(played, 1), lead=abs(hs - as_),
                        leader=sides["home"]["team"]["abbreviation"] if hs > as_ else sides["away"]["team"]["abbreviation"],
                        detail=c["status"]["type"].get("shortDetail", "")))
    return out


def worth_betting(g: dict) -> bool:
    """Rule 10: the script is clear. Second half and a 10+ point lead."""
    return g["played"] >= 24 and g["lead"] >= 10


_FOUL_EXCL = re.compile(r"technical|techfoul|3-seconds|turnover|free throw", re.I)


def _truthy(v) -> bool:
    return v is not None and not (isinstance(v, float) and np.isnan(v)) and bool(v)


def _clock_secs(t) -> float:
    t = str(t)
    if ":" in t:
        m, sec = t.split(":")
        return int(m) * 60 + float(sec)
    return float(t)


def foul_times(plays: list) -> dict:
    """ESPN play-by-play -> {player id: elapsed game seconds of each personal foul} (the Dec 13 review's parser)."""
    out = {}
    for p in plays or []:
        ty = (p.get("type") or {}).get("text", "")
        parts = [x["athlete"]["id"] for x in (p.get("participants") or []) if x.get("athlete")]
        if not parts or not ("Foul" in ty or "Charge" in ty) or _FOUL_EXCL.search(ty):
            continue
        per = int((p.get("period") or {}).get("number", 0) or 0)
        cl = _clock_secs((p.get("clock") or {}).get("displayValue", "0"))
        t = (per - 1) * 720 + (720 - cl) if per <= 4 else 2880 + (per - 5) * 300 + (300 - cl)
        out.setdefault(str(parts[0]), []).append(t)
    return out


def late_third_foul(times: list) -> bool:
    """Exactly 3 first-half fouls, the 3rd in the 2nd quarter's last 6 minutes."""
    h1 = sorted(t for t in times if t <= 1440)
    return len(h1) == 3 and h1[2] >= LATE_Q2_FROM


def live_box(espn_id: str, game: dict) -> pd.DataFrame:
    data = get_json(P.SUMMARY, {"event": espn_id})
    g = dict(game_id=espn_id, game_date="", home=game["home"])
    df = pd.DataFrame(P._parse_box(g, data, fouls=True))
    if len(df):
        ft = foul_times(data.get("plays", []))
        df["foul3_late"] = [late_third_foul(ft.get(str(pid), [])) for pid in df.pid]
    return df


HOT = 1.5          # scoring at 1.5x his usual per-minute rate (with real volume) = on a heater
# Extra cut to a hot scorer's remaining assists. Sized by the learning review of Dec 2 (written Dec 3):
# over 3,500 full games, playmakers scoring at 1.5x+ their rate had 8-12% fewer assists than their own
# rate; in 203 live snapshots the 28 hot players did NOT pass less than the uncut projection. 10% is
# the top of that evidence (the first version cut up to 40%).
HOT_AST = 0.90
# Measured bias of the live projection (same review): 1,192 live snapshots from Nov 29, Dec 1 and Dec 2
# graded against the final box scores. Remaining minutes were right (actual/projected 1.01), but the
# per-minute rates ran high for assists (actual/projected 0.895), threes (0.930) and rebounds (0.947);
# points were right (0.999). Each night agreed (assists 0.88, 0.89, 0.91).
LIVE_CAL = {"pts": 1.00, "reb": 0.95, "ast": 0.90, "3pm": 0.93}
# Live bets need this edge on the calibrated probability. With the calibration above, logged live overs
# at 10%+ went 31 of 55 (+3.2 units, nearly all on Nov 29); the rest went 25 of 56 (-8.7 units).
LIVE_MIN_EDGE = 0.10


def heat_ratio(row: pd.Series, season: pd.DataFrame) -> float:
    """Tonight's points per minute vs his season rate. Needs 8+ minutes and 10+ points to count."""
    hist = season[season._n == row._n]
    if row["min"] < 8 or row["pts"] < 10 or not len(hist) or hist["min"].sum() <= 0:
        return 1.0
    base = hist["pts"].sum() / hist["min"].sum()
    return float(row["pts"] / row["min"] / base) if base > 0 else 1.0


FOUL_HALF_CUT = 0.89   # 3+ fouls by halftime (starters)

# Live minutes blend (Dec 11 review, user OK Dec 11). Total game minutes = w x usual + (1 - w) x tonight's pace x k,
# from late in the 2nd quarter through halftime. Fit Oct 20 - Nov 24 (3,103 player-games), tested Nov 25 - Dec 10
# (1,626): bench error 3.92 -> 3.17 min, starters 3.28 -> 2.79. Under the blend the first-half foul effect is gone
# (starters 0.99x, bench 18+ 0.98x), so FOUL_HALF_CUT doesn't apply in this window. Trial: re-judge at 100 playbook lines.
HT_MINUTES_BLEND = True
HT_BLEND = {"bench": (0.20, 0.975), "starter": (0.30, 1.025)}
HT_BLEND_WINDOW = (18.0, 26.0)     # minutes played in the game
# Foul timing under the blend (Dec 13 review, user OK Dec 13). 2026-27 play-by-play, 291 games, 4,443 player-games:
# the blend reads minutes a foul has already cost, not the bench time still to come. Second-half minutes vs the blend
# were 0.93x after a 3rd foul in the 2nd quarter's last 6 minutes (212; both halves of the season agree) and 0.84x
# after exactly 4 first-half fouls (18; 5 fouls keep FOUL_FIVE_CUT). The early-3rd-foul boost (1.15x, 80) is not
# applied until it is tested on 2025-26.
HT_FOUL_LATE3_CUT = 0.93
HT_FOUL_FOUR_CUT = 0.84
LATE_Q2_FROM = 1080.0              # elapsed game seconds at 6:00 of the 2nd quarter
# Halftime parlays (Dec 13 review, user OK Dec 13): not offered. The one sent (Dec 12, Sensabaugh + Bailey) skipped the
# gate and lost; none are in the playbook's graded record. If the user asks for one, every leg must first pass as a
# single (playbook + preflight --live + auditor), $5 cap.
HT_PARLAYS = False
FOUL_FIVE_CUT = 0.83   # 5 fouls


def project(row: pd.Series, season: pd.DataFrame, game: dict, stat: str) -> tuple[float, float]:
    """(expected remaining output, expected remaining minutes) for one player."""
    hist = season[season._n == row._n]
    # recent role matters more than the season average (rotations change)
    season_min = (0.5 * hist["min"].mean() + 0.5 * hist.sort_values("game_date")["min"].tail(5).mean()
                  if len(hist) else max(row["min"], 1.0) * GAME_MIN / max(game["played"], 1))
    season_rate = (hist[stat].sum() / hist["min"].sum()) if len(hist) and hist["min"].sum() > 0 else 0.0
    tonight_rate = row[stat] / row["min"] if row["min"] > 0 else season_rate
    # tonight's rate is noisy: half weight only after 60 minutes (scoring) / 40 (boards, assists)
    w = row["min"] / (row["min"] + (60.0 if stat in ("pts", "3pm") else 40.0))
    rate = w * tonight_rate + (1 - w) * season_rate
    left_game = max(GAME_MIN - game["played"], 0.0)
    starter = row.get("starter", 0) == 1
    blend = HT_MINUTES_BLEND and HT_BLEND_WINDOW[0] <= game["played"] <= HT_BLEND_WINDOW[1]
    if blend:
        # user OK Dec 11 (proposal 1 of the Dec 11 review): late 2nd quarter / halftime, the game total is a blend of
        # the usual minutes and tonight's first-half pace. First-half minutes carry forward: players under 0.9x of
        # their usual pace by the half got 0.53-0.83x of the old projection (1,150 player-games).
        w, k = HT_BLEND["starter" if starter else "bench"]
        pace = row["min"] / max(game["played"], 1.0) * GAME_MIN
        mins_left = min(max(w * season_min + (1 - w) * pace * k - row["min"], 0.0), left_game)
        f = row.get("fouls", row.get("pf", 0))
        f = 0.0 if f is None or pd.isna(f) else float(f)
        if f == 4:
            mins_left *= HT_FOUL_FOUR_CUT
        elif f == 3 and _truthy(row.get("foul3_late")):
            mins_left *= HT_FOUL_LATE3_CUT
    else:
        # tonight's minutes pace counts when a player is clearly in a bigger role than usual
        pace_min = row["min"] / max(game["played"], 1.0) * GAME_MIN * 0.9 if game["played"] >= 12 else 0.0
        mins_left = min(max(max(season_min, pace_min) - row["min"], 0.0), left_game)
    # MISTAKES #57 (Dec 14): the cut started at 24 minutes played, but the halftime check runs from 18 (late Q2), so a
    # late-Q2 snapshot of a 20+ game priced starters 15% higher than the same game at the half (Kyshawn George, -24).
    if (blend or 24 <= game["played"]) and game["played"] < 36 and game["lead"] >= 20 and row.get("starter", 0) == 1:
        mins_left *= 0.85                                 # big halftime lead: starters' 4th is at risk
    if game["played"] >= 36 and game["lead"] >= 20:      # garbage time is coming
        if row.get("starter", 0) == 1:
            mins_left *= 0.5 if game["played"] >= 40 else 0.8                      # starters sit late
        else:
            mins_left = min(mins_left * 1.4 + 2.0, left_game)                      # bench plays more
    # Foul trouble (Dec 9 review, user OK Dec 9): starters with 3+ first-half fouls played 0.92x the second-half
    # minutes this function projects vs 1.03x for 0-2 fouls (182 vs 2,248 player-games) -> 0.89x; 5 fouls entering
    # the 4th played 0.83x of a usual 4th (18 games). 4 fouls entering the 4th made no difference (167).
    fouls = row.get("fouls", row.get("pf", 0))
    fouls = 0.0 if fouls is None or pd.isna(fouls) else float(fouls)
    if row.get("starter", 0) == 1 and game["played"] <= 26 and fouls >= 3 and not blend:
        mins_left *= FOUL_HALF_CUT                        # the blend already reads the fouls (Dec 11 review)
    elif fouls >= 5:
        mins_left *= FOUL_FIVE_CUT
    return rate * LIVE_CAL.get(stat, 1.0) * mins_left, mins_left


def price_live(board: pd.DataFrame, box_now: pd.DataFrame, season_box: pd.DataFrame, game: dict) -> pd.DataFrame:
    from .pricing import implied_prob
    season_box = season_box.assign(_n=season_box.player.map(P._norm))
    box_now = box_now.assign(_n=box_now.player.map(P._norm)).set_index("_n", drop=False)
    rows = []
    for r in board.dropna(subset=["line", "over"]).itertuples(index=False):
        n = P._norm(r.player)
        if n not in box_now.index:
            continue
        b = box_now.loc[n]
        if isinstance(b, pd.DataFrame):
            b = b.iloc[0]
        cur = float(b[r.stat])
        exp_left, mins_left = project(b, season_box, game, r.stat)
        heat = heat_ratio(b, season_box)
        if r.stat == "ast" and heat >= HOT:
            # a player on a scoring heater looks for his own shot: a few fewer assists the rest of the way
            exp_left *= HOT_AST
        need = int(np.floor(r.line)) + 1 - cur            # more needed to cash the over
        if need <= 0:
            p_over = 1.0
        elif exp_left <= 0:
            p_over = 0.0
        else:
            k = DISP[r.stat] * 2.0          # in-game remainder is more volatile than a full game
            rr = 1 / k
            p_over = float(nbinom.sf(need - 1, rr, rr / (rr + exp_left)))
        hist = season_box[season_box._n == n]
        is_role = (hist.starter.mean() < 0.8) if len(hist) else True
        lead_team = b["team"] == game["leader"]
        edge = p_over - implied_prob(r.over)
        rows.append(dict(
            stale=bool(abs(edge) > 0.25 or (need <= 0)),
            game=f"{game['away']} @ {game['home']} ({game['detail']}, {game['away_score']:.0f}-{game['home_score']:.0f})",
            player=r.player, team=b["team"], stat=r.stat, line=r.line, over=r.over, under=r.under,
            now=cur, mins=round(float(b["min"]), 1), mins_left=round(mins_left, 1), need=max(need, 0),
            exp_left=round(exp_left, 1), model_over=round(p_over, 3),
            edge_over=round(p_over - implied_prob(r.over), 3),
            edge_under=round((1 - p_over) - implied_prob(r.under), 3) if pd.notna(r.under) else np.nan,
            # rule 10: role players on the team in control, low rungs only
            rule10=bool(lead_team and game["lead"] >= 10 and need <= max(2, 0.6 * exp_left)),
            role=is_role,
            heat=round(heat, 2), hot=bool(heat >= HOT),
            # for preflight --live (MISTAKES #20): fouls so far and the period, so foul trouble is visible
            pf=float(b["fouls"]) if "fouls" in b.index and pd.notna(b["fouls"]) else np.nan,
            foul3_late=bool(_truthy(b["foul3_late"])) if "foul3_late" in b.index else np.nan,
            period=int(game.get("period", 0) or 0),
            # MISTAKES #28 (Dec 11 review): tonight's starter flag, the one `project` uses for the foul cut. `role` is
            # the season read (under 80% starts), so LaRavia (started tonight, role=True) was taken for a bench player
            starter=int(b["starter"]) if "starter" in b.index and pd.notna(b["starter"]) else np.nan,
            # the player's team's margin (+ leading, - trailing), for the halftime playbook
            team_lead=float(game["lead"] if lead_team else -game["lead"]),
        ))
    return pd.DataFrame(rows)


# ---- Halftime playbook (Dec 10 review; the user asked for halftime props built on what past halftimes taught) ----
# 1,505 halftime and late-2nd-quarter lines from 7 nights (Nov 25 - Dec 8) graded against the final box scores at
# DK's live price. DK's live price was well calibrated; this model was not (it said 75%, 61% happened; it said
# 25%, 42% happened), so the filters below come from the game situation, not the model edge. What held up in
# both November and December:
#   - overs only: live unders lost in every stat in both months (-9.0%; threes unders -14.9%)
#   - the player's team within 5 either way (+10.6%, 214 lines). Leading 6-14: -10% (starters rest, the pace
#     slows; rule 10 overs at halftime lost 17%, 105 lines). Trailing 6+: flat (+0.4%, 76).
#   - needs no more than the projection of what's left (need <= exp_left); needing more lost about 8%
#   - points, threes, rebounds. No assists: -10.7% even inside every other filter (38 lines)
#   - skip points needing 3-4 (-21%) and rebounds needing 3-4 (-14%, 180): DK prices those rungs high
#   - skip +111 to +150 (-13%; December -22%)
#   - order: bench players first (+12.5% in both months, 126 lines), then threes (+10%), then points needing 8+
# Inside these filters the model edge did not help in November, so the 10% live minimum stays as it is.
HT_MAX_LEAD = 5
# User OK, Dec 30 ("Yes stop blocking half time over"): an over that passes everything else on a team up 6-14 is shown
# with a WARN, at a $0 stake. The -10% above didn't repeat: 31-10 on new lines Dec 20-29, 67-32 on every graded line
# (history/reviews/2026-12-30.md, section 8). Up 15+ (36-28, +4%) and down 6+ (53-47, -2%) stay BLOCKs.
HT_LEAD_BLOCK = 15
HT_LEAD_CAUTION = True
HT_STATS = ("pts", "3pm", "reb")
HT_SKIP_NEED = {"pts": (3, 4), "reb": (3, 4)}
HT_PLUS = (111, 150)
_GAME_RE = re.compile(r"^(\S+) @ (\S+) \(.*?(\d+)-(\d+)\)$")


def team_lead_of(row) -> float:
    """The player's team's margin (+ leading). From the snapshot column, or from the game text for older snapshots
    ("A @ H (Halftime, a-h)": away score first)."""
    v = row.get("team_lead", np.nan)
    if v is not None and pd.notna(v):
        return float(v)
    m = _GAME_RE.match(str(row.get("game", "")))
    if not m:
        return np.nan
    away, home, a, h = m.group(1), m.group(2), float(m.group(3)), float(m.group(4))
    if row.get("team") == away:
        return a - h
    if row.get("team") == home:
        return h - a
    return np.nan


def halftime_why(row, min_edge: float | None = LIVE_MIN_EDGE) -> list[str]:
    """Why a live OVER fails the halftime playbook (empty list = it passes). min_edge=None skips the edge check
    (preflight checks the edge on its own)."""
    why = []
    stat, need, exp_left = row["stat"], float(row["need"]), float(row["exp_left"])
    lead = team_lead_of(row)
    if bool(row.get("stale", False)):
        why.append("stale row")
    if stat not in HT_STATS:
        why.append(f"{stat} over: halftime assist overs lost 10.7% even inside the playbook")
    if pd.isna(lead):
        why.append("score unknown")
    elif lead > HT_MAX_LEAD:
        why.append(f"team up {lead:.0f}: " + (
            "overs on teams up 6-14 went 67-32 since Nov 25, but the lead split was picked after the results: $0 stake"
            if lead < HT_LEAD_BLOCK else
            "halftime overs on teams up 15+ only broke even (36-28, +4%, starters rest and the pace slows)"))
    elif lead < -HT_MAX_LEAD:
        why.append(f"team down {-lead:.0f}: halftime overs on teams down 6+ broke even (0%)")
    if need > exp_left:
        why.append(f"needs {need:.0f}, projected {exp_left:.1f} more: needing more than the projection lost about 8%")
    rng = HT_SKIP_NEED.get(stat)
    if rng and rng[0] <= need <= rng[1]:
        why.append(f"{stat} over needing {need:.0f}: DK prices that rung high ({'-21%' if stat == 'pts' else '-14%'})")
    price = row.get("over", np.nan)
    if pd.notna(price) and HT_PLUS[0] <= float(price) <= HT_PLUS[1]:
        why.append(f"price {float(price):+.0f}: halftime overs at +111 to +150 lost 13%")
    if min_edge is not None and float(row.get("edge_over", -1)) < min_edge:
        why.append(f"edge {float(row.get('edge_over', 0)):+.1%} is under the {min_edge:.0%} live minimum")
    return why


def lead_caution(row, min_edge: float | None = LIVE_MIN_EDGE) -> bool:
    """An over on a team up 6-14 that fails nothing else in the playbook: shown with a WARN at a $0 coded stake (user OK,
    Dec 30); fun mode may bet it at 5% of the Challenge balance (`funmode.halftime_bets`, user OK Jan 1). `halftime_why` still lists the lead, so these never count as playbook overs in the record."""
    lead = team_lead_of(row)
    if not HT_LEAD_CAUTION or pd.isna(lead) or not HT_MAX_LEAD < lead < HT_LEAD_BLOCK:
        return False
    return all(w.startswith("team up") for w in halftime_why(row, min_edge))


def ht_tier(row) -> int:
    """1 bench threes, 2 other bench, 3 starter threes, 4 starter points needing 8+, 5 the rest."""
    bench = bool(row.get("role", False))
    if bench:
        return 1 if row["stat"] == "3pm" else 2
    if row["stat"] == "3pm":
        return 3
    return 4 if row["stat"] == "pts" and float(row["need"]) >= 8 else 5


def halftime_playbook(priced: pd.DataFrame, min_edge: float = LIVE_MIN_EDGE) -> pd.DataFrame:
    """The priced live board plus team_lead, ht_ok, ht_caution (team up 6-14 and nothing else wrong: WARN, $0), ht_why
    and ht_tier; playbook overs first, then the caution lines, best tier first."""
    if priced.empty:
        return priced.assign(team_lead=[], ht_ok=[], ht_caution=[], ht_why=[], ht_tier=[])
    df = priced.copy()
    df["team_lead"] = [team_lead_of(r) for _, r in df.iterrows()]
    whys = [halftime_why(r, min_edge) for _, r in df.iterrows()]
    df["ht_ok"] = [not w for w in whys]
    df["ht_caution"] = [lead_caution(r, min_edge) for _, r in df.iterrows()]
    df["ht_why"] = ["; ".join(w) for w in whys]
    df["ht_tier"] = [ht_tier(r) for _, r in df.iterrows()]
    return df.sort_values(["ht_ok", "ht_caution", "ht_tier", "edge_over"],
                          ascending=[False, False, True, False]).reset_index(drop=True)


def props_anyway(board: pd.DataFrame, min_edge: float = LIVE_MIN_EDGE) -> pd.DataFrame:
    """Halftime "props anyway" (Dec 13 review, user OK Dec 13): when the playbook finds nothing, offer only overs that
    fail the score filter (team up or down 6+) and nothing else, at the live edge minimum. 96 such lines made about
    +10%; 13-7 on Dec 12. Everything else that fails stays off the list."""
    if board is None or board.empty:
        return board
    keep = []
    for _, r in board.iterrows():
        why = halftime_why(r, min_edge)
        keep.append(bool(why) and all(w.startswith(("team up", "team down")) for w in why))
    return board[keep]


def check(event_map: dict[str, str] | None = None, force: list[str] | None = None,
          min_edge: float = LIVE_MIN_EDGE, after_q1: bool = False) -> tuple[list[dict], pd.DataFrame, int | None]:
    """One live check. event_map: ESPN id -> Odds API event id (built automatically if omitted)."""
    from .sources import oddsapi
    games = live_games()
    import os
    if not os.environ.get("ODDS_API_KEY"):
        print("ODDS_API_KEY not set: showing live scores only (add the key in the environment settings).")
        return games, pd.DataFrame(), None
    season_box = P.load_boxscores(2027)
    if event_map is None:
        evs = oddsapi.events()
        lookup = {(oddsapi.TEAM_ABBR.get(e["away_team"]), oddsapi.TEAM_ABBR.get(e["home_team"])): e["id"] for e in evs}
        event_map = {g["espn_id"]: lookup.get((g["away"], g["home"])) for g in games}
    out, remaining = [], None
    for g in games:
        if not (worth_betting(g) or (force and (g["home"] in force or g["away"] in force))
                or (after_q1 and 12 <= g["played"] < 26)):          # just past the 1st quarter
            continue
        eid = event_map.get(g["espn_id"])
        if not eid:
            continue
        board, remaining = oddsapi.props([eid])
        if board.empty:
            continue
        box = live_box(g["espn_id"], g)
        if clock_wrong(box, g):
            print(f"CLOCK WRONG {g['away']} @ {g['home']} ({g['detail']}): ESPN's clock says {g['played']:.0f} minutes "
                  f"played, the box score has a player at {box['min'].max():.0f}. Not priced; run it again.")
            continue
        out.append(price_live(board, box, season_box, g))
    priced = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    return games, priced, remaining
