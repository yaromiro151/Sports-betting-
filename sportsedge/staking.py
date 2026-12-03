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


def model_weight() -> float:
    """The learned blend weight (history/learned.json), unless MODEL_WEIGHT is set in the environment."""
    if _ENV_WEIGHT is not None:
        return float(_ENV_WEIGHT)
    from .learn import load
    return float(load()["model_weight"])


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


def single(model_p: float, price: float, bankroll: float = BANKROLL, other: float | None = None) -> dict:
    p = shrunk(model_p, price, other=other)
    f = min(KELLY * kelly_fraction(p, price), CAP_SINGLE)
    return dict(p_shrunk=round(p, 3), edge=round(p - implied_prob(price), 3), stake=round(f * bankroll))


def parlay(legs: list[tuple[float, float]], bankroll: float = BANKROLL, same_game_haircut: float = 0.0) -> dict:
    """legs: [(model_p, price), ...]. Treats legs as independent (minus an optional haircut)."""
    p = float(np.prod([shrunk(m, pr) for m, pr in legs])) * (1 - same_game_haircut)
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
