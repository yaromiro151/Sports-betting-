"""Preflight: every pick is checked against past mistakes before it goes to the user.

Each check here exists because a real pick went wrong. MISTAKES.md lists them, and a new mistake
should end up as a new check here, with a test.

Verdicts:
  BLOCK  do not bet (a rule says no, or the data contradicts the pick)
  WAIT   hold until news clears (questionable player or teammate)
  WARN   allowed, but the auditor must write one line on why it is still fine
  PASS   nothing found

Usage: python -m sportsedge.preflight 2026-12-06 [--wx TEN,CHI] [--csv extra_picks.csv]
       python -m sportsedge.preflight 2026-12-08 --csv live_picks.csv --live data/nba_live_2026-12-08_samem_half.csv
       (live picks: priced from the live snapshot, written to <date>-live-<snapshot>.csv)
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .props import _norm

ROOT = Path(__file__).resolve().parent.parent
PASS_REC = {"pass_yds", "pass_cmp", "pass_att", "pass_tds", "pass_int", "rec", "rec_yds"}
LOW_COUNT = {"pass_tds", "pass_int", "anytime_td", "3pm"}   # too small for ratio checks
NON_QB = {"rec", "rec_yds", "rush_att", "rush_yds", "anytime_td"}
OUT = {"Out", "Doubtful", "Injured Reserve", "Suspension"}
RANK = {"BLOCK": 3, "WAIT": 2, "WARN": 1, "PASS": 0}


def _side_cols(side: str) -> tuple[str, str]:
    return ("over", "under") if side == "over" else ("under", "over")


def _ratio_checks(r, out: list, live: bool = False) -> None:
    """Line far from his history means a role or news change. Model far from line means a data error.
    `live`: the pick is a live pick and `r` is the PREGAME board row, so the messages say "pregame" (MISTAKES #30:
    the TNF halftime run quoted "model 1.4 vs line 2.5" for Doubs O4.5 catches; 2.5 was the pregame line)."""
    if r["stat"] in LOW_COUNT:
        return
    pre = "pregame " if live else ""
    season, line, mu = r.get("season"), r["line"], r.get("mu")
    if pd.notna(season) and season >= 3 and line > 0:
        q = line / season
        if q > 1.35 or q < 0.7:
            out.append(("BLOCK", f"{pre}line {line} vs season avg {season:.1f}: role or news changed (new role = new history)"))
        elif q > 1.2 or q < 0.8:
            out.append(("WARN", f"{pre}line {line} vs season avg {season:.1f}: check role"))
    if pd.notna(mu) and line > 0 and abs(mu / line - 1) > 0.35:
        out.append(("BLOCK", f"{pre}model {mu:.1f} vs line {line}: data error or news the model doesn't know (weather, QB, role)"))


MIN_SHRUNK_EDGE = 0.015   # CHALLENGE.md's bar; the Dec 8 11:47 audit dropped White's under at +1.4% on it


def stake_check(r, side: str, sport: str | None = None) -> dict | None:
    """The edge and stake `staking.single` gives this pick at the board's DK prices: the learned model weight
    blended with DK's own no-vig price. Dec 8, Tatum U2.5 threes: the pick came in at +3.2% and $4 from a hand blend
    toward Pinnacle's fair price; the function gives +0.9% and $2. These are the numbers to quote."""
    if pd.isna(r.get("model_over")):
        return None
    col, other_col = _side_cols(side)
    price, other = r.get(col), r.get(other_col)
    if price is None or pd.isna(price):
        return None
    from .staking import single
    mp = r["model_over"] if side == "over" else 1 - r["model_over"]
    return single(mp, price, other=None if other is None or pd.isna(other) else other, side=side, sport=sport)


# Dec 13 review (user OK Dec 13): NBA pregame unders with a 20%+ raw model edge went 15-17, -4.1u (model 79%, hit 47%,
# 32 picks); 10-20% went 26-21, +2.5u. Since Dec 6 the ones kept through the "too big" WARN went 1-5. NBA only: the
# evidence is NBA, and NFL raw edges get re-priced by the auditor (Milton, Dec 13: 30% raw, +2.1% re-priced).
RAW_UNDER_BLOCK = 0.20


def off_board_line(r: dict, line: float) -> list:
    """MISTAKES #44 (Dec 13, SNF): a pregame pick on a line the board doesn't have (an alt rung) is matched to the
    nearest board row, so the edge, price and model checks below are the board line's, not the pick's. Love 250+ pass
    yds (DK alt -171) came out as "shrunk edge -1.9% at DK -112 (p 0.510)": the 268.5 main line. Say so, so nobody
    quotes it as the pick's (the live path BLOCKs a line mismatch already, #30)."""
    bl = r.get("line")
    if bl is None or pd.isna(bl) or float(bl) == float(line):
        return []
    return [("WARN", f"line {line:g} isn't on the DK board: the model, edge and market checks here are for DK's "
                     f"{float(bl):g} line; price the {line:g} rung with staking.single at its own DK price")]


def _market_edge(r, side: str, out: list, live: bool = False, block_under_at: float | None = None,
                 sport: str | None = None) -> None:
    ok = r.get(f"mkt_ok_{side[0]}")
    if ok is not None and pd.notna(ok) and not bool(ok):
        out.append(("BLOCK", "pregame market check: DK was 3+ pts worse than a solid read before tip (no live market "
                             "read; kept until the user decides)" if live else
                             "market check: DK 3+ pts worse than a solid read"))
    if live:
        return          # the edge lines below use the pregame price and model: live picks get live_checks instead
    from .pricing import implied_prob
    mp = r["model_over"] if side == "over" else 1 - r["model_over"]
    price = r[_side_cols(side)[0]]
    if pd.notna(price):
        e = mp - implied_prob(price)
        if side == "under" and block_under_at is not None and e >= block_under_at:
            out.append(("BLOCK", f"raw edge {e:.0%} on a pregame under: NBA unders at 20%+ raw edge went 15-17, -4.1u "
                                 "(model 79%, hit 47%; user OK Dec 13)"))
        elif side == "over":
            # Dec 15 review, proposal 4 (user OK Dec 15): measure the over "too big" BLOCK against DK's no-vig price.
            # Carter O7.5 reb PASSed at -136 and BLOCKed at -129 with no news; against the no-vig price his raw edge
            # was 18.6-19.7% at every price. Low confidence on the size (the over raw-edge BLOCK is 4-5, 9 picks).
            other = r.get(_side_cols(side)[1])
            if other is not None and pd.notna(other):
                po, pu = implied_prob(price), implied_prob(other)
                e_nv = mp - po / (po + pu)
            else:
                e_nv = e
            if e_nv >= 0.15:
                out.append(("BLOCK", f"raw edge {e_nv:.0%} vs DK's no-vig price: too big, find the reason before "
                                     "betting"))
        elif e >= 0.15:
            out.append(("WARN", f"raw edge {e:.0%}: too big, find the reason before betting"))
    s = stake_check(r, side, sport)
    if s is not None and s["edge"] < MIN_SHRUNK_EDGE:
        out.append(("WARN", f"shrunk edge {s['edge']:+.1%} at DK {price:+.0f} is under the {MIN_SHRUNK_EDGE:.1%} bar "
                            f"(staking.single: p {s['p_shrunk']:.3f}, stake ${s['stake']:.0f}); quote these, "
                            "not a blend toward another book"))


RECV_MATE_TGT = 4.0   # a regular target-mate: 4+ targets a game in the games he played for the team


def receiver_room_change(w: pd.DataFrame, priced: pd.DataFrame, status: dict, team: str, player: str) -> list[str]:
    """MISTAKES #27 (Dec 10): Jefferson O7.5 catches was priced from his 4 games with Cousins (13.5 targets), and
    Jordan Addison (5 targets a game) missed 3 of them, then returned on a 41% snap count; he was a full participant
    for tonight. A receiver priced from a short current-QB window whose regular target-mate missed half or more of
    it, and is back today (played the team's last game or has a prop on today's board, not Out), is priced from a
    room that won't be on the field. Mirrors MISTAKES #23 (backfield) for receivers."""
    from .nflprops import _starting_qbs, MIN_QB_GAMES
    board = priced if "stat" in priced.columns else None
    main, cur = _starting_qbs(w, board)
    if team not in cur:
        return []
    weeks = set(main[(main.team == team) & (main._n == _norm(cur[team]))].week)
    tw = w[w.team == team].assign(_n=w.player.map(_norm))
    n = _norm(player)
    window = set(tw[(tw._n == n) & tw.week.isin(weeks)].week)
    if len(window) < MIN_QB_GAMES:          # `nflprops.price` didn't use a current-QB window for him
        return []
    last = tw.week.max()
    on_board = set(priced.player.map(_norm)) if "player" in priced.columns else set()
    out = []
    for m, g in tw[tw._n != n].groupby("_n"):
        if g.targets.mean() < RECV_MATE_TGT or status.get(m, "") in OUT:
            continue
        if not (last in set(g.week) or m in on_board):
            continue
        missed = len(window - set(g.week))
        if 2 * missed >= len(window):
            out.append(f"receiver room: {g.player.iloc[-1]} ({g.targets.mean():.1f} targets a game) missed {missed} of "
                       f"the {len(window)} games in his {cur[team]} history and is back today: his targets there may "
                       "run high")
    return out


def nfl_checks(picks: pd.DataFrame, priced: pd.DataFrame, w: pd.DataFrame, inj: pd.DataFrame,
               wx_homes: set, zero_filled: bool = False, live: pd.DataFrame | None = None) -> list[list]:
    """`live`: an NFL live snapshot (`nfllive.check`). Extra picks are then live picks: judged on the live row
    (line, stale, QB change, the live price and model) with the pregame board's reads labelled "pregame"
    (MISTAKES #30, the NFL side of #20)."""
    status = {_norm(p): s for p, s in zip(inj.player, inj.status)} if not inj.empty else {}
    from .nflprops import qb_changes
    qb_out = qb_changes(w, inj, priced if "stat" in priced.columns else None)
    per_week = w.groupby("week").team.nunique()
    complete = int(per_week[per_week >= 20].index.max()) if (per_week >= 20).any() else int(w.week.max())
    team_last = w.groupby("team").week.max()
    res = []
    for p in picks.itertuples(index=False):
        out = []
        m = priced[(priced.player.map(_norm) == _norm(p.player)) & (priced.stat == p.stat)]
        m = m.iloc[(m.line - p.line).abs().argsort()] if len(m) else m
        g = w[w.player.map(_norm) == _norm(p.player)].sort_values("week")
        team = g.team.iloc[-1] if len(g) else "?"
        home = p.game.split(" @ ")[-1]
        if team != "?" and team not in p.game.split(" @ "):
            out.append(("BLOCK", f"data says he plays for {team}, not in {p.game}"))
        st = status.get(_norm(p.player), "")
        if st in OUT:
            out.append(("BLOCK", f"player is {st}"))
        elif st == "Questionable":
            out.append(("WAIT", "player is questionable"))
        if team in qb_out and p.stat in PASS_REC:
            out.append(("BLOCK", f"QB change: history is with {qb_out[team]}, who is not starting today"))
        if home in wx_homes:
            if p.side == "over" and p.stat in PASS_REC:
                out.append(("BLOCK", f"weather at {home}: no passing/receiving overs"))
            if p.side == "under" and p.stat in ("rush_att", "rush_yds"):
                out.append(("BLOCK", f"weather at {home}: no rushing unders"))
        if team in team_last.index and team_last[team] < complete - 1:
            out.append(("WARN", f"{team}'s last game in data is week {team_last[team]}: data may be stale"))
        if p.side == "over" and p.stat in ("rec", "rec_yds") and team != "?":
            out += [("WARN", msg) for msg in receiver_room_change(w, priced, status, team, p.player)]
        if len(g) < 3:
            out.append(("BLOCK", f"only {len(g)} games of history"))
        elif len(g) < 5:
            out.append(("WARN", f"only {len(g)} games of history"))
        if p.stat in NON_QB and len(g) and not zero_filled:
            # MISTAKES #13: count team games, not player rows. `nflprops.weekly` fills zero games from snap counts;
            # when that couldn't run, a fringe player's zero games are invisible (after the fill, the gaps left are
            # games he didn't play, which is 39% of receiving/rushing props on Dec 6: too common to WARN on)
            from .nflprops import missing_team_games
            k, n, _ = missing_team_games(w, p.player)
            if k:
                out.append(("WARN", f"no row for {k} of {team}'s {n} games since his first and no snap counts to tell "
                                    "zero games from missed ones: his average and hit rate may run high"))
        is_live = live is not None and getattr(p, "source", "") == "extra"
        if len(m):
            r = m.iloc[0].to_dict()
            if not is_live:
                out += off_board_line(r, p.line)
            if p.side == "over" and not bool(r.get("rule_ok", True)):
                out.append(("BLOCK", f"{'pregame ' if is_live else ''}rule: {r.get('note') or 'not rule-ok'}"))
            _ratio_checks(r, out, live=is_live)
            _market_edge(r, p.side, out, live=is_live, sport="nfl")
        else:
            out.append(("WARN", "not on today's priced board: can't re-check model or market"))
        if is_live:
            out += nfl_live_checks(p, live_row(live, p.player, p.stat, p.line))
        res.append([p, team, out])
    return res


