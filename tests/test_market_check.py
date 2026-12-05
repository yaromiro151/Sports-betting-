import numpy as np
import pandas as pd

from sportsedge.consensus import add_market


def _board(**kw):
    row = dict(player="A", stat="pts", line=21.5, over=-124.0, under=-103.0)
    row.update(kw)
    return pd.DataFrame([row])


def _cons(cons_over, sharp_over, n_books):
    return pd.DataFrame([dict(player="A", stat="pts", line=21.5, cons_over=cons_over,
                              sharp_over=sharp_over, n_books=n_books)])


def test_thin_market_cannot_block():
    # Dec 4 Kyrie case: one other book, no Pinnacle, DK under 3.6 points worse -> not blocked
    out = add_market(_board(), _cons(0.529, np.nan, 1)).iloc[0]
    assert out.mkt_u < -0.03
    assert not out.mkt_solid
    assert out.mkt_ok_u


def test_three_books_can_block():
    out = add_market(_board(), _cons(0.529, np.nan, 3)).iloc[0]
    assert out.mkt_solid
    assert not out.mkt_ok_u


def test_pinnacle_alone_can_block_and_is_preferred():
    out = add_market(_board(), _cons(0.40, 0.53, 1)).iloc[0]
    assert out.mkt_solid
    assert out.mkt_u < -0.03          # Pinnacle's 53% over is used, not the books' 40%
    assert not out.mkt_ok_u


def test_small_gap_passes():
    out = add_market(_board(over=-110.0, under=-110.0), _cons(0.50, 0.50, 5)).iloc[0]
    assert out.mkt_ok_u and out.mkt_ok_o
