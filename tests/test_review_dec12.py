"""Dec 12 learning review (night of Dec 11, the Cup final): the live PASS text in `preflight --live` quoted a stale
Dec 9 figure ("Live edges of 10%+ won 43% at halftime since Dec 3, 46 sides"), and the two halftime overrides the user
asked for ("props anyway") were blocked by the playbook for reasons that hold on the graded lines."""
import pandas as pd

from sportsedge import preflight as PF


def _row(**kw):
    # Mitchell Robinson O8.5 pts at the Cup final half (data/nba_live_2026-12-11_cupfinal.csv): BOS up 13, needs 3
    r = dict(stale=False, game="SA @ BOS (Halftime, 40-53)", player="Mitchell Robinson", team="BOS", stat="pts",
             line=8.5, over=135, under=-175, now=6.0, mins=13.0, mins_left=11.0, need=3.0, exp_left=3.4,
             model_over=0.622, edge_over=0.197, edge_under=-0.259, rule10=False, role=True, heat=1.0, hot=False,
             pf=2.0, period=2, starter=0, team_lead=13.0)
    r.update(kw)
    return r


def _pick(line=8.5):
    return pd.Series(dict(player="Mitchell Robinson", stat="pts", side="over", line=line))


def test_live_pass_text_quotes_the_current_split():
    res = PF.live_checks(_pick(), _row())
    passes = [m for lvl, m in res if lvl == "PASS"]
    assert passes and "outside the playbook lost 3% (249 lines)" in passes[0] and "14.6% (75)" in passes[0]
    assert not any("43%" in m for _, m in res)


def test_dec11_override_is_blocked_on_lead_rung_and_price():
    res = PF.live_checks(_pick(), _row())
    blocks = " | ".join(m for lvl, m in res if lvl == "BLOCK")
    for key in ("team up 13", "pts over needing 3", "price +135"):
        assert key in blocks, (key, blocks)