def fresh_absence_note(who: str, avg_min: float, qg: pd.DataFrame, g: pd.DataFrame, dates: list) -> str:
    """MISTAKES #59 (Dec 14): the WARN said "just went out" for a 2nd straight absence too (Luka Doncic, Payton
    Pritchard, Terrence Shannon Jr.), and the LAL halftime deep look read Luka as out for the first time with "the live
    model's history is with the star". He had also missed LAL's last game (Dec 10) and 2 before it. Say which it is,
    and how many of this player's games were already without him."""
    without = int((~g.game_date.isin(set(qg.game_date))).sum()) if len(g) else 0
    if dates and qg.game_date.max() == dates[-1]:
        head = f"fresh absence: {who} ({avg_min:.0f} min) just went out (played the team's last game)"
    else:
        head = (f"fresh absence: {who} ({avg_min:.0f} min) is out again: he sat the team's last game too, so this is "
                "not his first game out")
    return f"{head}; {without} of this player's {len(g)} games were without him; usage may rise"


def live_stake_line(side: str, lr: dict, mp: float, price: float) -> tuple[str, str]:
    """MISTAKES #58 (Dec 14): a halftime stake worked out by hand without DK's other side (`other=`) came out about 3x
    the coded one (Bam O28.5: $3.83 against $1.22 on $500). Print what `staking.single(live=True)` gives at the live
    DK price with the other side passed, so the number quoted to the user is the coded one. Informational: it never
    changes the verdict."""
    from .staking import BANKROLL, OVERROUND, single
    other_col = "under" if side == "over" else "over"
    other = lr.get(other_col)
    other = None if other is None or pd.isna(other) else float(other)
    st = single(mp, float(price), other=other, live=True)
    vs = (f"other=DK {other_col} {other:+.0f}" if other is not None
          else f"no DK {other_col} price, so a {OVERROUND - 1:.1%} margin is assumed")
    return ("PASS", f"coded stake: staking.single(live=True, {vs}) gives p {st['p_shrunk']:.3f}, edge "
                    f"{st['edge']:+.1%}, stake ${st['stake']:.0f} on ${BANKROLL:.0f}. Quote this stake, not a hand-run")


def nfl_live_checks(p, lr: dict | None) -> list:
    """An NFL live pick judged on the live board (MISTAKES #30). BLOCK when it isn't in the snapshot, the live line
    isn't the pick's, or the row is stale or a QB change; otherwise quote the live DK price and live model. No live
    minimum edge is coded for the NFL (RULES: none set), so the edge is shown, not judged."""
    from .pricing import implied_prob
    if lr is None:
        return [("BLOCK", "not in the live snapshot: no live price or live projection to check (re-run the live check)")]
    out = []
    if float(lr["line"]) != float(p.line):
        out.append(("BLOCK", f"live line is {lr['line']:g}, not {p.line:g}: re-run the live check before pricing it"))
    if bool(lr.get("qb_change", False)):
        out.append(("BLOCK", f"live row is a QB change: {lr.get('note') or 'season rates are another QB'}"))
    elif bool(lr.get("stale", False)):
        out.append(("BLOCK", "live row is stale (edge over 25% or already decided): the price or the projection is off"))
    col = "over" if p.side == "over" else "under"
    price = lr.get(col)
    if price is None or pd.isna(price) or pd.isna(lr.get("model_over")):
        out.append(("BLOCK", f"no live DK {col} price or live model for this line"))
        return out
    mp = float(lr["model_over"]) if p.side == "over" else 1 - float(lr["model_over"])
    need = lr.get("need", float("nan"))
    if p.side == "over" and p.stat in TINY_NEED_STATS and pd.notna(need) and 0 < float(need) <= TINY_YARDS_NEED:
        out.append(("WARN", f"needs only {float(need):g} more yards: the live model's yards curve has no 'no more "
                            "touches' outcome, so it reads a few yards as near-certain. NFL halftime yardage overs "
                            "needing 1-5 went 24 of 63 (38%) while the model said 62% and DK's no-vig 46%; 36 of the 63 "
                            "gained nothing after the snapshot (Dec 14 review). Price it at DK's number"))
    out.append(("PASS", f"live edge {mp - implied_prob(price):+.1%} at live DK {price:+.0f} (live model {mp:.1%}, "
                        f"{lr.get('now', float('nan')):g} so far, needs {lr.get('need', float('nan')):g})"))
    out.append(live_stake_line(p.side, lr, mp, price))
    return out


# Dec 14 review: NFL live yardage overs that need only a few yards (Darnold O0.5 rush, Kaleb Johnson O2.5 rush, Dec 13)
TINY_NEED_STATS = ("rush_yds", "rec_yds")
TINY_YARDS_NEED = 5


def ruled_out(inj: pd.DataFrame, now=None, hours: float = 36) -> pd.DataFrame:
    """ESPN can keep a player "Day-To-Day" after he has been ruled out (Dec 6: McDaniels and Anunoby, both
    "Day-To-Day" with "has been ruled out for Sunday's game" in the comment). Treat those as Out, but only when the
    entry is recent (ESPN's `date`, last `hours`), so a comment about an earlier game doesn't block a player."""
    if inj.empty or "comment" not in inj.columns:
        return inj
    hit = inj.comment.fillna("").str.contains(r"ruled out|will not play|won't play", case=False, regex=True)
    if "date" in inj.columns:
        now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
        when = pd.to_datetime(inj.date, utc=True, errors="coerce")
        hit &= (when >= now - pd.Timedelta(hours=hours)) | when.isna()
    return inj.assign(status=inj.status.where(~hit, "Out"))


def may_return(inj: pd.DataFrame, now=None, hours: float = 36) -> pd.Series:
    """MISTAKES #78 (Dec 27): the other half of `ruled_out`. ESPN can keep a player "Out" while its own recent comment
    has him questionable for today (Shamet; 17 of 29 such players played, Dec 15-27). The comment wins."""
    if inj.empty or "comment" not in inj.columns:
        return pd.Series(False, index=inj.index)
    c = inj.comment.fillna("")
    hit = (inj.status == "Out") & c.str.contains(r"listed as (?:questionable|probable)|game-time decision", case=False,
                                                 regex=True) & ~c.str.contains("ruled out", case=False)
    if "date" in inj.columns:
        now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
        when = pd.to_datetime(inj.date, utc=True, errors="coerce")
        hit &= (when >= now - pd.Timedelta(hours=hours)) | when.isna()
    return hit


COLD_THREES = 0.7   # Dec 9 review: was 0.6. Tatum (Dec 8) missed it at 0.61x and made 7 of 11


def _new_model(r: dict | None) -> bool:
    """Was this board row priced by the Dec 31 projection? (Its rows carry the spread it used.)"""
    return r is not None and r.get("k") is not None and pd.notna(r.get("k"))


# Dec 31 (history/analysis/projection-2026-12-31): the new projection carries far less of a cold run. In 2026-27 (not in its
# fit), after a last 5 at or under 0.7x the season, the next game came in at 1.05x the projection for points, 1.03x for
# rebounds and 1.03x for threes, against 1.17x, 1.13x and 1.21x with the old base. The WARNs stay; only the text changes.
COLD_NEW = "; the projection already allows for most of it, so the cold run is never the reason for the under (checklist 11)"
COLD_BASE_LIFT = 1.05                      # season_base_edge: re-price the under this much higher after a cold run


def _cold_text(msg: str, m: pd.DataFrame) -> str:
    """A cold-run WARN in the words that fit the projection that priced the board row."""
    return msg.split("; ")[0] + COLD_NEW if len(m) and _new_model(m.iloc[0].to_dict()) else msg


def cold_threes(g: pd.DataFrame) -> str | None:
    """Dec 7, Fears U1.5 threes: 0.2 makes a game over his last 5 against 1.0 for the season, on steady attempts
    (3.8 vs 4.2). Makes regress, attempts are the role. For cold shooters (155 player-games) the makes-based
    model put 2+ threes at 33%; it happened 43% of the time.
    Dec 9 review (the attempts model, 20+ min, 2+ attempts, steady attempts): makes over the last 5 at 0.6-0.7x the
    season came in at 1.13x the model's threes (70 player-games), 1.06x at or below 0.6x (58), 1.00x at 0.7-0.8x
    (147). The bar moves to 0.7x; it only adds WARNs."""
    if len(g) < 10 or not {"3pm", "tpa"} <= set(g.columns):
        return None
    m_s, m_5 = g["3pm"].mean(), g["3pm"].tail(5).mean()
    a_s, a_5 = g["tpa"].mean(), g["tpa"].tail(5).mean()
    if m_s >= 1 and m_5 <= COLD_THREES * m_s and a_5 >= 0.8 * a_s:
        return (f"cold run: {m_5:.1f} threes a game last 5 vs {m_s:.1f} on steady attempts ({a_5:.1f} vs {a_s:.1f}); "
                "the misses regress, so the model's under edge is mostly noise")
    return None


def cold_points(g: pd.DataFrame) -> str | None:
    """Dec 8, Flemings U7.5 pts (lean): 2, 4, 2, 11, 4 over his last 5 (9 of 32 shooting) against 7.0 for the season,
    on his usual 6.4 shots a game. The points base (0.6 season + 0.4 last 5) carries a cold run into the projection:
    after a cold 5-game run (last 5 at most 0.7x the season, season 5+ pts) scoring came in 18% above the base
    (169 player-games in 2026-27; 1.5% for all 2,723), with or without a drop in shots."""
    if len(g) < 10 or "pts" not in g.columns:
        return None
    s, l5 = g.pts.mean(), g.pts.tail(5).mean()
    if s >= 5 and l5 <= 0.7 * s:
        return (f"cold run (points): {l5:.1f} a game last 5 vs {s:.1f} season; after cold runs scoring came in 18% "
                "above the model's base (169 player-games), so the under edge is mostly the cold run")
    return None


def cold_rebounds(g: pd.DataFrame) -> str | None:
    """Dec 11 audit (MISTAKES #32), Pritchard U2.5 reb: 2, 1, 3, 1, 2 over his last 5 against 2.9 for the season, on
    more minutes (30 vs 28). The rebounds base (0.6 season + 0.4 last 5) carries a cold run into the projection, as
    #17 found for points: with the last 5 at most 0.7x the season (season 2+ reb, 10+ games) the next game came in
    17% above the base (212 player-games in 2026-27; 26% on steady minutes, 117), back at the season level (0.99x),
    against 0.99x the base for all 2,992. Monotone: 0.6-0.7x +12%, at or below 0.6x +23%."""
    if len(g) < 10 or "reb" not in g.columns:
        return None
    s, l5 = g.reb.mean(), g.reb.tail(5).mean()
    if s >= 2 and l5 <= 0.7 * s:
        return (f"cold run (rebounds): {l5:.1f} a game last 5 vs {s:.1f} season; after cold runs rebounds came in 17% "
                "above the model's base (212 player-games), so the under edge is mostly the cold run")
    return None


COLD_BASE_BAND = 0.8                       # last 5 at or below 0.8x the season
COLD_BASE_FLOOR = {"pts": 5, "reb": 2, "ast": 2}


def season_base_edge(g: pd.DataFrame, r: dict) -> str | None:
    """MISTAKES #34 (Dec 12 audit). Brandon Miller U19.5 pts (-116) passed preflight clean at +1.6%: his last 5 were
    0.72x his season (4, 24, 12, 18, 11 vs 19.1), just above the 0.7 cold-points bar, and at his season base the edge
    is -2.7%. Ayo Dosunmu U4.5 ast (-161), last 5 at 0.74x (assists have no cold check): +2.2% on the board, +0.4%
    at his season base. The 0.6 season + 0.4 last-5 base carries a mild cold run too. Oct-Dec, last 5 at 0.7-0.8x
    the season: the next game came in 1.07x the base for points in 2025-26 (426 player-games) and 1.08x in 2026-27
    (204), 1.09x and 1.11x for assists (273, 156), 0.96-1.00x the season; at or under 0.7x assists came in 1.09x and
    1.13x (285, 111). So re-price the under at the season base (same defense and usage factors) and WARN when
    `staking.single` then gives less than the 1.5% bar: the under edge is the cold run (checklist 11).
    Threes use the attempts base and have their own check (`cold_threes`)."""
    s = r.get("stat")
    if s not in COLD_BASE_FLOOR or s not in g.columns or len(g) < 10:
        return None
    season, l5 = g[s].mean(), g[s].tail(5).mean()
    if season < COLD_BASE_FLOOR[s] or l5 > COLD_BASE_BAND * season:
        return None
    mu, line, under, over = r.get("mu"), r.get("line"), r.get("under"), r.get("over")
    if any(v is None or pd.isna(v) for v in (mu, line, under)) or line <= 0:
        return None
    from .props import DISPERSION, prob_at_least
    from .staking import single
    new = _new_model(r)
    mu_s = mu * COLD_BASE_LIFT if new else mu * season / (0.6 * season + 0.4 * l5)
    p_under = 1 - prob_at_least(mu_s, r["k"] if new else DISPERSION[s], int(np.floor(line)) + 1)
    st = single(p_under, under, other=None if over is None or pd.isna(over) else over, side="under")
    if st["edge"] >= MIN_SHRUNK_EDGE:
        return None
    if new:
        return (f"edge from the last 5 only: {l5:.1f} {s} a game last 5 vs {season:.1f} season ({l5 / season:.2f}x); at "
                f"{COLD_BASE_LIFT:.2f}x the projection (mu {mu_s:.1f}) the shrunk edge is {st['edge']:+.1%} at DK {under:+.0f}, "
                f"under the {MIN_SHRUNK_EDGE:.1%} bar. After cold runs (0.8x or less) the next game came in up to 6% above "
                "the projection in 2026-27, so the under edge may be the cold run")
    return (f"edge from the last 5 only: {l5:.1f} {s} a game last 5 vs {season:.1f} season ({l5 / season:.2f}x); at "
            f"the season base (mu {mu_s:.1f}) the shrunk edge is {st['edge']:+.1%} at DK {under:+.0f}, under the "
            f"{MIN_SHRUNK_EDGE:.1%} bar. After mild cold runs (0.7-0.8x) the next game came in 7-11% above the "
            "model's base (Oct-Dec, two seasons), so the under edge is the cold run")


