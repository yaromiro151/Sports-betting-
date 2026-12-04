"""Post-game review: why did each NBA pick win or lose?

For every graded NBA pick it reconstructs what changed on the night from the box scores alone:

- **new_absence_team / new_absence_opp**: regulars (24+ minutes a game over the last 10) who played in
  their team's previous game but not this one. That is the footprint of a late scratch or a new injury.
- **exit**: the player himself played under 65% of his usual minutes (left injured, foul trouble, blowout).
- **near_miss**: lost by one (one rebound, one assist, one point short or over).

    python -m sportsedge.review            # writes history/reviews/injury_audit.csv and prints the summary
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .props import _norm, load_boxscores

OUT = config.HISTORY_DIR / "reviews"
REG_MIN, LOOKBACK = 24.0, 10


def _team_regulars(box: pd.DataFrame, team: str, date: str) -> tuple[set, set]:
    """(regulars before `date`, players who played the team's previous game)."""
    prior = box[(box.team == team) & (box.game_date < date)]
    if prior.empty:
        return set(), set()
    games = sorted(prior.game_date.unique())[-LOOKBACK:]
    recent = prior[prior.game_date.isin(games)]
    avg = recent.groupby("_n")["min"].agg(["mean", "size"])
    regs = set(avg[(avg["mean"] >= REG_MIN) & (avg["size"] >= 4)].index)
    last = set(recent[recent.game_date == games[-1]]._n)
    return regs, last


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
        hist = box[(box._n == n) & (box.game_date < r.date)].sort_values("game_date").tail(LOOKBACK)
        usual = hist["min"].mean() if len(hist) else np.nan
        played_tonight = set(tonight[tonight.game_id == me.game_id]._n)
        out = {}
        for side, t in (("team", team), ("opp", opp)):
            if t is None:
                out[side] = []
                continue
            regs, last = _team_regulars(box, t, r.date)
            names = box[box._n.isin(regs - played_tonight - {n}) & (box.team == t)].drop_duplicates("_n")
            out[side] = sorted(names[names._n.isin(last)].player)          # played last game, not tonight
        final, line = float(r.final), float(r.line)
        lost_by_one = (r.result == "L") and (
            (r.side == "over" and final == np.floor(line)) or (r.side == "under" and final == np.floor(line) + 1))
        rows.append(dict(date=r.date, kind=r.kind, game=r.game, player=r.player, stat=r.stat, side=r.side,
                         line=line, final=final, result=r.result, minutes=me["min"], usual_min=round(usual, 1),
                         exit=bool(usual >= 20 and me["min"] < 0.65 * usual),
                         near_miss=bool(lost_by_one),
                         new_absence_team="; ".join(out["team"]), new_absence_opp="; ".join(out["opp"])))
    return pd.DataFrame(rows)


def summary(a: pd.DataFrame) -> dict:
    a = a.assign(win=(a.result == "W").astype(int), late_team=a.new_absence_team.ne(""),
                 late_opp=a.new_absence_opp.ne(""))
    by = lambda keys: a.groupby(keys).agg(n=("win", "size"), hit=("win", "mean")).round(3)
    losses = a[a.result == "L"]
    why = pd.Series({
        "lost by one": int(losses.near_miss.sum()),
        "player left early / limited minutes": int(losses.exit.sum()),
        "a teammate was a new absence": int(losses.late_team.sum()),
        "an opponent was a new absence": int(losses.late_opp.sum()),
        "none of these (model or role error)": int((~losses.near_miss & ~losses.exit & ~losses.late_team
                                                     & ~losses.late_opp).sum()),
        "total losses": len(losses)})
    return dict(by_teammate_absence=by(["side", "late_team"]), by_kind=by(["kind", "late_team"]), why=why)


def run() -> str:
    a = audit()
    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(OUT / "injury_audit.csv", index=False)
    s = summary(a)
    return "\n\n".join([f"Graded NBA picks audited: {len(a)}", "Why the losses happened:\n" + s["why"].to_string(),
                        "Hit rate by side, with/without a teammate's new absence:\n" + s["by_teammate_absence"].to_string(),
                        "By kind:\n" + s["by_kind"].to_string()])


if __name__ == "__main__":
    print(run())
