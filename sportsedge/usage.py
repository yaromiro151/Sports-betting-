"""Injury & usage layer (NBA).

When players are out, their production doesn't vanish: teammates absorb it. For every remaining
rotation player and stat this returns a multiplier for the prop model's mean:

1. Theory: the missing players' per-game output is handed out to the remaining rotation in
   proportion to each player's share of that stat, tilted toward the bigger shares (stars soak up
   more shots; bigs soak up more rebounds): weight = share ** 1.3.
2. Evidence: if the team has played 3+ games without the missing player(s), compare each
   teammate's average with and without them, and blend that in (more games, more weight).
3. Freshness (learning review, Dec 4): the prop model's mean leans on the last 5 games, so a player who
   has already sat for a while is in his teammates' recent numbers. `league_factors` scales each boost
   by `fresh_share` (how much of the team's last 5 games the missing players still played). On 329
   boosted props from Nov 29 to Dec 3, output came in at 0.88 of the boosted projection (0.85-0.90
   on every night); with this scaling, 0.97. A brand-new absence keeps its full boost.

Factors are capped to [0.85, 1.25] so one odd game can't run away with the projection.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .props import STATS, _norm

CAP = (0.85, 1.25)
ABSORB = 0.6   # share of the missing output teammates really pick up (pace and efficiency drop)
ROTATION_MIN = 15.0
FRESH_GAMES = 5   # the prop model's recent window (mu = 0.6 x season + 0.4 x last 5)


def team_games(box: pd.DataFrame, team: str) -> pd.DataFrame:
    return box[box.team == team]


def factors(box: pd.DataFrame, team: str, out_players: list[str], recent_games: int = 15) -> pd.DataFrame:
    """Rows: player, stat, factor, theory, evidence, games_without."""
    tb = team_games(box, team).copy()
    if tb.empty or not out_players:
        return pd.DataFrame(columns=["player", "stat", "factor", "theory", "evidence", "games_without"])
    tb["_n"] = tb.player.map(_norm)
    out_n = {_norm(p) for p in out_players}
    game_ids = list(dict.fromkeys(tb.sort_values("game_date").game_id))[-recent_games:]
    tb = tb[tb.game_id.isin(game_ids)]
    played = tb[tb["min"] > 0]

    # games each missing player actually played
    with_out = {g for g in game_ids if played[(played.game_id == g) & played._n.isin(out_n)].shape[0] > 0}
    without = [g for g in game_ids if g not in with_out]

    per_player = played.groupby("_n").agg(player=("player", "last"), min=("min", "mean"), gp=("game_id", "nunique"),
                                          **{s: (s, "mean") for s in STATS})
    team_tot = played.groupby("game_id")[STATS].sum().mean()
    # Only the share of games the missing players actually played is "new" missing output: when
    # they already sat, teammates' averages already include the extra load.
    n_games = len(game_ids)
    outs = per_player.loc[per_player.index.intersection(out_n)]
    missing = (outs[STATS].mul(outs.gp / n_games, axis=0)).sum()
    rot = per_player[(per_player["min"] >= ROTATION_MIN) & ~per_player.index.isin(out_n) & (per_player.gp >= 3)]

    rows = []
    for s in STATS:
        if team_tot[s] <= 0 or rot.empty:
            continue
        share = rot[s] / team_tot[s]
        # low-minute players get half weight: coaches give the extra shots to the regulars
        w = (share.clip(lower=0) ** 1.3) * np.where(rot["min"] >= 24, 1.0, 0.5)
        w = pd.Series(w, index=rot.index)
        add = missing[s] * w / w.sum() if w.sum() > 0 else 0 * w
        theory = 1 + ABSORB * add / rot[s].replace(0, np.nan)
        for n, r in rot.iterrows():
            th = float(theory.get(n, 1.0)) if pd.notna(theory.get(n, np.nan)) else 1.0
            ev, nw = np.nan, len(without)
            me = played[played._n == n]
            n_with = me[me.game_id.isin(with_out)].game_id.nunique()
            if nw >= 3 and n_with >= 3:
                a = me[me.game_id.isin(without)][s].mean()
                b = me[me.game_id.isin(with_out)][s].mean()
                if pd.notna(a) and pd.notna(b) and b > 0:
                    ev = float(np.clip(a / b, 0.7, 1.6))
            f = th if np.isnan(ev) else (nw / (nw + 8)) * ev + (8 / (nw + 8)) * th
            rows.append(dict(player=r.player, stat=s, factor=round(float(np.clip(f, *CAP)), 3),
                             theory=round(th, 3), evidence=None if np.isnan(ev) else round(float(ev), 3),
                             games_without=nw))
    return pd.DataFrame(rows)


def league_factors(box: pd.DataFrame, injuries: pd.DataFrame, teams: list[str],
                   team_names: dict[str, str]) -> dict[tuple[str, str], float]:
    """{(normalized player, stat): factor} for every listed team, from the ESPN injury list (status Out)."""
    out = {}
    for t in teams:
        name = team_names.get(t)
        if name is None:
            continue
        outs = injuries[(injuries.team_name == name) & (injuries.status == "Out")].player.tolist()
        # only count players who actually play real minutes for this team
        tb = team_games(box, t)
        regulars = set(tb.groupby("player")["min"].mean().loc[lambda m: m >= ROTATION_MIN].index)
        outs = [p for p in outs if p in regulars]
        if not outs:
            continue
        f = factors(box, t, outs)
        share = fresh_share(box, t, outs)
        for r in f.itertuples(index=False):
            out[(_norm(r.player), r.stat)] = round(1 + (r.factor - 1) * share, 3)
    return out


def fresh_share(box: pd.DataFrame, team: str, out_players: list[str], games: int = FRESH_GAMES) -> float:
    """How new tonight's absences are: the share of the team's last `games` games that the missing
    players still played (1.0 = they all just went out; 0.0 = they all missed every one of those games,
    so their teammates' recent averages already carry the extra load)."""
    tb = team_games(box, team)
    dates = sorted(tb.game_date.unique())[-games:]
    if not dates or not out_players:
        return 1.0
    played = tb[tb.game_date.isin(dates) & (tb["min"] > 0)]
    return float(np.mean([played[played.player == p].game_date.nunique() / len(dates) for p in out_players]))


NBA_TEAM_NAMES = {
    "ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets",
    "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets",
    "DET": "Detroit Pistons", "GS": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
    "LAC": "LA Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies", "MIA": "Miami Heat",
    "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NO": "New Orleans Pelicans",
    "NY": "New York Knicks", "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic",
    "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
    "SAC": "Sacramento Kings", "SA": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTAH": "Utah Jazz",
    "WSH": "Washington Wizards",
}