HOT_BASE_BAND = 1.2                         # last 5 at or above 1.2x the season
HOT_BASE_SHRINK = 0.96                      # next game after a hot run, as a share of the model's base

# MISTAKES #41 (Dec 13): Sengun O21.5 pts passed preflight with 5 of his last 10 over. RULES Nov 29 / Dec 3: pregame
# points overs only when the last 10 clear the line 60%+ of the time (pregame points overs were 19 of 48, -26%).
# The board's rule_ok checks star and defense, not this bar.
PTS_OVER_L10 = 0.6


def points_over_l10(g: pd.DataFrame, line: float) -> str | None:
    """BLOCK text when a pregame points over clears `line` in under 60% of the player's last 10 games."""
    if g is None or len(g) < 5 or "pts" not in g.columns:
        return None
    last = g.sort_values("game_date").pts.tail(10)
    rate = float((last > line).mean())
    if rate >= PTS_OVER_L10:
        return None
    return (f"pregame points over: {int((last > line).sum())} of his last {len(last)} over {line} ({rate:.0%}); "
            "RULES Nov 29 / Dec 3 need 60%+ of the last 10")


def hot_base_edge(g: pd.DataFrame, r: dict) -> str | None:
    """MISTAKES #36 (Dec 12 override audit): the over-side mirror of #34. Moussa Diabate O9.5 pts (-112) reached the
    audit at +2.5% shrunk: his last 5 were 1.23x his season (13.0 vs 10.5, the 19 on 12 FTA), and the 0.6 season +
    0.4 last-5 base carried the hot run into the over. Oct-Dec, last 5 at 1.2-1.35x the season: the next game came in
    0.97x the model's base in 2025-26 (549 player-games) and 0.96x in 2026-27 (347). So re-price the over at 0.96x the
    base and WARN when `staking.single` then gives less than the 1.5% bar: the over edge is the hot run."""
    s = r.get("stat")
    if s not in COLD_BASE_FLOOR or s not in g.columns or len(g) < 10:
        return None
    season, l5 = g[s].mean(), g[s].tail(5).mean()
    if season < COLD_BASE_FLOOR[s] or l5 < HOT_BASE_BAND * season:
        return None
    mu, line, under, over = r.get("mu"), r.get("line"), r.get("under"), r.get("over")
    if any(v is None or pd.isna(v) for v in (mu, line, over)) or line <= 0:
        return None
    from .props import DISPERSION, prob_at_least
    from .staking import single
    mu_h = mu * HOT_BASE_SHRINK
    k = r["k"] if _new_model(r) else DISPERSION[s]
    p_over = prob_at_least(mu_h, k, int(np.floor(line)) + 1)
    st = single(p_over, over, other=None if under is None or pd.isna(under) else under, side="over")
    if st["edge"] >= MIN_SHRUNK_EDGE:
        return None
    return (f"edge from a hot run: {l5:.1f} {s} a game last 5 vs {season:.1f} season ({l5 / season:.2f}x); at "
            f"{HOT_BASE_SHRINK:.2f}x the base (mu {mu_h:.1f}) the shrunk edge is {st['edge']:+.1%} at DK {over:+.0f}, "
            f"under the {MIN_SHRUNK_EDGE:.1%} bar. After hot runs (1.2x+) the next game came in "
            + ("1-7% below the projection in 2026-27" if _new_model(r) else
               "3-4% below the model's base (Oct-Dec, two seasons)"))


HOT_BOOST_USAGE = 1.05                      # injury boost on the board (before the Dec 14 drop)
HOT_BOOST_RUN = 1.25                        # last 5 at 1.25x+ the season


def hot_boost_block(g: pd.DataFrame, r: dict) -> str | None:
    """Dec 14 (user OK; history/analysis/market-gap-2026-12-14). Quickley O8.5 ast and Barnes O29.5 pts reached the
    parlay audit with the model 8.9 assists and 33 points against every book's 6.5 and 26.5. Both had a hot run (last
    5 at 1.25x+ the season) and an injury boost (Barrett out) on top. On 17 slates, overs with both came in at 0.85 of
    the projection; the over hit 48.6% where the model said 65.3% and the market 51.3%, -11.7% at DK (109 props).
    BLOCK text for a pregame over with a 1.05+ boost on a 1.25x+ hot run."""
    s = r.get("stat")
    if s not in ("pts", "reb", "ast", "3pm") or s not in g.columns or len(g) < 5:
        return None
    boost = r.get("usage_raw", r.get("usage"))
    if boost is None or pd.isna(boost) or boost < HOT_BOOST_USAGE:
        return None
    season, l5 = g[s].mean(), g.sort_values("game_date")[s].tail(5).mean()
    if season <= 0 or l5 < HOT_BOOST_RUN * season:
        return None
    return (f"hot run plus injury boost: last 5 {l5:.1f} {s} vs {season:.1f} season ({l5 / season:.2f}x) and a "
            f"{boost:.3f} usage boost. Overs with both hit 48.6% (model 65%, market 51%), -11.7% at DK on 109 props "
            "(Dec 14 study): the hot run already carries the absence")


def replacement_starter(g: pd.DataFrame, qg: pd.DataFrame, team_dates: list) -> tuple[int, int, float] | None:
    """MISTAKES #35 (Dec 12 audit). Nate Ament U8.5 pts: Kyle Kuzma (MIL starter, 26 min on Dec 10) was ruled out,
    and Ament, a bench player (4 starts in 23 games), had started both MIL games Kuzma missed (35 and 20 min). The
    #12 "new starter" WARN only sees a start that already happened (the last game), so preflight said only "fresh
    absence: usage may rise", and the DK line (8.5 vs his 6.7) was pricing the start. RULES Dec 2: no unders on a
    likely replacement starter. Returns (starts, games, minutes) in the team's games the absent starter missed, when
    the player started 2+ of them and at least 2 in 3, and isn't a regular starter himself."""
    if "starter" not in g.columns or "starter" not in qg.columns or qg.empty or g.empty:
        return None
    if qg.starter.mean() < 0.5 or g.starter.mean() >= 0.5:
        return None
    first = qg.game_date.min()
    missed = {d for d in team_dates if d >= first} - set(qg.game_date)
    gm = g[g.game_date.isin(missed)]
    k = int(gm.starter.sum())
    if k >= 2 and k >= 2 / 3 * len(gm):
        return k, len(gm), float(gm["min"].mean())
    return None


def regular_minutes(qg: pd.DataFrame) -> float:
    """How many minutes a teammate really plays, for the WAIT (20) and fresh-absence (25) checks. Dec 8: Dort (ATL)
    left the team's last game after 4 minutes and his season average fell to 24.5, so the fresh-absence check skipped
    him on Flemings' unders (28 a game in his 7 games before). RULES (Dec 5) measure a teammate over his last 10 games;
    their median ignores one early exit. The larger of that and the season average, so it only adds flags."""
    m = qg["min"]
    return float(max(m.mean(), m.tail(10).median()))


ROSTER_WINDOW = 3     # MISTAKES #53: a trade stays news for the team's last 3 games, not only until the player plays


def roster_changes(box: pd.DataFrame, team: str, roster: list[str], dates: list) -> tuple[list, list]:
    """Dec 7: Jalen Green (PHX) was traded to NO and played 28 minutes off the bench in his first game; Fears went
    from 35 to 25 minutes and the audit said "no news". Box scores can't see a trade until the player plays.
    arrivals = rostered rotation players (15+ min) whose last game was for another team, or whose first game for
    this team is one of its last 3 (they played elsewhere before): (player, old team, minutes, games here);
    departures = regulars (20+ min) in the team's last 3 games who are no longer on the roster, including those who
    have already played for their new team.
    MISTAKES #53 (Dec 14): the first version saw an arrival only until his first game here and a departure only until
    his first game elsewhere. Fears 4+ ast (-347) reached the parlay audit with no roster line although Green (Dec 7)
    and Michael Porter Jr. (Dec 13, starting) had joined and Trey Murphy III had gone to BKN: Fears was at 24 minutes
    and 3, 2, 4 assists in the new rotation, against a 5.1 projection built on the old one."""
    on = {_norm(x) for x in roster}
    arrivals, departures = [], []
    srt = box.sort_values("game_date")
    last = srt.groupby("_n").tail(1).set_index("_n")
    avg = box.groupby("_n")["min"].mean()
    recent = set(dates[-ROSTER_WINDOW:])
    for n in on:
        if n not in last.index or avg.get(n, 0) < 15:
            continue
        mine = srt[srt._n == n]
        here = mine[mine.team == team]
        if last.at[n, "team"] != team:
            arrivals.append((last.at[n, "player"], last.at[n, "team"], float(avg[n]), 0))
        elif len(here) < len(mine) and here.game_date.min() in recent:
            before = mine[mine.game_date < here.game_date.min()]
            if len(before):
                arrivals.append((last.at[n, "player"], before.team.iloc[-1], float(avg[n]), len(here)))
    tb = box[(box.team == team) & box.game_date.isin(dates[-ROSTER_WINDOW:])]
    for n, gg in tb.groupby("_n"):
        if n not in on and gg["min"].mean() >= 20:
            departures.append((gg.player.iloc[-1], float(avg[n])))
    return arrivals, departures


# MISTAKES #52 (Dec 14): Desmond Bane 4+ threes went onto two of the user's parlays with a WARN only. Pregame NBA threes
# overs have been off since Nov 29 (3 of 12, -48%; RULES Nov 29 / Dec 3, kept off by the user on Dec 8), and
# history/learned.json lists ("nba", "3pm", "over") as disabled, but preflight BLOCKed an over only when the board's
# `rule_ok` was False, and `rule_ok` checks core rule 3 (7+ attempts, rested team), which Bane passed. Same shape as #41.
# Points overs are left to their own conditional rule (#41: 60% of the last 10); live and halftime picks are untouched.
def disabled_over(stat: str, learned: dict | None = None) -> str | None:
    """BLOCK text for a pregame NBA over whose bet type history/learned.json disables (points overs excepted)."""
    from .learn import load, is_disabled
    if stat == "pts" or not is_disabled("nba", stat, "over", learned if learned is not None else load()):
        return None
    what = {"3pm": "threes", "reb": "rebound", "ast": "assist"}.get(stat, stat)
    return (f"pregame {what} over: this bet type is off (history/learned.json disables nba {stat} over; RULES Nov 29 / "
            "Dec 3 / Dec 8). Not a parlay leg either; only the user can turn it back on")


# MISTAKES #64 (Dec 16 review): the Dec 14 weekly learn turned NBA pregame points unders off (45 bets, -12%), but only
# challenge.select read the switch; #52 had coded the over side alone. On Dec 15 four pregame points unders (Barnes,
# Bryant, Harris, Champagnie) were gated as leans with no "bet type off" line, and on Dec 16 Flagg U28.5 reached the
# parlay-leg candidates as a WAIT and Champagnie U9.5 got a WARN. A switch the gate can't see is not a switch.
def disabled_under(stat: str, learned: dict | None = None) -> str | None:
    """BLOCK text for a pregame NBA under whose bet type history/learned.json disables."""
    from .learn import load, is_disabled
    if not is_disabled("nba", stat, "under", learned if learned is not None else load()):
        return None
    what = {"pts": "points", "3pm": "threes", "reb": "rebound", "ast": "assist"}.get(stat, stat)
    return (f"pregame {what} under: this bet type is off (history/learned.json disables nba {stat} under; the weekly "
            "learn, LEARNING.md). Not a single or a parlay leg; only the user or the weekly learn turns it back on")


RETURN_RATIO = 0.9    # with the returning teammate, the stat runs at or under 0.9x its level without him


def returning_teammate(g: pd.DataFrame, tb: pd.DataFrame, stat: str, line: float, dates: list,
                       out_tonight: set | None = None) -> list[str]:
    """MISTAKES #54 (Dec 14): Scottie Barnes 30+ pts (+187) reached the parlay audit priced off a hot last 5 (37.0 vs
    28.7) that came while RJ Barrett was out (Nov 18 - Dec 7: 38.0 a game, 30+ in 5 of 6). Barrett was back for TOR's
    last 2 games (Barnes 27, 24); with him Barnes averages 24.1 and cleared 29.5 in 2 of 12. The hot-run WARN's 0.96x
    haircut is a generic regression, and the over WAIT (#37) only reads a questionable teammate who sat. WARN on an
    over when a regular teammate (20+ min) missed 2+ of the player's last 5 games, played the team's last game, and
    with him the stat runs at or under 0.9x its level without him (5+ games with, 3+ without).
    `out_tonight`: normalized names listed Out/Doubtful tonight. MISTAKES #55 (Dec 14, 19:20Z run): Barrett was ruled
    out at 17:51Z, and the WARN still told the auditor to price Barnes and Quickley "from the games with him"."""
    if not dates or stat not in g.columns or len(g) < 8:
        return []
    g = g.sort_values("game_date")
    me = _norm(g.player.iloc[-1])
    last5 = list(g.game_id.tail(5)) if "game_id" in g.columns else list(g.game_date.tail(5))
    key = "game_id" if "game_id" in g.columns else "game_date"
    out = []
    for n, qg in tb[tb._n != me].groupby("_n"):
        if out_tonight and n in out_tonight:
            continue        # not returning tonight: the games without him are the relevant ones
        played = qg[qg["min"] > 0]
        if played.empty or regular_minutes(played) < 20 or played.game_date.max() != dates[-1]:
            continue
        on = set(played[key])
        k = sum(x not in on for x in last5)
        if k < 2:
            continue
        w, wo = g[g[key].isin(on)], g[~g[key].isin(on)]
        if len(w) < 5 or len(wo) < 3 or wo[stat].mean() <= 0:
            continue
        a, b = w[stat].mean(), wo[stat].mean()
        if a > RETURN_RATIO * b:
            continue
        out.append(f"returning teammate: {played.player.iloc[-1]} ({regular_minutes(played):.0f} min) missed {k} of "
                   f"his last 5 and played the team's last game. With him: {a:.1f} {stat} a game, over {line} in "
                   f"{int((w[stat] > line).sum())} of {len(w)}; without him: {b:.1f}, {int((wo[stat] > line).sum())} "
                   f"of {len(wo)}. The recent numbers came without him: price the over from the games with him "
                   "(checklist 16)")
    return out


