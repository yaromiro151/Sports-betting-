"""Bankroll & staking layer.

Stakes come from fractional Kelly on a *shrunk* probability: the model is blended with the market's
own implied probability (MODEL_WEIGHT model, the rest market) because the track record shows the
model is often overconfident. Singles are capped at 2% of bankroll, parlays at 1%, and anything
without a positive shrunk edge gets no stake.

Settings (environment variables): BANKROLL (default 500), MODEL_WEIGHT (default 0.5),
KELLY_FRACTION (default 0.25).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from .pricing import decimal, implied_prob

BANKROLL = float(os.environ.get("BANKROLL", "500"))
MODEL_WEIGHT = float(os.environ.get("MODEL_WEIGHT", "0.5"))
KELLY = float(os.environ.get("KELLY_FRACTION", "0.25"))
CAP_SINGLE, CAP_PARLAY = 0.02, 0.01


def shrunk(model_p: float, price: float, weight: float = MODEL_WEIGHT) -> float:
    return weight * model_p + (1 - weight) * implied_prob(price)


def kelly_fraction(p: float, price: float) -> float:
    b = decimal(price) - 1
    return max(0.0, (b * p - (1 - p)) / b)


def single(model_p: float, price: float, bankroll: float = BANKROLL) -> dict:
    p = shrunk(model_p, price)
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
