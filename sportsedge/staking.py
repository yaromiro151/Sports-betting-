"""Bankroll & staking layer.

Stakes come from fractional Kelly on a *shrunk* probability: the model is blended with the market's
own implied probability (the learned model weight, the rest the market's no-vig price) because the track record shows the
model is often overconfident. Singles are capped at 2% of bankroll, parlays at 1%, and anything
without a positive shrunk edge gets no stake.

Settings (environment variables): BANKROLL (default 500), MODEL_WEIGHT (overrides the learned weight),
KELLY_FRACTION (default 0.25).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from .pricing import decimal, implied_prob

BANKROLL = float(os.environ.get("BANKROLL", "500"))
_ENV_WEIGHT = os.environ.get("MODEL_WEIGHT")      # set it to override the learned weight
OVERROUND = 1.045                                  # typical two-way margin on a prop when the other side is unknown
KELLY = float(os.environ.get("KELLY_FRACTION", "0.25"))
CAP_SINGLE, CAP_PARLAY = 0.02, 0.01
CAP_LIVE = 0.01           # Dec 9 (user OK): live bets at 1% of the bankroll (live model gets 0% weight vs DK live, 161 lines)
CAP_PREGAME_UNDER = 0.01   # Dec 8 (user OK, Proposal C): pregame unders get the minimum stake (83 went 42-41 vs 73.5% claimed)


def model_weight(sport: str | None = None, live: bool = False, learned: dict | None = None) -> float:
    """The learned blend weight (history/learned.json), unless MODEL_WEIGHT is set in the environment.
    Dec 27 (user OK, decision 5): pregame NFL props use `model_weight_nfl` (0.00). On 2,756 props over 14 slates the
    best weight was 0.00 (bootstrap 0.00-0.05). Live NFL and every NBA price keep `model_weight`."""
    if _ENV_WEIGHT is not None:
        return float(_ENV_WEIGHT)
    if learned is None:
        from .learn import load
        learned = load()
    if sport == "nfl" and not live and learned.get("model_weight_nfl") is not None:
        return float(learned["model_weight_nfl"])
    return float(learned["model_weight"])


def fair_prob(price: float, other: float | None = None) -> float:
    """The market's no-vig probability for this side: de-vigged with the other side when we have it,
    otherwise the implied probability scaled down by a typical margin."""
    if other is not None and not pd.isna(other):
        p, q = implied_prob(price), implied_prob(other)
        return p / (p + q)
    return implied_prob(price) / OVERROUND


def shrunk(model_p: float, price: float, weight: float | None = None, other: float | None = None) -> float:
    """Blend the model with the market's NO-VIG price (blending with the vigged price used to leave the
    book's margin in our favour on paper)."""
    w = model_weight() if weight is None else weight
    return w * model_p + (1 - w) * fair_prob(price, other)


def kelly_fraction(p: float, price: float) -> float:
    b = decimal(price) - 1
    return max(0.0, (b * p - (1 - p)) / b)


def single(model_p: float, price: float, bankroll: float = BANKROLL, other: float | None = None,
           side: str | None = None, live: bool = False, sport: str | None = None) -> dict:
    """side="under" on a pregame bet caps the stake at the minimum (1% of bankroll). Pass sport="nfl" for NFL props:
    their pregame weight is separate (`model_weight`)."""
    p = shrunk(model_p, price, model_weight(sport, live), other)
    cap = CAP_LIVE if live else (CAP_PREGAME_UNDER if side == "under" else CAP_SINGLE)
    f = min(KELLY * kelly_fraction(p, price), cap)
    return dict(p_shrunk=round(p, 3), edge=round(p - implied_prob(price), 3), stake=round(f * bankroll))


def parlay(legs: list[tuple[float, float]], bankroll: float = BANKROLL, same_game_haircut: float = 0.0,
           sport: str | None = None) -> dict:
    """legs: [(model_p, price), ...]. Treats legs as independent (minus an optional haircut)."""
    p = float(np.prod([shrunk(m, pr, model_weight(sport)) for m, pr in legs])) * (1 - same_game_haircut)
    dec = float(np.prod([decimal(pr) for _, pr in legs]))
    american = (dec - 1) * 100 if dec >= 2 else -100 / (dec - 1)
    f = min(KELLY * kelly_fraction(p, american), CAP_PARLAY)
    return dict(p_hit=round(p, 3), fair_american=round((1 / p - 1) * 100) if p > 0 else None,
                book_american=round(american), stake=round(f * bankroll))