def cleared_teammate(g: pd.DataFrame, tb: pd.DataFrame, stat: str, line: float, dates: list, status: dict,
                     official: dict) -> list[str]:
    """MISTAKES #80 (Dec 28 review): the over WAIT for a questionable teammate who sat (#37, #78) reads the injury list, so
    it went silent when he was cleared and dropped off it: Hart O4.5 ast had a WAIT at 18:47Z and nothing after Shamet was
    cleared at 21:16Z, when the minutes it depends on really dropped. WARN on an over when a 20+ minute teammate sat the
    team's last game (and played one of its last 10) and neither list has him out or questionable now: 50 of 63 such
    players played (Dec 15-27). WARN only: DK prices these returns (overs 48.6% against 49.4%, 1,452 props)."""
    if not dates or not official or stat not in g.columns:
        return []                                   # no official report saved: "not listed" proves nothing
    from .newsfeed import name_key
    out = []
    for n, qg in tb.groupby("_n"):
        qg = qg[qg["min"] > 0]
        if n == _norm(g.player.iloc[-1]) or qg.empty or regular_minutes(qg) < 20:
            continue
        last, who = qg.game_date.max(), qg.player.iloc[-1]
        if last == dates[-1] or last not in dates[-10:] or status.get(n, "") not in ("", "Available", "Probable") \
                or official.get(name_key(who), ("",))[0] not in ("", "Available", "Probable"):
            continue
        on = g.game_date.isin(set(qg.game_date))
        w, wo = g[on], g[~on]
        out.append(f"cleared teammate: {who} ({regular_minutes(qg):.0f} min) sat the last {sum(d > last for d in dates)} and "
                   f"isn't listed out: he's likely back, so the minutes this over depends on drop. Over {line:g}: "
                   f"{int((w[stat] > line).sum())} of {len(w)} with him, {int((wo[stat] > line).sum())} of {len(wo)} "
                   "without. Price it from the games with him")
    return out


def nba_rosters(teams) -> dict:
    """ESPN rosters {abbr: [names]} for the teams in today's picks (empty on any error: the check is skipped)."""
    from .sources.espn import get_json
    base = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams"
    out = {}
    try:
        lst = get_json(base)["sports"][0]["leagues"][0]["teams"]
        ids = {t["team"]["abbreviation"]: t["team"]["id"] for t in lst}
        for t in teams:
            if t in ids:
                out[t] = [a["displayName"] for a in get_json(f"{base}/{ids[t]}/roster").get("athletes", [])]
    except Exception:
        return {}
    return out


# ---- Minutes limits (MISTAKES #86, Dec 30). NO @ DET halftime: Duren O10.5 pts passed at +22.5% while DET had him on
# a minutes restriction. ESPN's injury list drops a player once he's cleared, so nothing here saw it; the note on his
# ESPN player page did ("He'll likely have some strict minutes restrictions").
LIMIT_RE = (r"(?:minutes?|playing[- ]time|workload)[ -](?:restrictions?|limits?|limitations?|cap)\b(?! (?:his|him|the)\b)|\bpitch count\b|"
            r"restrictions? on his (?:minutes|workload|playing time)|"
            r"(?:will|could|may|might|expected to) (?:\w+ ){0,2}(?:be )?limited to (?:about |around |roughly )?\d+")
MONITORED_RE = (r"(?:minutes|workload|playing time) (?:will|could|may|might|should|(?:is|are) expected to)"
                r"(?: \w+){0,3} (?:monitored|limited|restricted|capped|managed)")
_NO_LIMIT_BEFORE = r"\b(?:no|not|without|never|won't|isn't|doesn't|wasn't|free of|shed)\b[^,;]{0,40}$"
_NO_LIMIT_AFTER = r"^[^,;]{0,25}\b(?:lifted|removed|is over)\b"


def _note_time(txt) -> pd.Timestamp:
    """ESPN's player-page time ("Wed Dec 30 14:25:50 PST 2026") as UTC; NaT when it can't be read."""
    m = re.match(r"\w+ (\w+ \d+ [\d:]+) (P[SD]T|E[SD]T|UTC|GMT) (\d{4})$", str(txt).strip())
    if not m:
        return pd.to_datetime(txt, utc=True, errors="coerce")
    off = {"PST": 8, "PDT": 7, "EST": 5, "EDT": 4}.get(m.group(2), 0)
    t = pd.to_datetime(f"{m.group(1)} {m.group(3)}", format="%b %d %H:%M:%S %Y", errors="coerce")
    return t if pd.isna(t) else (t + pd.Timedelta(hours=off)).tz_localize("UTC")


def minutes_limit(player: str, text: str) -> tuple[str, str] | None:
    """("limit" | "monitored", the sentence) when a player's own note says his minutes are limited. A sentence that says
    there is no limit, or that is about another player ("Caleb Wilson (hand) ... under a minutes restriction" in
    Essengue's note), doesn't count."""
    mine = set(_norm(player).split())       # MISTAKES #90: ESPN writes "Murphy (ankle)"; "III" used to be read as his last name
    for kind, pat in (("limit", LIMIT_RE), ("monitored", MONITORED_RE)):
        for sent in re.split(r"(?<=[a-z\d)]\.)\s+", str(text)):
            for m in re.finditer(pat, sent, re.I):
                before, after = sent[:m.start()], sent[m.end():]
                if re.search(_NO_LIMIT_BEFORE, before, re.I) or re.search(_NO_LIMIT_AFTER, after, re.I):
                    continue
                named = re.findall(r"([A-Z][\w'.-]+)(?: (?:Jr\.?|Sr\.?|II|III|IV))? \([a-z ]+\)", before)
                if named and _norm(named[-1]) not in mine:
                    continue
                return kind, sent.strip()
    return None


def nba_player_notes(players, teams) -> dict:
    """{normalized name: (note, UTC time)} from each picked player's ESPN page (empty on any error: check skipped)."""
    from .sources.espn import get_json
    base = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams"
    page = "https://site.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{}/overview"
    want, out = {_norm(p) for p in players}, {}
    try:
        lst = get_json(base)["sports"][0]["leagues"][0]["teams"]
        ids = {t["team"]["abbreviation"]: t["team"]["id"] for t in lst}
        who = {_norm(a["displayName"]): a["id"] for t in teams if t in ids
               for a in get_json(f"{base}/{ids[t]}/roster").get("athletes", [])}
        for n in want & set(who):
            r = get_json(page.format(who[n])).get("rotowire") or {}
            out[n] = (f"{r.get('headline') or ''} {r.get('story') or ''}".strip(), _note_time(r.get("published")))
    except Exception as e:
        print(f"ESPN player notes: not read ({type(e).__name__}); minutes limits are unchecked, read them by hand")
        return {}
    return out


def limit_check(player: str, side: str, notes: dict, now=None, hours: float = 36) -> tuple[str, str] | None:
    """MISTAKES #86: a stated minutes limit BLOCKs an over (pregame or live: the minutes the model expects aren't there)
    and is a WARN on an under (the line usually knows). "Monitored" is a WARN either way. Notes older than `hours` don't
    count."""
    text, when = notes.get(_norm(player), ("", pd.NaT))
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    if not text or pd.isna(when) or not now - pd.Timedelta(hours=hours) <= when <= now + pd.Timedelta(hours=1):
        return None
    hit = minutes_limit(player, text)
    if hit is None:
        return None
    kind, sent = hit
    head = "minutes limit" if kind == "limit" else "minutes limit possible (monitored)"
    tail = (": the model's minutes don't know it" if side == "over"
            else ": it helps an under, but DK's line usually knows it")
    return ("BLOCK" if kind == "limit" and side == "over" else "WARN",
            f"{head}: ESPN player note, {when:%b %d %H:%M}Z: \"{sent[:200]}\"{tail}")


# ---- Live picks (Dec 9 review, MISTAKES #20). Dec 8, SA @ MEM halftime: `preflight --csv` checked Wells O11.5 pts,
# Coward U11.5 pts and Edey O6.5 reb against the pregame board, so the edge lines quoted DK -126 / -114 / +100 and the
# pregame model, not the live -105 / -105 / -115 and the live model. Edey had 3 fouls in 6 minutes and nothing said so.

def live_row(snap: pd.DataFrame, player: str, stat: str, line: float) -> dict | None:
    """The live snapshot row (from `sportsedge live`) for this player and stat, nearest line first."""
    if snap is None or snap.empty:
        return None
    m = snap[(snap.player.map(_norm) == _norm(player)) & (snap.stat == stat)]
    if m.empty:
        return None
    return m.iloc[(m.line - line).abs().argsort()].iloc[0].to_dict()


def foul_trouble(pf, period) -> bool:
    """3+ fouls by the half, or 5+ after it. Dec 9 review, 270 games of play-by-play: starters with 3+ first-half fouls
    (10+ first-half minutes) played 0.92x the live model's second-half minutes, against 1.03x with 0-2 (182 vs 2,248
    player-games); 4 fouls entering the 4th made no difference (1.03x, 167), 5 did (0.83x of a usual 4th, 18)."""
    if pf is None or period is None or pd.isna(pf) or pd.isna(period) or period < 1:
        return False
    return (period <= 2 and pf >= 3) or (period >= 3 and pf >= 5)


# Halftime playbook vs the pregame rules (Dec 10 review). Of 204 halftime playbook overs (Nov 25 - Dec 8), the pregame
# rules (role player, not a star, low-volume threes ...) would have blocked 166, and those went +10.6% (Nov -0.7%,
# Dec +15.7%); 73 were "role player" (+14.4%). Waiving it loosens the gate: the user said OK on Dec 10 ("Ok bench
# player"). Only first-half / halftime overs that pass the whole playbook; the pregame market BLOCK still applies.
HT_PREGAME_RULE_WAIVED = True
# User, Dec 10 at halftime of the 7 PM games ("Take the blocks off"): the pregame market BLOCK is a WARN for halftime
# playbook overs. There is no live market read; the pregame one was kept "until the user decides".
HT_PREGAME_MARKET_WAIVED = True
# User OK, Dec 30: both waivers also cover overs on teams up 6-14 that pass everything else (`live.lead_caution`). The
# lead itself is a WARN there and the stake is $0. News, role, foul, stale-line and edge checks are unchanged.


def _halftime_pass(lr: dict) -> bool:
    from .live import halftime_why, lead_caution
    per = lr.get("period")
    return (per is not None and pd.notna(per) and 1 <= int(per) <= 2
            and (not halftime_why(lr, min_edge=None) or lead_caution(lr, min_edge=None)))


def live_checks(p, lr: dict | None) -> list:
    """A live pick judged on the live board: the live DK price and the calibrated live model from the snapshot.
    BLOCK under the live minimum edge (RULES Dec 3), on a stale row, or when the live line isn't the pick's."""
    from .live import LIVE_MIN_EDGE
    from .pricing import implied_prob
    if lr is None:
        return [("BLOCK", "not in the live snapshot: no live price or live projection to check (re-run the live check)")]
    out = []
    if float(lr["line"]) != float(p.line):
        out.append(("BLOCK", f"live line is {lr['line']:g}, not {p.line:g}: re-run the live check before pricing it"))
    if bool(lr.get("stale", False)):
        out.append(("BLOCK", "live row is stale (edge over 25% or already decided): the price or the projection is off"))
    col = "over" if p.side == "over" else "under"
    price = lr.get(col)
    if price is None or pd.isna(price) or pd.isna(lr.get("model_over")):
        out.append(("BLOCK", f"no live DK {col} price or live model for this line"))
        return out
    mp = float(lr["model_over"]) if p.side == "over" else 1 - float(lr["model_over"])
    e = mp - implied_prob(price)
    if e < LIVE_MIN_EDGE:
        out.append(("BLOCK", f"live edge {e:+.1%} at live DK {price:+.0f} (live model {mp:.1%}) is under the "
                             f"{LIVE_MIN_EDGE:.0%} live minimum"))
    else:   # PASS-level line: doesn't change the verdict, but the live price is always the one quoted
        # Dec 12 review: the old text ("won 43% at halftime since Dec 3, 46 sides") was a Dec 9 figure. Graded first-half
        # and halftime overs at 10%+ live edge, Nov 25 - Dec 11, one row per line: 324, +1.1% at DK's price.
        out.append(("PASS", f"live edge {e:+.1%} at live DK {price:+.0f} (live model {mp:.1%}; minimum "
                            f"{LIVE_MIN_EDGE:.0%}). The edge alone isn't enough at halftime: 10%+ live overs outside "
                            "the playbook lost 3% (249 lines), inside it they won 14.6% (75), Nov 25-Dec 11"))
    # Halftime playbook (Dec 10 review, sportsedge/live.py): first-half and halftime live picks only
    from .live import halftime_why, lead_caution
    per = lr.get("period")
    first_half = per is not None and pd.notna(per) and 1 <= int(per) <= 2
    caution = first_half and p.side == "over" and lead_caution(lr, min_edge=None)
    if caution:
        out.append(("PASS", "coded stake: $0. A halftime over on a team up 6-14 gets no stake from the model (user OK Dec 30). "
                            "Fun mode may bet it at 5% of the Challenge balance (`funmode halftime`, user OK Jan 1)"))
    else:
        out.append(live_stake_line(p.side, lr, mp, price))
    if first_half:
        if p.side == "under":
            out.append(("BLOCK", "halftime playbook: live unders lost in every stat in both months (-9.0%, "
                                 "threes unders -14.9%; 1,505 halftime lines)"))
        else:
            for w in halftime_why(lr, min_edge=None):
                out.append(("WARN" if caution else "BLOCK", f"halftime playbook: {w}"))
    if p.side == "over" and foul_trouble(lr.get("pf"), lr.get("period")):
        out.append(("WARN", foul_note(lr)))
    return out


