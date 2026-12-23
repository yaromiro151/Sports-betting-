"""Post-game review: why did each NBA pick win or lose?

For every graded NBA pick it reconstructs what changed on the night from the box scores alone:

- **new_absence_team / new_absence_opp**: regulars (24+ minutes a game over the last 10) who played in
  their team's previous game but not this one. That is the footprint of a late scratch or a new injury.
- **exit**: the player himself played under 65% of his usual minutes (left injured, foul trouble, blowout).
- **near_miss**: lost by one (one rebound, one assist, one point short or over).
- **exit_team / exit_opp**: regulars who DID play but under half their usual minutes (an in-game injury,
  foul trouble or a benching). Dec 4: Dort left with a shoulder injury after 4 minutes, and the
  new-absence check could not see it because he had played.
- **line_vs_avg**: the line divided by the player's season average of the stat before that night. At 1.4x+
  the market is pricing a bigger role than his season shows (Kris Murray U7.5 on a 3.8 average, Dec 5).

- **clv**: closing-line value. Each pick's logged price against a LATER DraftKings snapshot of the same
  player and stat (a history/consensus/ file or a priced board saved at the pre-tip check). Rows for
  games that had already started when the snapshot was taken are live prices and are skipped.

    python -m sportsedge.review            # writes history/reviews/injury_audit.csv and prints the summary
    python -m sportsedge.review clv <snapshot.csv> <YYYY-MM-DD>         # CLV of that day's picks vs the snapshot
    python -m sportsedge.review clv <snapshot.csv> <YYYY-MM-DD> --log   # ...and append it to clv_log.csv
    python -m sportsedge.review market data/priced_2026-12-0*.csv        # did the market check help?
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .props import _norm, load_boxscores

OUT = config.HISTORY_DIR / "reviews"
REG_MIN, LOOKBACK = 24.0, 10
EXIT_SHARE = 0.5                     # a regular who played under half his usual minutes left early
HIGH_LINE = 1.4                      # a line this many times the season average: the market sees a bigger role
CLV_LOG = OUT / "clv_log.csv"


def _team_regulars(box: pd.DataFrame, team: str, date: str, with_minutes: bool = False):
    """(regulars before `date`, players who played the team's previous game[, regulars' usual minutes])."""
    prior = box[(box.team == team) & (box.game_date < date)]
    if prior.empty:
        return (set(), set(), {}) if with_minutes else (set(), set())
    games = sorted(prior.game_date.unique())[-LOOKBACK:]
    recent = prior[prior.game_date.isin(games)]
    avg = recent.groupby("_n")["min"].agg(["mean", "size"])
    ok = avg[(avg["mean"] >= REG_MIN) & (avg["size"] >= 4)]
    regs = set(ok.index)
    last = set(recent[recent.game_date == games[-1]]._n)
    return (regs, last, ok["mean"].to_dict()) if with_minutes else (regs, last)


def audit(picks: pd.DataFrame | None = None, box: pd.DataFrame | None = None) -> pd.DataFrame:
    from .tracker import load
    picks = load() if picks is None else picks
    box = load_boxscores(2027) if box is None else box
    box = box.assign(_n=box.player.map(_norm))
    p = picks[(picks.sport == "nba") & picks.result.isin(["W", "L"])].copy()
    rows = []
    for r in p.itertuples(index=False):
        n = _norm(r.player)
        tonight = box[(box.game_date == r.date)]
        me = tonight[tonight._n == n]
        if me.empty:
            continue
        me = me.iloc[0]
        team = me.team
        opp_rows = tonight[(tonight.game_id == me.game_id) & (tonight.team != team)]
        opp = opp_rows.team.iloc[0] if len(opp_rows) else None
        prior = box[(box._n == n) & (box.game_date < r.date)].sort_values("game_date")
        hist = prior.tail(LOOKBACK)
        usual = hist["min"].mean() if len(hist) else np.nan
        season_avg = prior[r.stat].mean() if len(prior) and r.stat in prior.columns else np.nan
        game_box = tonight[tonight.game_id == me.game_id]
        played_tonight = set(game_box._n)
        out, left = {}, {}
        for side, t in (("team", team), ("opp", opp)):
            if t is None:
                out[side], left[side] = [], []
                continue
            regs, last, usual_min = _team_regulars(box, t, r.date, with_minutes=True)
            names = box[box._n.isin(regs - played_tonight - {n}) & (box.team == t)].drop_duplicates("_n")
            out[side] = sorted(names[names._n.isin(last)].player)          # played last game, not tonight
            mine = game_box[(game_box.team == t) & game_box._n.isin(regs - {n})]
            left[side] = sorted(mine[mine["min"] < EXIT_SHARE * mine._n.map(usual_min)].player)
        final, line = float(r.final), float(r.line)
        lost_by_one = (r.result == "L") and (
            (r.side == "over" and final == np.floor(line)) or (r.side == "under" and final == np.floor(line) + 1))
        rows.append(dict(date=r.date, kind=r.kind, game=r.game, player=r.player, stat=r.stat, side=r.side,
                         line=line, final=final, result=r.result, minutes=me["min"], usual_min=round(usual, 1),
                         line_vs_avg=round(line / season_avg, 2) if season_avg and season_avg > 0 else np.nan,
                         exit=bool(usual >= 20 and me["min"] < 0.65 * usual),
                         near_miss=bool(lost_by_one),
                         new_absence_team="; ".join(out["team"]), new_absence_opp="; ".join(out["opp"]),
                         exit_team="; ".join(left["team"]), exit_opp="; ".join(left["opp"])))
    return pd.DataFrame(rows)


def summary(a: pd.DataFrame) -> dict:
    a = a.assign(win=(a.result == "W").astype(int), late_team=a.new_absence_team.fillna("").ne(""),
                 late_opp=a.new_absence_opp.fillna("").ne(""),
                 left_team=a.get("exit_team", pd.Series("", index=a.index)).fillna("").ne(""))
    by = lambda keys: a.groupby(keys).agg(n=("win", "size"), hit=("win", "mean")).round(3)
    losses = a[a.result == "L"]
    why = pd.Series({
        "lost by one": int(losses.near_miss.sum()),
        "player left early / limited minutes": int(losses.exit.sum()),
        "a teammate was a new absence": int(losses.late_team.sum()),
        "an opponent was a new absence": int(losses.late_opp.sum()),
        "a regular teammate left early (under half his minutes)": int(losses.left_team.sum()),
        "none of these (model or role error)": int((~losses.near_miss & ~losses.exit & ~losses.late_team
                                                     & ~losses.late_opp & ~losses.left_team).sum()),
        "total losses": len(losses)})
    # Dec 6 review: pregame unders whose line sat 1.4x+ above the player's season average (the market pricing a
    # bigger role, e.g. Kris Murray U7.5 on a 3.8 average after he became a starter) went 8-10, the rest 29-19.
    pre_u = a[(a.kind != "live") & (a.side == "under")]
    lva = pre_u.get("line_vs_avg", pd.Series(np.nan, index=pre_u.index))
    high_line = pre_u.assign(line_far_above_avg=lva >= HIGH_LINE).groupby("line_far_above_avg").agg(
        n=("win", "size"), hit=("win", "mean")).round(3)
    return dict(by_teammate_absence=by(["side", "late_team"]), by_kind=by(["kind", "late_team"]), why=why,
                high_line_unders=high_line)


PRETIP_MAX_GAP = 60      # minutes: the last pre-tip record of a kept pick (CHALLENGE.md: re-check 30 min before tip)


def pretip_gaps(date: str, picks: pd.DataFrame | None = None, snap_dir=None,
                max_gap: float = PRETIP_MAX_GAP) -> pd.DataFrame:
    """Kept NBA pregame picks whose last pre-tip market snapshot came more than `max_gap` minutes before the tip.

    MISTAKES #50 (Dec 12 and 13): the 30-minute pre-tip re-check leaves its record as a DK snapshot in
    history/consensus/nba_<UTC date>T<HHMM>.csv. On Dec 13 the last one was 20:10Z (the first tip); Claxton's game
    (HOU @ CHI) tipped at 23:10Z, so nothing shows a re-check in his last 3 hours. Dec 12 had the same gap for the
    9 and 10 PM games. Snapshots are read for the date and the next UTC day (late tips are after midnight UTC)."""
    from pathlib import Path
    if picks is None:
        from .tracker import load
        picks = load()
    snap_dir = Path(snap_dir) if snap_dir is not None else config.HISTORY_DIR / "consensus"
    kept = picks[(picks.date == date) & (picks.sport == "nba") & (picks.kind != "live")
                 & (picks.placed.astype(str) == "True")]
    cols = ["date", "player", "stat", "side", "line", "game", "tip", "last_snapshot", "gap_min"]
    if kept.empty:
        return pd.DataFrame(columns=cols)
    nxt = (pd.Timestamp(date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    files = sorted(snap_dir.glob(f"nba_{date}T*.csv")) + sorted(snap_dir.glob(f"nba_{nxt}T*.csv"))
    times, tips = [], {}
    for f in files:
        times.append(pd.Timestamp(f.stem.split("_", 1)[1].replace("T", " ")[:13] + ":" + f.stem[-2:], tz="UTC"))
        s = pd.read_csv(f, usecols=lambda c: c in ("game", "commence"))
        if {"game", "commence"} <= set(s.columns):
            for g, c in zip(s.game, s.commence):
                tips.setdefault(g, pd.Timestamp(c))
    rows = []
    for r in kept.drop_duplicates(["player", "stat", "side", "line"]).itertuples(index=False):
        tip = tips.get(r.game)
        if tip is None:
            continue
        tip = tip.tz_convert("UTC") if tip.tzinfo else tip.tz_localize("UTC")
        before = [t for t in times if t <= tip]
        last = max(before) if before else None
        gap = (tip - last).total_seconds() / 60 if last is not None else float("inf")
        if gap > max_gap:
            rows.append(dict(date=date, player=r.player, stat=r.stat, side=r.side, line=r.line, game=r.game,
                             tip=tip.strftime("%Y-%m-%dT%H:%MZ"),
                             last_snapshot=last.strftime("%Y-%m-%dT%H:%MZ") if last is not None else "",
                             gap_min=round(gap)))
    return pd.DataFrame(rows, columns=cols)


def run() -> str:
    a = audit()
    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(OUT / "injury_audit.csv", index=False)
    s = summary(a)
    return "\n\n".join([f"Graded NBA picks audited: {len(a)}", "Why the losses happened:\n" + s["why"].to_string(),
                        "Hit rate by side, with/without a teammate's new absence:\n" + s["by_teammate_absence"].to_string(),
                        "By kind:\n" + s["by_kind"].to_string(),
                        f"Pregame unders, line {HIGH_LINE}x+ the season average (True) vs not:\n"
                        + s["high_line_unders"].to_string()])


def _started(snap: pd.DataFrame, taken_at=None) -> pd.Series:
    """True for snapshot rows whose game had already tipped when the snapshot was taken (live prices).

    The time comes from `taken_at` or the file's `snapshot` column (UTC, e.g. 2026-12-05T0241); with no
    time or no `commence` column nothing is dropped."""
    if "commence" not in snap.columns:
        return pd.Series(False, index=snap.index)
    if taken_at is None and "snapshot" in snap.columns:
        taken_at = pd.to_datetime(snap.snapshot.astype(str), format="%Y-%m-%dT%H%M", utc=True, errors="coerce")
    elif taken_at is not None:
        taken_at = pd.Timestamp(taken_at)
        taken_at = taken_at.tz_localize("UTC") if taken_at.tzinfo is None else taken_at
    if taken_at is None:
        return pd.Series(False, index=snap.index)
    tip = pd.to_datetime(snap.commence, utc=True, errors="coerce")
    return (tip <= taken_at).fillna(False).astype(bool)


def clv(picks: pd.DataFrame, snap: pd.DataFrame, taken_at=None) -> pd.DataFrame:
    """Each pick vs a later snapshot (columns player, stat, line, over, under in American odds).

    - move: at the same line, the implied probability of our side in the snapshot minus at our logged
      price, in points. Positive = the market moved toward us (we beat the later price).
    - line_move: when the line itself moved, the points it moved toward our side (under: down, over: up).
    Picks the snapshot doesn't carry are left out. Vig-inclusive on both ends, since only our side's
    logged price is known.
    """
    from .pricing import implied_prob
    s = snap[~_started(snap, taken_at)]
    s = s.assign(_n=s.player.map(_norm))
    rows = []
    for r in picks.itertuples(index=False):
        if pd.isna(r.price):
            continue
        m = s[(s._n == _norm(r.player)) & (s.stat == r.stat)]
        if m.empty:
            continue
        same = m[np.isclose(m.line.astype(float), float(r.line))]
        row = dict(date=r.date, player=r.player, stat=r.stat, side=r.side, line=float(r.line),
                   price=float(r.price), result=r.result, move=np.nan, line_move=0.0)
        if not same.empty:
            later = same.iloc[0][r.side]
            if pd.notna(later):
                row["move"] = round(100 * (implied_prob(float(later)) - implied_prob(float(r.price))), 2)
        else:
            new_line = float(m.iloc[0].line)
            row["line_move"] = (new_line - row["line"]) if r.side == "over" else (row["line"] - new_line)
        rows.append(row)
    return pd.DataFrame(rows, columns=["date", "player", "stat", "side", "line", "price", "result", "move",
                                       "line_move"])


def market_test(paths, box: pd.DataFrame | None = None, block: float = -0.03) -> pd.DataFrame:
    """Grade every side of saved priced boards (with cons_over / sharp_over) and the market check's verdict.

    mkt = the market's fair probability for the side (Pinnacle no-vig, else the other books' consensus)
    minus DraftKings' implied probability.
    solid = Pinnacle prices the prop or 3+ other books do (the rule since Dec 5, `consensus.add_market`).
    Boards saved without an n_books column count as solid only when Pinnacle priced the prop.
    blocked = solid and mkt < block (the check as it now stands); blocked_any = mkt < block on any read
    (the check before Dec 5), kept for comparison.
    nv_gap = fair minus DK's own no-vig probability, i.e. a real disagreement rather than DK's margin.
    challenge = the side would be a Challenge candidate (NBA reb/ast over rules, shrunk edge 1.5%+).
    The date comes from the file name; later boards for the same prop replace earlier ones.
    """
    import re
    from pathlib import Path
    from .pricing import decimal, implied_prob
    from .staking import shrunk
    from .learn import load as learned
    box = load_boxscores(2027) if box is None else box
    box = box.assign(_n=box.player.map(_norm))
    frames = []
    for f in sorted(paths, key=lambda x: Path(x).name):
        b = pd.read_csv(f)
        if "cons_over" not in b.columns:
            continue
        m = re.search(r"\d{4}-\d{2}-\d{2}", Path(f).name)
        frames.append(b.assign(date=m.group(0) if m else "", board=Path(f).name))
    if not frames:
        return pd.DataFrame()
    B = pd.concat(frames, ignore_index=True).drop_duplicates(["date", "player", "stat", "line"], keep="last")
    sharp = B["sharp_over"] if "sharp_over" in B.columns else pd.Series(np.nan, index=B.index)
    B["fair_over"] = sharp.where(sharp.notna(), B.cons_over)
    from .consensus import MIN_BOOKS
    books = B["n_books"] if "n_books" in B.columns else pd.Series(np.nan, index=B.index)
    B["solid"] = sharp.notna() | (books.fillna(0) >= MIN_BOOKS)
    finals = {(d, n): r for d, n, r in zip(box.game_date, box._n, box.to_dict("records"))}
    w = learned()["model_weight"]
    rows = []
    for r in B.itertuples(index=False):
        key = (r.date, _norm(r.player))
        if pd.isna(r.fair_over) or key not in finals:
            continue
        final = float(finals[key][r.stat])
        for side in ("over", "under"):
            price, other = (r.over, r.under) if side == "over" else (r.under, r.over)
            if pd.isna(price) or pd.isna(other) or final == r.line:
                continue
            fair = r.fair_over if side == "over" else 1 - r.fair_over
            model_p = r.model_over if side == "over" else 1 - r.model_over
            p, q = implied_prob(price), implied_prob(other)
            won = final > r.line if side == "over" else final < r.line
            edge = r.edge_over if side == "over" else r.edge_under
            chal = bool(side == "over" and r.rule_ok and r.stat in ("reb", "ast") and edge >= 0.04
                        and r.hit_l10 >= 0.6 and -200 <= price <= 150
                        and shrunk(model_p, price, w, other) - p >= 0.015)
            rows.append(dict(date=r.date, game=r.matchup, player=r.player, stat=r.stat, side=side, line=r.line,
                             price=price, model_p=model_p, edge=edge, mkt=fair - p, nv_gap=fair - p / (p + q),
                             solid=bool(r.solid), blocked=bool(r.solid and fair - p < block),
                             blocked_any=bool(fair - p < block), challenge=chal, rule_ok=bool(r.rule_ok),
                             final=final, won=bool(won), units=(decimal(price) - 1) if won else -1.0))
    return pd.DataFrame(rows)


def log_clv(out: pd.DataFrame, snapshot: str, path=None) -> pd.DataFrame:
    """Append a clv() result to the running CLV log (one row per pick and snapshot; re-runs replace)."""
    from pathlib import Path
    path = Path(path) if path is not None else CLV_LOG
    new = out.assign(snapshot=snapshot)
    if path.exists():
        new = pd.concat([pd.read_csv(path), new], ignore_index=True)
    new = new.drop_duplicates(["date", "player", "stat", "side", "line", "snapshot"], keep="last")
    path.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(path, index=False)
    return new


if __name__ == "__main__":
    import sys
    from pathlib import Path
    if len(sys.argv) >= 4 and sys.argv[1] == "clv":
        from .tracker import load
        picks = load()
        picks = picks[(picks.date == sys.argv[3]) & (picks.kind != "live")]
        out = clv(picks, pd.read_csv(sys.argv[2]))
        if "--log" in sys.argv[4:]:
            log_clv(out, Path(sys.argv[2]).stem)
        print(out.to_string(index=False))
        moved = out.move.dropna()
        print(f"\nSame-line picks: {len(moved)}, average move {moved.mean():+.2f} points "
              f"({(moved > 0).sum()} toward us, {(moved < 0).sum()} against); "
              f"line moves toward us: {(out.line_move > 0).sum()}, against: {(out.line_move < 0).sum()}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "pretip":       # python -m sportsedge.review pretip <YYYY-MM-DD>
        g = pretip_gaps(sys.argv[2])
        print("No kept pick without a pre-tip record." if g.empty else
              "Kept picks with no pre-tip record within the last hour before tip (MISTAKES #50):\n" + g.to_string(index=False))
    elif len(sys.argv) >= 3 and sys.argv[1] == "market":
        t = market_test(sys.argv[2:])

        def rec(d):
            return f"{int(d.won.sum())}-{int((~d.won).sum())}, {d.units.sum():+.2f} units (n={len(d)})"
        pool = t[(t.edge >= 0.04) & t.price.between(-200, 150) & ((t.side == "under") | t.rule_ok)]
        one = pool.sort_values("edge", ascending=False).drop_duplicates(["date", "player", "side"])
        print(f"Sides with market data: {len(t)}; failing the check: {t.blocked.mean():.0%} "
              f"(solid read: Pinnacle or 3+ books); {t.blocked_any.mean():.0%} on any read (the pre-Dec 5 check)")
        for name, d in (("Challenge candidates", t[t.challenge]), ("Model-edge sides (4%+)", pool),
                        ("...one per player and side", one)):
            print(f"{name}: blocked {rec(d[d.blocked])} | passed {rec(d[~d.blocked])}")
        print(f"Blocked model-edge sides where DK and the market agree within 2 points (no-vig): "
              f"{int((pool.blocked & (pool.nv_gap >= -0.02)).sum())} of {int(pool.blocked.sum())}")
    else:
        print(run())
