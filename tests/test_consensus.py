import pandas as pd

from sportsedge import consensus


def test_fair_over_removes_the_margin():
    p = consensus.fair_over(-110, -110)
    assert abs(p - 0.5) < 1e-9


def test_compare_uses_other_books_at_the_same_line():
    df = pd.DataFrame([
        dict(event_id="e", game="A @ B", commence="", book="draftkings", player="X", stat="rec", line=4.5, over=-130, under=100),
        dict(event_id="e", game="A @ B", commence="", book="fanduel", player="X", stat="rec", line=4.5, over=-110, under=-110),
        dict(event_id="e", game="A @ B", commence="", book="betmgm", player="X", stat="rec", line=4.5, over=-110, under=-110),
    ])
    out = consensus.compare(df)
    row = out.iloc[0]
    assert row.n_books == 2 and abs(row.cons_over - 0.5) < 1e-9
    assert row.edge_under > row.edge_over          # DK is shading the over, so its under is the better price