def foul_note(lr: dict) -> str:
    """The foul-trouble WARN, saying whether the live minutes already carry a foul cut (MISTAKES #28, Dec 10).
    The old text said the minutes "ignore it" for everyone. Since Dec 9 `live.project` cuts a starter's minutes left
    to 0.89x at 3+ first-half fouls, and anyone's to 0.83x at 5 fouls. LaRavia (started, 3 fouls) was read as a
    bench player with no cut, and the audit cut his 14.5 minutes a second time; he played 15 more."""
    from . import live as _L
    from .live import FOUL_FIVE_CUT, FOUL_HALF_CUT
    pf, per = float(lr["pf"]), int(lr["period"])
    ml = lr.get("mins_left", float("nan"))
    head = f"foul trouble: {pf:.0f} fouls by period {per}; the live model's {ml:.1f} minutes left"
    st = lr.get("starter")
    if _L.HT_MINUTES_BLEND and per <= 2 and pf >= 4:
        # Dec 13 review (Ace Bailey, 4 fouls by 4:09 of the 2nd, a -340 parlay leg): the blend reads the minutes a foul
        # has already cost, not the bench time still to come. 4+ first-half fouls: 0.84x the blend's second-half
        # minutes (18 player-games, Oct 29 - Dec 12; 28% fouled out). Bailey: 16.2 projected, 8 played
        if pf == 4:
            return (f"{head} already include the {_L.HT_FOUL_FOUR_CUT}x cut for 4 first-half fouls (18 player-games, "
                    "28% fouled out; user OK Dec 13): don't cut them again. A minutes-dependent leg (needs 1 at a short "
                    "price) is still the most exposed")
        return (f"{head} come from the halftime minutes blend plus the {FOUL_FIVE_CUT}x five-foul cut: don't cut them "
                "again. 4+ first-half fouls played 0.84x the blend's second half (18, 28% fouled out)")
    if _L.HT_MINUTES_BLEND and per <= 2 and pf < 5:
        # Dec 13 review: the Dec 11 average (3+ fouls: starters 0.99x, bench 0.98x) hides two errors that cancel. A 3rd
        # foul before 6:00 of the 2nd has already cost first-half minutes: 1.15x the blend (80 player-games). One in
        # the 2nd's last 6 minutes hasn't: 0.93x (212; both eras agree). Scoot Henderson, 3rd foul at 3:19: 0.70x
        late = lr.get("foul3_late")
        if pf == 3 and late is not None and not (isinstance(late, float) and pd.isna(late)):
            if bool(late):
                return (f"{head} already include the {_L.HT_FOUL_LATE3_CUT}x cut for a 3rd foul in the 2nd's last 6 "
                        "minutes (212 player-games; user OK Dec 13): don't cut them again")
            return (f"{head} come from the halftime minutes blend, which reads a 3rd foul that came before 6:00 of the "
                    "2nd (those players played 1.15x the blend, 80): don't cut them again")
        return (f"{head} come from the halftime minutes blend (user OK Dec 11), which reads his first-half minutes. "
                "Check when the 3rd foul came: before 6:00 of the 2nd it is in them (1.15x the blend, 80 player-games): "
                "don't cut them again; in the 2nd's last 6 minutes the model cuts 0.93x only when the snapshot has "
                "foul3_late (this one doesn't): cut by hand")
    if pf >= 5 and not (per <= 2 and st is not None and pd.notna(st) and int(st) == 1):
        return (f"{head} already include the {FOUL_FIVE_CUT}x five-foul cut (5 fouls entering the 4th: 0.83x of a "
                "usual 4th, 18 games): don't cut them again")
    if st is None or pd.isna(st):
        return (f"{head} include the {FOUL_HALF_CUT}x foul cut only if he started tonight (this snapshot has no "
                "starter column: check the live box). Bench players get no cut")
    if int(st) == 1:
        return (f"{head} already include the {FOUL_HALF_CUT}x first-half foul cut for starters (182 games): "
                "don't cut them again")
    return (f"{head} have no foul cut (bench tonight). League-wide, bench players who average 18+ minutes played "
            "0.90x the second half of other bench players after 3+ first-half fouls (69 games, Dec 11 review)")


EXIT_RE = r"(?:won't|will not|did not|didn't|wouldn't|would not|isn't expected to|not expected to) return"


def in_game_exits(inj: pd.DataFrame, now=None, hours: float = 8) -> pd.DataFrame:
    """Players ESPN says won't return to tonight's game (MISTAKES #40, Dec 12). The ATL @ POR halftime audit said "no
    one left the game"; Jalen Johnson (ATL, 34 min) had left 9 minutes in with an ankle sprain ("will not return",
    04:08Z). Only recent entries (ESPN's `date`, last `hours`) count, so an old comment doesn't flag a later game."""
    if inj is None or inj.empty or "comment" not in inj.columns:
        return pd.DataFrame(columns=list(getattr(inj, "columns", [])))
    hit = inj.comment.fillna("").str.contains(EXIT_RE, case=False, regex=True)
    if "date" in inj.columns:
        now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
        now = now.tz_localize("UTC") if now.tzinfo is None else now
        when = pd.to_datetime(inj.date, utc=True, errors="coerce")
        hit &= (when >= now - pd.Timedelta(hours=hours)) & (when <= now + pd.Timedelta(hours=1))
    return inj[hit]


def ungated_live(date: str, picks: pd.DataFrame | None = None, pre_dir: Path | None = None) -> pd.DataFrame:
    """Live picks logged for `date` with no row in any live gate record (history/preflight/<date>-live-*.csv).
    MISTAKES #39 (Dec 12): the DEN @ UTAH halftime parlay (Sensabaugh 25+ pts, Ace Bailey 4+ reb at -340) went to the
    user "with a manual check only". The gate would have BLOCKed both legs (alt lines not on the snapshot, team down 10,
    wing rebounds) and WARNed Bailey's 4 first-half fouls. A BLOCKed pick the user overrides is gated; a missing one
    isn't."""
    pre_dir = Path(pre_dir) if pre_dir is not None else ROOT / "history/preflight"
    if picks is None:
        picks = pd.read_csv(ROOT / "history/prop_picks.csv")
    lv = picks[(picks.date == date) & (picks.kind == "live")]
    if lv.empty:
        return lv
    recs = [pd.read_csv(f) for f in sorted(pre_dir.glob(f"{date}-live-*.csv"))]
    rec = pd.concat(recs, ignore_index=True) if recs else pd.DataFrame(columns=["player", "stat", "side", "line"])
    seen = {(_norm(r.player), r.stat, r.side, float(r.line)) for r in rec.itertuples(index=False)}
    keep = [(_norm(r.player), r.stat, r.side, float(r.line)) not in seen for r in lv.itertuples(index=False)]
    return lv[keep]


PLAYABLE = ("Available", "Probable", "Questionable")


def official_disagrees(espn: str, official: str) -> bool:
    """The official report and ESPN point different ways on whether he plays. A player ESPN doesn't list ("") is
    treated as playing; Questionable against unlisted counts, because the pick's own check would stay silent."""
    if espn in OUT:
        return official in PLAYABLE
    if official in ("Out", "Doubtful"):
        return True
    return official == "Questionable" and espn not in ("Questionable", "Day-To-Day", "Doubtful")


def on_court(live: pd.DataFrame | None) -> set:
    """MISTAKES #85: everyone with minutes in a live snapshot (`mins`), by normalised name."""
    if live is None or live.empty or not {"player", "mins"} <= set(live.columns):
        return set()
    return set(live[pd.to_numeric(live.mins, errors="coerce") > 0].player.map(_norm))


def official_notes(player: str, team: str, tb: pd.DataFrame, status: dict, official: dict,
                   playing: set | None = None) -> list[tuple[str, str]]:
    """Dec 27 (user OK, decision 2): the official NBA injury report as a second source, WARN only. Where it and ESPN
    clearly disagreed it was right 15 of 18 times (Dec 15-27; the 51 of 55 first quoted was a grading error, MISTAKES #79),
    and nobody it listed Out played (0 of 830). The pick's own status, then teammates averaging 20+ minutes. It never sets a verdict above WARN and isn't used in pricing.
    `playing` (`on_court`, live picks only): a report saved before the tip says nothing about a man already on the floor.
    MISTAKES #85: at the Dec 29 HOU @ LAL half the gate said "Luka Doncic Questionable"; he had played 14 minutes."""
    if not official:
        return []
    playing = playing or set()
    from .newsfeed import name_key
    out = []
    mine = official.get(name_key(player))
    if mine and _norm(player) not in playing and official_disagrees(status.get(_norm(player), ""), mine[0]):
        out.append(("WARN", f"official injury report ({mine[1]:.0f}h old) has {player} {mine[0]}; ESPN has him "
                            f"{status.get(_norm(player)) or 'not listed'}: check before betting"))
    if len(tb):
        for n, qg in tb.groupby("_n"):
            who = qg.player.iloc[-1]
            hit = official.get(name_key(who))
            if n == _norm(player) or not hit or n in playing or regular_minutes(qg) < 20:
                continue
            if official_disagrees(status.get(n, ""), hit[0]):
                out.append(("WARN", f"official injury report ({hit[1]:.0f}h old) has teammate {who} {hit[0]} "
                                    f"({regular_minutes(qg):.0f} min); ESPN has him {status.get(n) or 'not listed'}: "
                                    "his minutes may be priced wrong"))
    return out