def card(legs: pd.DataFrame, bankroll: float = BANKROLL) -> pd.DataFrame:
    """legs need columns: player, stat, line, price, model_p. Adds shrunk p, edge and $ stake."""
    rows = []
    for r in legs.itertuples(index=False):
        rows.append({**r._asdict(), **single(r.model_p, r.price, bankroll)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- game script in same-game parlays
# Dec 8 (user OK; SEA 36-10 lesson): a leg's volume moves with the final margin from ITS team's side.
# Multipliers vs the player's season average by final margin, nflverse 2024-26 regular season
# (RB1 carries 1,220 games, QB attempts 1,315, WR/TE with 6+ targets a game 2,067).
# buckets by final margin: <=-17, -16..-8, -7..-1, 0..7, 8..16, >=17
SCRIPT_MULT = {
    "rb_carries": (0.78, 0.85, 0.96, 1.11, 1.14, 1.08),
    "qb_att":     (0.99, 1.10, 1.07, 0.99, 0.93, 0.89),
    "rec_yds":    (0.87, 0.96, 1.04, 1.00, 1.01, 1.08),
    "rec":        (0.94, 1.02, 1.05, 0.97, 0.98, 1.01),
}
MARGIN_SD = 12.3                               # final margin lands ~12.3 from the spread


def _script_mult(kind: str | None, margin: np.ndarray) -> np.ndarray:
    if kind not in SCRIPT_MULT:
        return np.ones_like(margin, dtype=float)
    idx = np.digitize(margin, [-16.5, -7.5, -0.5, 7.5, 16.5])
    return np.asarray(SCRIPT_MULT[kind])[idx]


def _leg_prob(leg: dict, mult: np.ndarray) -> np.ndarray:
    from scipy.stats import nbinom, norm
    mu = leg["mu"] * mult
    line, over = leg["line"], leg.get("side", "over") == "over"
    if "k" in leg:                               # counts: negative binomial, variance mu + k mu^2
        r = 1 / leg["k"]
        p_over = nbinom.sf(np.floor(line), r, r / (r + mu))
    else:                                        # yards: normal with sd proportional to the mean
        sd = leg.get("cv", 0.55) * mu
        p_over = norm.sf(line, loc=mu, scale=np.maximum(sd, 1e-6))
    return p_over if over else 1 - p_over


def parlay_script(legs: list[dict], spread: float, bankroll: float = BANKROLL, n: int = 20000,
                  seed: int = 0) -> dict:
    """Price a same-game parlay with a shared game script.

    spread: points the reference team is favored by (SEA -5.5 -> 5.5). Each leg: model_p, price, mu,
    line, side, kind (rb_carries / qb_att / rec_yds / rec / None), sign (+1 reference team, -1 opponent),
    and k (count legs) or cv (yards legs). Draws the margin from N(spread, 12.3), scales each leg by its
    margin multiplier and averages the joint probability. The script factor (scripted joint / product
    of unscripted model probabilities) is applied to the product of shrunk leg probabilities.
    Each leg also gets `needs`: the script it wants (lead / trail / neutral)."""
    rng = np.random.default_rng(seed)
    m = rng.normal(spread, MARGIN_SD, n)
    joint = np.ones(n)
    needs = []
    for leg in legs:
        lm = leg.get("sign", 1) * m
        joint *= _leg_prob(leg, _script_mult(leg.get("kind"), lm))
        hi = float(_leg_prob(leg, _script_mult(leg.get("kind"), np.array([17.0])))[0])
        lo = float(_leg_prob(leg, _script_mult(leg.get("kind"), np.array([-17.0])))[0])
        needs.append("lead" if hi - lo > 0.05 else "trail" if lo - hi > 0.05 else "neutral")
    p_script = float(joint.mean())
    p_indep = float(np.prod([float(_leg_prob(leg, np.ones(1))[0]) for leg in legs]))
    factor = p_script / p_indep if p_indep > 0 else 0.0
    p = float(np.prod([shrunk(l["model_p"], l["price"], model_weight("nfl"), l.get("other")) for l in legs])) * factor
    dec = float(np.prod([decimal(l["price"]) for l in legs]))
    american = (dec - 1) * 100 if dec >= 2 else -100 / (dec - 1)
    f = min(KELLY * kelly_fraction(p, american), CAP_PARLAY)
    # which team each scripted leg wants to win big: +1 reference team, -1 opponent
    wants = {(l.get("sign", 1) if nd == "lead" else -l.get("sign", 1)) for nd, l in zip(needs, legs) if nd != "neutral"}
    return dict(p_hit=round(p, 4), script_factor=round(factor, 3), p_model_script=round(p_script, 4),
                p_model_indep=round(p_indep, 4), needs=needs,
                conflict=len(wants) > 1,
                fair_american=round((1 / p - 1) * 100) if p > 0 else None,
                book_american=round(american), stake=round(f * bankroll))