def nba_checks(picks: pd.DataFrame, priced: pd.DataFrame, box: pd.DataFrame, inj: pd.DataFrame,
               names: dict, rosters: dict | None = None, live: pd.DataFrame | None = None,
               now=None, official: dict | None = None, unfiled: set | None = None,
               notes: dict | None = None) -> list[list]:
    """`live`: a live snapshot. Extra picks ("extra" source) are then live picks, priced from it (MISTAKES #20).
    `now`: the time for the in-game exit read (default: the clock).
    `official`: the day's official injury report (`newsfeed.official_status`), WARN only.
    `unfiled`: teams that haven't filed theirs yet (`newsfeed.unfiled`), WARN only.
    `notes`: each picked player's ESPN page note (`nba_player_notes`), for a minutes limit (MISTAKES #86)."""
    full2abbr = {v: k for k, v in names.items()}
    exits = in_game_exits(inj, now) if live is not None else pd.DataFrame()
    exits = exits.assign(abbr=exits.team_name.map(full2abbr)) if not exits.empty else exits
    inj = ruled_out(inj)
    inj = inj.assign(abbr=inj.team_name.map(full2abbr), may_return=may_return(inj, now)) if not inj.empty else inj
    status = {_norm(p): s for p, s in zip(inj.player, inj.status)} if not inj.empty else {}
    box = box.assign(_n=box.player.map(_norm)).sort_values("game_date")
    cur_team = box.groupby("_n").team.last()
    res = []
    for p in picks.itertuples(index=False):
        out = []
        m = priced[(priced.player.map(_norm) == _norm(p.player)) & (priced.stat == p.stat)]
        m = m.iloc[(m.line - p.line).abs().argsort()] if len(m) else m
        g = box[box._n == _norm(p.player)]
        team = g.team.iloc[-1] if len(g) else "?"
        if g.empty:        # MISTAKES #88: Carrington passed with one WARN; every check below needs his games or his team
            out.append(("WAIT", f"no box score for \"{p.player}\": his team, news and role weren't checked. A new spelling goes "
                                "in props.NICKNAMES (then re-run); a player with no game yet has no history to bet on"))
        if team != "?" and team not in p.game.split(" @ "):
            out.append(("BLOCK", f"data says he plays for {team}, not in {p.game}"))
        st = status.get(_norm(p.player), "")
        if st in OUT:
            out.append(("BLOCK", f"player is {st}"))
        elif st in ("Questionable", "Day-To-Day", "Doubtful"):
            out.append(("WAIT", f"player is {st}"))
        lim = limit_check(p.player, p.side, notes or {}, now)
        if lim:
            out.append(lim)
        if len(g) >= 6:
            season_min, l3_min = g["min"].mean(), g["min"].tail(3).mean()
            if season_min > 0 and (l3_min / season_min > 1.25 or l3_min / season_min < 0.75):
                out.append(("BLOCK", f"role changed: {l3_min:.0f} min last 3 vs {season_min:.0f} season (new role = new history)"))
        tb = box[box.team == team]
        dates = sorted(tb.game_date.unique())
        last2 = set(dates[-2:])
        mates = tb[tb._n.map(cur_team) == team]     # MISTAKES #81: a player traded away is nobody's teammate here
        out += official_notes(p.player, team, mates, status, official or {}, on_court(live))
        late = [t for t in p.game.split(" @ ") if t in (unfiled or set())]
        if late and live is None:      # MISTAKES #77: the second night of a back-to-back is filed the same afternoon
            out.append(("WARN", f"no official injury report yet from {' or '.join(late)}: \"not listed\" proves nothing. "
                                "Hold until it's filed, then re-run the news snapshot and this check"))
        if p.side == "under" and len(g) >= 6 and "starter" in g.columns and dates:
            # Dec 6, Gillespie: started the last game in place of an absent starter; his history is a bench role
            if g.game_date.iloc[-1] == dates[-1] and g.starter.iloc[-1] == 1 and g.starter.iloc[:-1].mean() < 0.5:
                out.append(("WARN", f"new starter: started the last game, {g.starter.iloc[:-1].mean():.0%} of his "
                                    "games before; price him as a starter or skip the under (likely replacement starter)"))
        if p.side == "under" and p.stat == "3pm":
            cold = cold_threes(g)
            if cold:
                out.append(("WARN", _cold_text(cold, m)))
        if p.side == "under" and p.stat == "pts":
            cold = cold_points(g)
            if cold:
                out.append(("WARN", _cold_text(cold, m)))
        if p.side == "under" and p.stat == "reb":
            cold = cold_rebounds(g)
            if cold:
                out.append(("WARN", _cold_text(cold, m)))
        if rosters and team in rosters and dates:
            arr, dep = roster_changes(box, team, rosters[team], dates)
            for who, old, mins, here in arr:
                if here == 0:
                    out.append(("WARN", f"new teammate: {who} joined from {old} ({mins:.0f} min there) and isn't in "
                                        "anyone's history here: minutes and touches may shift"))
                else:      # MISTAKES #53
                    out.append(("WARN", f"new teammate: {who} joined from {old} and has played {here} {team} game(s) "
                                        f"(his first here is one of the team's last {ROSTER_WINDOW}): most of this "
                                        "player's history is without him; read the minutes and role in the games "
                                        "since he arrived"))
            for who, mins in dep:
                if _norm(who) != _norm(p.player):
                    out.append(("WARN", f"{who} ({mins:.0f} min) is no longer on the roster (trade/release): "
                                        "treat it as a fresh absence"))
        if p.side == "under" and len(m) and "team" in priced.columns and (priced.team == team).sum() >= 3:
            # Dec 6: DK posted no Jalen Green props (not on the injury list) and Gillespie started for him
            # (listed Out is covered by the fresh-absence line below; questionable or unlisted is not)
            # starters only: DK often skips bench players (Dec 6: Landry Shamet, 28 min off the bench, no props)
            on_board = set(priced.player.map(_norm))
            avg = tb.groupby("_n")["min"].mean()
            starts = tb.groupby("_n")["starter"].mean() if "starter" in tb.columns else pd.Series(1.0, index=avg.index)
            recent = set(tb[tb.game_date.isin(last2)]._n)
            for n in avg[(avg >= 25) & (starts.reindex(avg.index).fillna(0) >= 0.5)].index:
                if n != _norm(p.player) and n in recent and n not in on_board and status.get(n, "") not in OUT:
                    who = tb[tb._n == n].player.iloc[-1]
                    out.append(("WARN", f"teammate {who} ({avg[n]:.0f} min) has no DK props today and isn't "
                                        "listed Out: likely out, check before betting the under"))
        if team != "?" and not inj.empty:
            for q in inj[(inj.abbr == team) & (inj.player.map(_norm) != _norm(p.player))].itertuples(index=False):
                qg = tb[tb._n == _norm(q.player)]
                if qg.empty:
                    continue
                avg_min, played_last = regular_minutes(qg), dates and qg.game_date.max() == dates[-1]
                if q.status in ("Questionable", "Day-To-Day") and avg_min >= 20 and played_last and p.side == "under":
                    out.append(("WAIT", f"teammate {q.player} questionable ({avg_min:.0f} min, played last game)"))
                # MISTAKES #24 (Dec 10): Giannis (MIA, 32 min, 12.8 reb) sat MIA's last game and was questionable for
                # Bam's rebound under. The WAIT needs "played the last game" and the fresh-absence line needs "Out", so
                # both were silent and the pick note named only Klay. One missed game is barely in the history (Bam had
                # 2 games of 22 without him). WARN only: the waitlist rule itself (RULES Dec 5) is unchanged.
                if (q.status in ("Questionable", "Day-To-Day") and avg_min >= 20 and not played_last
                        and qg.game_date.max() in last2 and p.side == "under"):
                    out.append(("WARN", f"teammate {q.player} questionable ({avg_min:.0f} min) sat the last game but "
                                        "played the one before: if he sits again his absence is barely in the history; "
                                        "check his status and re-price at the pre-tip check"))
                # MISTAKES #37 (Dec 12): Shamet O10.5 pts was priced from a season mean that mixes two roles (10.2
                # pts in 26 min with Anunoby, 15.2 in 34 without); Anunoby, questionable, had sat NY's last 2. For
                # an over, a regular who sat the last game and may return cuts the minutes the over depends on.
                if ((q.status in ("Questionable", "Day-To-Day") or q.may_return) and avg_min >= 20 and not played_last
                        and p.side == "over"):
                    out.append(("WAIT", f"teammate {q.player} questionable ({avg_min:.0f} min) sat the last game: "
                                        "if he returns, the minutes this over depends on drop; wait for his status"))
                # Dec 15 review, proposal (b) (user OK Dec 15): live unders on a team with a fresh absence of a 30+
                # minute regular (he played one of the team's last 2 games) went 32-46, -24.4% at a 10%+ live edge
                # (78 lines, 23 team-games; without one: 54%, +2.2%). The live model's history has him in it.
                if (live is not None and getattr(p, "source", "") == "extra" and p.side == "under"
                        and q.status in OUT and avg_min >= 30 and qg.game_date.max() in last2):
                    out.append(("BLOCK", f"live under with a fresh absence: {q.player} ({avg_min:.0f} min) played one "
                                         f"of {team}'s last 2 games and is out tonight; such unders went 32-46, -24% "
                                         "(user OK Dec 15)"))
                if q.status == "Out" and avg_min >= 25 and qg.game_date.max() in last2 and p.side == "under":
                    # Dec 27 (user OK, decision 6): a pregame under is a BLOCK. 14-18 where it decided (32, low
                    # confidence). Live unders keep the WARN here (30+ minute absences BLOCK above).
                    pre = live is None or getattr(p, "source", "") != "extra"
                    out.append(("BLOCK" if pre else "WARN", fresh_absence_note(q.player, avg_min, qg, g, dates)))
                    rs = replacement_starter(g, qg, dates)
                    if rs:     # MISTAKES #35: the start that hasn't happened yet
                        out.append(("WARN", f"likely replacement starter: he started {rs[0]} of the {rs[1]} {team} games "
                                            f"{q.player} missed ({rs[2]:.0f} min a game there); price him as a starter "
                                            "or skip the under (RULES Dec 2)"))
        is_live = live is not None and getattr(p, "source", "") == "extra"
        if p.side == "over" and not is_live:
            dis = disabled_over(p.stat)               # MISTAKES #52
            if dis:
                out.append(("BLOCK", dis))
            if len(g) and team != "?":
                out_tonight = {n for n, s in status.items() if s in OUT}                       # MISTAKES #55
                for msg in returning_teammate(g[g.team == team], tb, p.stat, p.line, dates, out_tonight):  # #54
                    out.append(("WARN", msg))
                if team not in (unfiled or set()):
                    for msg in cleared_teammate(g[g.team == team], mates, p.stat, p.line, dates, status, official or {}):
                        out.append(("WARN", msg))     # MISTAKES #80
        if p.side == "under" and not is_live:
            dis = disabled_under(p.stat)              # MISTAKES #64
            if dis:
                out.append(("BLOCK", dis))
        if len(m):
            r = m.iloc[0].to_dict()
            if not is_live:
                out += off_board_line(r, p.line)
            if p.side == "over" and not bool(r.get("rule_ok", True)):
                lr = live_row(live, p.player, p.stat, p.line) if is_live else None
                if lr is not None and HT_PREGAME_RULE_WAIVED and _halftime_pass(lr):
                    out.append(("WARN", f"pregame rule: {r.get('rule_note') or 'not rule-ok'} (waived for halftime "
                                        "playbook overs: 166 such lines went +10.6%)"))
                else:
                    out.append(("BLOCK", f"pregame rule: {r.get('rule_note') or 'not rule-ok'} (live rules differ; "
                                         "kept until the user decides)" if is_live else
                                         f"rule: {r.get('rule_note') or 'not rule-ok'}"))
            _ratio_checks(r, out, live=is_live)
            _market_edge(r, p.side, out, live=is_live, block_under_at=RAW_UNDER_BLOCK)
            if p.side == "under" and not is_live and len(g):
                sb = season_base_edge(g, r)       # MISTAKES #34
                if sb:
                    out.append(("WARN", sb))
            if p.side == "over" and p.stat == "pts" and not is_live:
                l10 = points_over_l10(g, p.line)  # MISTAKES #41
                if l10:
                    out.append(("BLOCK", l10))
            if p.side == "over" and not is_live and len(g):
                hb = hot_base_edge(g, r)          # MISTAKES #36
                if hb:
                    out.append(("WARN", hb))
                hbb = hot_boost_block(g, r)       # Dec 14 market-gap study
                if hbb:
                    out.append(("BLOCK", hbb))
        else:
            out.append(("WARN", "not on today's priced board: can't re-check model or market"))
        if is_live:
            lr = live_row(live, p.player, p.stat, p.line)
            if lr is not None and HT_PREGAME_MARKET_WAIVED and p.side == "over" and _halftime_pass(lr):
                # user, Dec 10 ("Take the blocks off"): the pregame market read doesn't block halftime playbook overs
                out = [("WARN", m.replace("(no live market read; kept until the user decides)",
                                          "(waived for halftime playbook overs, user Dec 10)"))
                       if lvl == "BLOCK" and m.startswith("pregame market check") else (lvl, m) for lvl, m in out]
            out += live_checks(p, lr)
            if not exits.empty:     # MISTAKES #40: a player who left tonight changes both teams' minutes and roles
                for x in exits[exits.abbr.isin(p.game.split(" @ "))].itertuples(index=False):
                    out.append(("WARN", f"in-game exit: {x.player} ({x.abbr}) won't return tonight (ESPN: "
                                        f"\"{str(x.comment)[:90]}\"): the live minutes and the pregame roles don't "
                                        "know it; re-read both teams' rotations before betting"))
        res.append([p, team, out])
    return res


def cross_checks(picks: pd.DataFrame) -> dict:
    """Stacks: several unders on one player, or on one passing game, are one bet."""
    extra = {}
    for _, g in picks.groupby([picks.source, picks.player.map(_norm)]):
        if len(g) > 1:
            for i in g.index:
                extra.setdefault(i, []).append(("WARN", "stacked on one player: counts as one bet"))
    un = picks[(picks.side == "under") & picks.stat.isin(PASS_REC)]
    for (_, game), g in un.groupby(["source", "game"]):
        if g.player.nunique() > 1:
            for i in g.index:
                extra.setdefault(i, []).append(("WARN", f"several passing-game unders in {game}: one bet"))
    for i, msgs in parlay_leg_checks(picks).items():
        extra.setdefault(i, []).extend(msgs)
    return extra


# MISTAKES #63 (Dec 16): the user's four +400-750 NBA parlays reached the audit built only from unders (Garland ast,
# Brooks, Hart, Klay and Goodwin threes), with Garland and Brooks on three tickets each. NBA rule 11 and NFL N5 make
# unders (and anytime TDs) singles only, and rule 7 caps a leg at 2 tickets, but preflight never knew a pick was a
# parlay leg: #45 (NFL SGP with an under leg) was the same gap. An extra CSV with a `ticket` column marks its rows as
# parlay legs: one row per leg, the tickets it is on separated by ";" (e.g. "A;B;C"). Rows without a ticket are singles.
PARLAY_SINGLES_ONLY = {"anytime_td"}
MAX_TICKETS_PER_LEG = 2


def _tickets(v) -> set[str]:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return set()
    s = str(int(v)) if isinstance(v, (int, float, np.integer, np.floating)) and float(v).is_integer() else str(v)
    return {t for t in re.split(r"[;|\s]+", s.strip()) if t and t.lower() != "nan"}


def parlay_leg_checks(picks: pd.DataFrame) -> dict:
    """Rows with a `ticket` are parlay legs: BLOCK an under or anytime-TD leg (NBA rule 11, NFL N5), WARN a leg on
    more than 2 tickets (rule 7). Only tightens; rows with no ticket are untouched."""
    out: dict = {}
    if "ticket" not in picks.columns:
        return out
    tk = {i: _tickets(v) for i, v in picks.ticket.items()}
    legs = picks[[bool(tk[i]) for i in picks.index]]
    on: dict = {}
    for i, r in legs.iterrows():         # the same leg listed on several rows: count its tickets once
        on.setdefault((_norm(r.player), r.stat, r.side, float(r.line)), set()).update(tk[i])
    for i, r in legs.iterrows():
        if r.side == "under":
            out.setdefault(i, []).append(("BLOCK", "parlay leg is an under: unders are singles, never parlay legs "
                                          "(NBA rule 11, NFL N5; MISTAKES #45, #63). Only the user can override"))
        if r.stat in PARLAY_SINGLES_ONLY:
            out.setdefault(i, []).append(("BLOCK", "parlay leg is an anytime TD: singles only (NFL N5)"))
        t = sorted(on[(_norm(r.player), r.stat, r.side, float(r.line))])
        if len(t) > MAX_TICKETS_PER_LEG:
            out.setdefault(i, []).append(("WARN", f"on {len(t)} tickets ({', '.join(t)}): no leg on more than "
                                          f"{MAX_TICKETS_PER_LEG} tickets (rule 7); one miss sinks all {len(t)}"))
    return out


# MISTAKES #67 (Dec 17 review): the Dec 16 deep-dive sim (an untested scratch Monte Carlo) priced MIL @ HOU bench overs
# at 33.9 (Burries), 29.0 (Eason) and 28.9 (Smart) minutes against last-10 averages of 24.8, 22.5 and 24.0. It took
# Rotowire's or the last-5 minutes, which already carry the expected game script, and multiplied bench minutes by 1.20
# in its 15+ point scripts. They played 27, 20 and 19, and the three rebound overs lost. This season rotation bench
# players (18+ min) played 0.99x their last-10 in 15+ point games (458 player-games), and Rotowire projections 4+ min
# and 15%+ above the last-10 came in at +1.7 against +5.6 projected (16, Dec 15-16). A pick file can carry the minutes
# its price assumed (`proj_min`); this WARNs when they lean 4+ minutes and 15%+ toward the pick from the player's
# last-10 average. Only tightens; rows without `proj_min` are untouched.
MIN_ASSUME_ABS = 4.0
MIN_ASSUME_REL = 0.15


def minutes_assumption(side: str, proj_min, l10) -> str | None:
    """The WARN text when a pick's assumed minutes lean toward its side by 4+ minutes and 15%+ vs his last-10."""
    try:
        proj_min, l10 = float(proj_min), float(l10)
    except (TypeError, ValueError):
        return None
    if np.isnan(proj_min) or np.isnan(l10) or l10 <= 0:
        return None
    d = proj_min - l10
    up = side == "over" and d >= MIN_ASSUME_ABS and proj_min >= l10 * (1 + MIN_ASSUME_REL)
    down = side == "under" and -d >= MIN_ASSUME_ABS and proj_min <= l10 * (1 - MIN_ASSUME_REL)
    if not (up or down):
        return None
    return (f"priced at {proj_min:.1f} minutes vs {l10:.1f} his last 10 ({d:+.1f}): the minutes lean toward the "
            f"{side}. Name the reason (a new starter, a fresh absence) or re-price at his last-10 minutes. Rotation "
            f"bench players play 0.99x their last-10 in 15+ point games (458), and outside projections 4+ minutes "
            f"above it came in at a third of the rise (16) (MISTAKES #67)")


def minutes_assumption_checks(picks: pd.DataFrame, box: pd.DataFrame) -> dict:
    """{row index: [("WARN", text)]} for NBA picks whose `proj_min` (the minutes the price assumed) leans toward the
    pick vs the player's last-10 average in `box` (games before the pick date)."""
    out: dict = {}
    if "proj_min" not in picks.columns or box is None or box.empty:
        return out
    b = box[box["min"] > 0].sort_values("game_date")
    l10 = b.groupby(b.player.map(_norm))["min"].apply(lambda m: m.tail(10).mean())
    for i, r in picks.iterrows():
        msg = minutes_assumption(r.side, r.get("proj_min"), l10.get(_norm(r.player)))
        if msg:
            out.setdefault(i, []).append(("WARN", msg))
    return out


def rest_note(box: pd.DataFrame, team: str, date: str) -> str | None:
    """The team's last game before `date`, from the box (MISTAKES #68: a halftime KEEP note said "PHI played MEM
    Tuesday"; PHI's last game was Mon Dec 14 @ ORL). A fact for the auditor to quote, never a verdict: the line is
    PASS-level. Halftime 10%+ overs on teams on the 2nd night of a back-to-back went 12-23 (35 lines, 12 games,
    Nov 29-Dec 17; watch, Dec 18 review)."""
    if box is None or box.empty or not team or team == "?":
        return None
    day = pd.Timestamp(date).normalize()
    tb = box[box.team == team].assign(_d=lambda d: pd.to_datetime(d.game_date))
    tb = tb[tb._d < day]
    if tb.empty:
        return None
    last = tb.sort_values("_d").iloc[-1]
    gap = (day - last._d).days
    where = f"vs {last.opp}" if int(last.get("home", 0) or 0) == 1 else f"@ {last.opp}"
    when = f"{last._d:%a %b} {last._d.day}"
    if gap == 1:
        return (f"rest: {team} is on the 2nd night of a back-to-back (played {when} {where}). Halftime 10%+ overs on "
                f"back-to-back teams went 12-23 (35 lines, 12 games; watch, Dec 18 review)")
    return f"rest: {team} last played {when} {where} ({gap} days before this game); not a back-to-back"


def rest_checks(picks: pd.DataFrame, box: pd.DataFrame, date: str) -> dict:
    """{row index: [("PASS", rest note)]} for NBA picks: each pick's team (his last team in `box`) and its last game."""
    out: dict = {}
    if box is None or box.empty:
        return out
    b = box.sort_values("game_date")
    team_of = b.groupby(b.player.map(_norm)).team.last()
    for i, r in picks.iterrows():
        msg = rest_note(b, team_of.get(_norm(r.player), "?"), date)
        if msg:
            out.setdefault(i, []).append(("PASS", msg))
    return out


LATE_MOVE = 1.0     # points: RULES Dec 7 (trial), drop a held under whose line moved 1+ against it by pre-tip


def late_line_move(side: str, logged: float, dk_line: float) -> tuple[str, str] | None:
    """MISTAKES #69 (Dec 18): at the pre-tip review of 28 unplaced overrides, Bitadze U8.5 (DK 8.5 -> 10.5 after
    Wendell Carter Jr. was ruled out) and Rollins U14.5 (14.5 -> 15.5) were kept, while three unders whose line had
    fallen were dropped. RULES Dec 7 says to drop a held under whose line rose 1+. The gate showed the moved line only
    as "line 8.5 isn't on the DK board" (#44), with no direction and no rule. Both lost (11, 19).
    Out of sample (Dec 19 review, DK snapshots Dec 7-18, 289 props): when the line rose 1+ by pre-tip, the morning under
    won 40.5% against 46.5% priced, and the under at the new line 52.2% against 53.2%. A fall of 1+ (308): the under at
    the new line won 47.1% against 45.8%, about fair, so a move toward the pick is a WARN to re-price, not a drop.
    Dec 27 (user OK, decision 4): the under BLOCK stays (43.1% against 46.4% priced, 469 props) and held overs get the
    mirror BLOCK: a 1+ fall, the morning over won 37.6% against 46.0% priced (484 props)."""
    if dk_line is None or logged is None or pd.isna(dk_line) or pd.isna(logged):
        return None
    move = float(dk_line) - float(logged)
    if abs(move) < LATE_MOVE:
        return None
    against = move if side == "under" else -move
    way = "rose" if move > 0 else "fell"
    if against >= LATE_MOVE and side == "under":
        return ("BLOCK", f"late line move: DK's line {way} {float(logged):g} -> {float(dk_line):g} since this under was "
                         "logged (1+ against it). RULES Dec 7 (trial): drop a held under whose line moved 1+ against "
                         "it. Out of sample (Dec 7-18, 289 props) the morning under won 40.5% against 46.5% priced; "
                         "at the new line 52.2% against 53.2%")
    if against >= LATE_MOVE:
        return ("BLOCK", f"late line move: DK's line {way} {float(logged):g} -> {float(dk_line):g} since this over was "
                         "logged (1+ against it). Drop it: such morning overs won 37.6% against 46.0% priced "
                         "(484 props; user OK Dec 27)")
    return ("WARN", f"late line move: DK's line {way} {float(logged):g} -> {float(dk_line):g} since this {side} was "
                    "logged (toward it): the number left to bet is worse. Re-price at DK's line with staking.single "
                    "(out of sample the new line was about fair, Dec 7-18)")


def line_move_checks(picks: pd.DataFrame, priced: pd.DataFrame, date: str, pp: pd.DataFrame | None = None) -> dict:
    """{row index: [(level, msg)]} for the day's logged pregame NBA picks ("mine") that aren't placed yet: the logged
    line against DK's line on today's board (the pre-tip re-price: `run` passes `board_path`, which picks
    data/priced_<date>-pretip.csv when it exists, MISTAKES #74). A placed bet keeps its line (RULES Dec 7)."""
    out: dict = {}
    if priced is None or priced.empty or not {"player", "stat", "line"} <= set(priced.columns):
        return out
    if pp is None:
        pp = pd.read_csv(ROOT / "history/prop_picks.csv")
    pp = pp[(pp.date == date) & (pp.kind != "live")]
    placed = {(_norm(r.player), r.stat, r.side, float(r.line)) for r in pp.itertuples(index=False)
              if str(getattr(r, "placed", "")) == "True"}
    main = {(_norm(p), s): float(ln) for p, s, ln in zip(priced.player, priced.stat, priced.line)}
    for i, r in picks.iterrows():
        if r.get("source") != "mine" or pd.isna(r.line):
            continue
        if (_norm(r.player), r.stat, r.side, float(r.line)) in placed:
            continue
        hit = late_line_move(r.side, float(r.line), main.get((_norm(r.player), r.stat)))
        if hit:
            out.setdefault(i, []).append(hit)
    return out


def newest_consensus(date: str) -> tuple[pd.DataFrame, str]:
    """The newest saved NBA price snapshot with games on `date` (ET; after 7 PM ET its file carries the next UTC day)."""
    nxt = (pd.Timestamp(date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    files = [f for d in (date, nxt) for f in sorted((ROOT / "history/consensus").glob(f"nba_{d}T*.csv"))]
    for f in reversed(files):
        c = pd.read_csv(f)
        et = pd.to_datetime(c.commence, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        if (et == date).any():
            return c[et == date], f.stem.split("_")[-1]
    return pd.DataFrame(), ""


def board_drift_checks(picks: pd.DataFrame, priced: pd.DataFrame, cons: pd.DataFrame, stamp: str) -> dict:
    """{row index: [("WARN", msg)]}. MISTAKES #83 (Dec 28): the second fun-mode shortlist came from an 18:07Z snapshot, but
    the gate judged it on the 16:33Z board, so two sides got a market-check BLOCK that DK's new price had already lifted.
    WARN when DK's line, or its no-vig price by 3+ points, differs between the board and the newest snapshot, with the
    market check redone at the new price. It never lifts a BLOCK."""
    from .consensus import MIN_BOOKS, MKT_BLOCK, fair_over
    from .pricing import implied_prob
    out: dict = {}
    need = {"player", "stat", "line", "over", "under"}
    if cons.empty or priced.empty or not need <= set(priced.columns):
        return out
    for i, r in picks.iterrows():
        b, c = (d[(d.player.map(_norm) == _norm(r.player)) & (d.stat == r.stat)] for d in (priced, cons))
        b = b[b.line == float(r.line)]
        if b.empty or c.empty:
            continue
        b, c = b.iloc[0], c.iloc[0]
        if c.line != b.line:
            out[i] = [("WARN", f"DK moved since this board: its line is {c.line:g} at {stamp[-4:]}Z, not {b.line:g}. "
                               "The price checks here are out of date: re-price before using them")]
            continue
        old, new = fair_over(b.over, b.under), fair_over(c.over, c.under)
        if pd.isna(old) or pd.isna(new) or abs(new - old) < 0.03:
            continue
        fair = c.sharp_over if pd.notna(c.sharp_over) else c.cons_over if c.n_books >= MIN_BOOKS else np.nan
        price, was = (c.over, b.over) if r.side == "over" else (c.under, b.under)
        gap = (fair if r.side == "over" else 1 - fair) - implied_prob(price)
        redo = "" if pd.isna(gap) else (f". Market check at the new price: {gap:+.1%}, "
                                        f"{'passes' if gap > MKT_BLOCK else 'still 3+ points worse'}")
        out[i] = [("WARN", f"DK moved since this board: the {r.side} was {was:+.0f}, {price:+.0f} at {stamp[-4:]}Z. The "
                           f"price checks here use the old one{redo}")]
    return out


# MISTAKES #70 (Dec 18): the main session labelled the 28 overrides by hand, "warning" for information BLOCKs and
# "cleanest" for the rest. Three "cleanest" picks carried information: Sensabaugh (model 5.3 vs line 3.5), Rollins (a
# WAIT on a questionable 34-minute Herro, who was then ruled out) and da Silva (likely replacement starter). Checklist
# 22 asks the auditor to name information BLOCKs; this prints which kind each non-PASS row is, from the same reasons.
INFO_FLAGS = [
    (r"^player is (?:Out|Doubtful|Questionable|Day-To-Day|Suspension|Injured Reserve)", "his own status"),
    (r"^teammate .* questionable", "a questionable teammate"),
    (r"^role changed", "role change (minutes)"),
    (r"^minutes limit", "a minutes limit tonight"),
    (r"^line [\d.]+ vs season avg [\d.]+: role or news changed", "line far from his season"),
    (r"^model [\d.]+ vs line [\d.]+: data error or news", "model far from the line"),
    (r"^fresh absence", "a fresh absence"),
    (r"new starter: started the last game|^likely replacement starter", "replacement starter"),
    (r"no longer on the roster|^new teammate", "a trade or roster change"),
    (r"^returning teammate", "a returning teammate"),
    (r"^cleared teammate", "a teammate back tonight"),
    (r"has no DK props today", "a teammate with no DK props"),
    (r"^official injury report", "the official injury report disagrees with ESPN"),
    (r"^no official injury report yet", "no injury report filed yet"),
    (r"^late line move", "late line move"),
    (r"QB change|stale", "QB change or stale row"),
    (r"^data says he plays for", "team mismatch"),
    (r"^no box score for", "nobody by that name in the box scores"),
    (r"^in-game exit", "in-game exit"),
]


def _info_tags(out: list, levels: tuple) -> list:
    tags = []
    for lvl, msg in out:
        if lvl in levels:
            for pat, tag in INFO_FLAGS:
                if re.search(pat, msg) and tag not in tags:
                    tags.append(tag)
    return tags


def override_kind(out: list) -> tuple[str, str] | None:
    """A PASS-level line for any row that isn't PASS: is overriding it overriding news and role (an information BLOCK or
    WAIT, the ones checklist 22 says to name) or only the system's caution (bet-type switches, the rule, raw edge, the
    market check, the bar)? News WARNs (a fresh absence or a replacement starter on an under, a returning teammate on
    an over) are listed apart: they point against the pick but aren't verdicts. Never changes a verdict."""
    if max((lvl for lvl, _ in out), key=RANK.get, default="PASS") == "PASS":
        return None
    hard = _info_tags(out, ("BLOCK", "WAIT"))
    soft = [t for t in _info_tags(out, ("WARN",)) if t not in hard]
    news = f" News WARNs against it: {'; '.join(soft)}." if soft else ""
    if hard:
        hold = " A WAIT is a hold until the news, not a verdict: \"no blocks\" doesn't waive it." if any(
            lvl == "WAIT" for lvl, _ in out) else ""
        return ("PASS", f"if overridden: INFORMATION BLOCK, not caution ({'; '.join(hard)}). Name it to the user that "
                        f"way (checklist 22, MISTAKES #70).{hold}{news}")
    return ("PASS", "if overridden: caution only (policy, market or edge-size checks; no news or role verdict)." + news)


def _nfl_week(date: str, w: pd.DataFrame) -> int:
    """The NFL week of `date` (from the schedule), so a re-run the next morning ignores that day's games.
    Falls back to one past the last week in the data."""
    try:
        from . import store
        g = store.load_games("nfl")
        wk = g[g.game_date == date].game_id.str.split("_").str[1]
        if len(wk):
            return int(wk.iloc[0])
    except Exception:
        pass
    return int(w.week.max()) + 1


def load_picks(date: str, extra_csv: str | None = None) -> pd.DataFrame:
    rows = []
    pp = pd.read_csv(ROOT / "history/prop_picks.csv")
    pp = pp[(pp.date == date) & (pp.kind != "live")]
    rows.append(pp.assign(source="mine")[["source", "sport", "game", "player", "stat", "side", "line"]])
    cb = pd.read_csv(ROOT / "history/challenge_bets.csv")
    cb = cb[cb.date == date]
    if not cb.empty:
        rows.append(cb.assign(source="challenge", sport=cb.sport.str.lower())[
            ["source", "sport", "game", "player", "stat", "side", "line"]])
    if extra_csv:
        rows.append(pd.read_csv(extra_csv).assign(source="extra"))
    return pd.concat(rows, ignore_index=True)


def run(date: str, wx_homes: set | None = None, extra_csv: str | None = None,
        live_csv: str | None = None, board: str | None = None, nfl_board: str | None = None) -> pd.DataFrame:
    picks = load_picks(date, extra_csv)
    live = pd.read_csv(live_csv) if live_csv else None
    results = []
    minutes_warn: dict = {}
    used = {}       # MISTAKES #74: the board each sport's rows were judged on, written to the record
    nfl = picks[picks.sport == "nfl"]
    if not nfl.empty:
        from . import nflprops
        f = board_path(date, "nfl", board=nfl_board)
        used["nfl"] = f.name if f.exists() else f"{f.name} (missing)"
        priced = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["player", "stat", "line"])
        season = int(date[:4]) if date[5:7] >= "08" else int(date[:4]) - 1
        w = nflprops.offense_only(nflprops.weekly(season))   # MISTAKES #25: one player per name
        results += nfl_checks(nfl, priced, w[w.week < _nfl_week(date, w)], nflprops.injuries(), wx_homes or set(),
                              zero_filled=w.attrs.get("zero_filled", False), live=live)
    nba = picks[picks.sport == "nba"]
    if not nba.empty:
        from . import props as P, usage as U
        f = board_path(date, "nba", board=board)      # the pre-tip board when there is one (MISTAKES #74)
        used["nba"] = f.name if f.exists() else f"{f.name} (missing)"
        priced = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["player", "stat", "line"])
        season = int(date[:4]) + 1 if date[5:7] >= "08" else int(date[:4])
        box = P.load_boxscores(season)
        box = box[box.game_date < date]
        teams = {t for g in nba.game for t in g.split(" @ ")}
        # rosters are today's: only meaningful on the day (a re-run can't see the roster as it was)
        rosters = nba_rosters(teams) if not out_path(date).name.endswith("-rerun.csv") else {}
        from .newsfeed import official_status, unfiled
        official = official_status(date)
        if not official:
            print(f"official injury report: none saved for {date} (run `python -m sportsedge.newsfeed snapshot` first)")
        results += nba_checks(nba, priced, box, P.load_injuries(), U.NBA_TEAM_NAMES, rosters, live, official=official,
                              unfiled=unfiled(date),
                              notes=nba_player_notes(nba.player.unique(), teams) if rosters else {})
        minutes_warn = minutes_assumption_checks(nba, box)      # MISTAKES #67: a `proj_min` column in --csv
        if live is not None:     # MISTAKES #68: the team's rest comes from the box, not from memory (PASS-level fact)
            for i, msgs in rest_checks(nba, box, date).items():
                minutes_warn.setdefault(i, []).extend(msgs)
        else:                    # MISTAKES #69: a held pick's DK line moved since it was logged (the pre-tip check)
            for i, msgs in line_move_checks(nba, priced, date).items():
                minutes_warn.setdefault(i, []).extend(msgs)
            if not out_path(date).name.endswith("-rerun.csv"):      # MISTAKES #83
                for i, msgs in board_drift_checks(nba, priced, *newest_consensus(date)).items():
                    minutes_warn.setdefault(i, []).extend(msgs)
    extra = cross_checks(picks)
    for i, msgs in minutes_warn.items():
        extra.setdefault(i, []).extend(msgs)
    rows = []
    for (p, team, out), idx in zip(results, list(nfl.index) + list(nba.index)):
        out = out + extra.get(idx, [])
        kind = override_kind(out)        # MISTAKES #70: information or caution, from the reasons, not by hand
        if kind:
            out.append(kind)
        verdict = max((lvl for lvl, _ in out), key=RANK.get, default="PASS")
        rows.append(dict(source=p.source, sport=p.sport, game=p.game, team=team, player=p.player, stat=p.stat,
                         side=p.side, line=p.line, verdict=verdict,
                         reasons=" | ".join(f"{lvl}: {msg}" for lvl, msg in sorted(out, key=lambda x: -RANK[x[0]])),
                         board=used.get(p.sport, "")))
    return pd.DataFrame(rows)


def board_path(date: str, sport: str = "nba", data_dir: Path | None = None, board: str | None = None) -> Path:
    """MISTAKES #74 (Dec 22 review): the priced board a gate run reads. Since Dec 20 the pre-tip re-price is saved as
    data/priced_<date>-pretip.csv (the 11:47 board stays at data/priced_<date>.csv for CLV and grading), but `run` read
    data/priced_<date>.csv only. So on Dec 20 and 21 every board check at the pre-tip gate (model, raw edge, market
    check, the 1.5% bar and stake, and the #69 late-line-move BLOCK, which compares a held pick with "today's board")
    used prices about 7 hours old; on Dec 21, 8 of 15 NBA pre-tip sides came out "not on today's priced board" while all
    8 were on the pre-tip board, and Poole U2.5 ast got a WAIT instead of the raw-edge BLOCK. The pre-tip board wins
    when it exists (NFL: nfl_priced_<date>-pretip.csv); `board` (the --board / --nfl-board option) overrides.
    A later re-price (-pretip2, -pretip3, ...) beats an earlier one (MISTAKES #76)."""
    if board:
        return Path(board)
    d = Path(data_dir) if data_dir is not None else ROOT / "data"
    stem = "nfl_priced" if sport == "nfl" else "priced"
    # MISTAKES #76 (Dec 26): a second pre-tip re-price for later games was saved as -pretip2 and the gate read the
    # 11:47 NFL board (Perine's carries line 6.5 there, 14.5 after Chase Brown was ruled out): the newest wins.
    import re
    best, best_n = None, 0
    for f in d.glob(f"{stem}_{date}-pretip*.csv"):
        m = re.fullmatch(rf"{stem}_{re.escape(date)}-pretip(\d*)\.csv", f.name)
        if m and int(m.group(1) or 1) > best_n:
            best, best_n = f, int(m.group(1) or 1)
    return best if best is not None else d / f"{stem}_{date}.csv"


def out_path(date: str, today: str | None = None, extra_csv: str | None = None, live_csv: str | None = None) -> Path:
    """history/preflight/<date>.csv on the day; <date>-rerun.csv afterwards, so the next morning's re-run doesn't
    overwrite the pre-game record (Dec 7: the re-run had replaced Dec 6's file). "Today" is US Eastern time, so
    a pre-tip check after midnight UTC still writes the day's file.
    A live run writes <date>-live-<snapshot>.csv (MISTAKES #20), and a run with extra picks (--csv) writes
    <date>-extra-<csv>.csv: on Dec 10 the TNF halftime run (--csv) replaced the day's record, dropping the pre-tip
    Giddey BLOCK and Bam's Giannis WARN and adding four live rows judged on pregame lines (MISTAKES #30)."""
    if live_csv:
        return ROOT / f"history/preflight/{date}-live-{Path(live_csv).stem}.csv"
    if today is None:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    rerun = "-rerun" if date < today else ""
    if extra_csv:
        return ROOT / f"history/preflight/{date}{rerun}-extra-{Path(extra_csv).stem}.csv"
    return ROOT / f"history/preflight/{date}{rerun}.csv"


def save_record(df: pd.DataFrame, out: Path, merge: bool = False) -> pd.DataFrame:
    """Write the gate record. A live run (`merge=True`) adds to an earlier run on the same snapshot instead of replacing
    it, keeping the latest row per pick, as `tracker.gate_live` already does. Dec 16 review: on Dec 15 the second
    run on the SA @ CLE halftime snapshot (the 4 closest all-props lines) replaced the first, and Castle O29.5's row,
    the one candidate that had passed the halftime filter (coded stake $0), survived only in git. `ungated_live` reads
    these files, so a lost row can also make a gated pick look ungated."""
    if merge and out.exists():
        df = pd.concat([pd.read_csv(out), df], ignore_index=True).drop_duplicates(
            ["source", "player", "stat", "side", "line"], keep="last")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def ungated_report(date: str) -> list[str]:
    """The morning re-run's lines for live picks that never went through the live gate (MISTAKES #39, reasons from
    tracker.log: #48), and one line saying the check ran when every live pick was gated.
    MISTAKES #72 (Dec 20 review): `main` returned at "No picks to check" before this check, so on a day with live
    picks and no pregame picks (Dec 17, Dec 19) it never ran."""
    ug = ungated_live(date)
    f = ROOT / f"history/preflight/{date}-ungated.csv"
    why = ({(_norm(r.player), r.stat, float(r.line)): r.reason for r in pd.read_csv(f).itertuples(index=False)}
           if f.exists() else {})
    lines = []
    for r in ug.itertuples(index=False):
        reason = why.get((_norm(r.player), r.stat, float(r.line)))
        lines.append(f"UNGATED live pick (MISTAKES #39): {r.player} {r.side} {r.line:g} {r.stat} ({r.game}) has no row "
                     f"in history/preflight/{date}-live-*.csv" + (f" (logged as: {reason})" if reason else ""))
    if not lines:
        picks = pd.read_csv(ROOT / "history/prop_picks.csv")
        n = int(((picks.date == date) & (picks.kind == "live")).sum())
        if n:
            lines.append(f"Live picks for {date}: {n} logged, all gated (MISTAKES #39).")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--wx", default="", help="home teams with bad weather, comma separated")
    ap.add_argument("--csv", default=None, help="extra picks to check (sport,game,player,stat,side,line[,ticket]"
                    "[,proj_min]); a `ticket` column marks parlay legs, tickets separated by ';' (MISTAKES #63); "
                    "`proj_min` is the minutes a sim or hand price assumed (MISTAKES #67)")
    ap.add_argument("--live", default=None, help="live snapshot CSV: the --csv picks are live picks priced from it")
    ap.add_argument("--board", default=None, help="NBA priced board to judge against (default: data/priced_<date>"
                    "-pretip.csv when it exists, else data/priced_<date>.csv; MISTAKES #74)")
    ap.add_argument("--nfl-board", default=None, help="NFL priced board (default: the -pretip board when it exists)")
    a = ap.parse_args(argv)
    df = run(a.date, {t for t in a.wx.split(",") if t}, a.csv, a.live, board=a.board, nfl_board=a.nfl_board)
    morning = not a.live and not a.csv      # the morning re-run: also the ungated live check (#39), even with no
    if df.empty or "verdict" not in df.columns:      # pregame picks (#72); a day with no picks crashed on Dec 9
        print(f"No picks to check for {a.date}.")
        for line in ungated_report(a.date) if morning else []:
            print(line)
        return
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 140)
    # neither a live run nor a run with extra picks overwrites the day's pre-game record (MISTAKES #20, #30)
    out = out_path(a.date, extra_csv=a.csv, live_csv=a.live)
    save_record(df, out, merge=bool(a.live))      # a 2nd live run on a snapshot adds to its record (Dec 16 review)
    print(df.drop(columns=["board"], errors="ignore").to_string(index=False))
    if "board" in df.columns:      # MISTAKES #74: say which board the board checks read
        print("\nboard read: " + ", ".join(f"{s} {b}" for s, b in df.groupby("sport").board.first().items()))
    print(f"\n{(df.verdict == 'BLOCK').sum()} BLOCK, {(df.verdict == 'WAIT').sum()} WAIT, "
          f"{(df.verdict == 'WARN').sum()} WARN, {(df.verdict == 'PASS').sum()} PASS -> {out}")
    for line in ungated_report(a.date) if morning else []:      # live picks never put through the live gate (#39)
        print(line)


if __name__ == "__main__":
    main()
