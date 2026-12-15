"""User OK Dec 15 (review proposals): (b) BLOCK live unders when the team has a fresh absence of a 30+ minute
regular; (4) measure the over "raw edge too big" BLOCK against DK's no-vig price. (a) was declined: no new drop."""
import pandas as pd

from sportsedge import preflight as PF


def _box():
    """7 LAL games; Big Star (37 min) played games 1-6 and sat game 7 (one of the team's last 2)."""
    rows = []
    for i, d in enumerate(pd.date_range("2026-11-20", periods=7, freq="3D").strftime("%Y-%m-%d")):
        rows.append(dict(game_date=d, team="LAL", player="Bench Guard", min=15, pts=8, fga=7, reb=2, ast=2, starter=0))
        if i < 6:
            rows.append(dict(game_date=d, team="LAL", player="Big Star", min=37, pts=30, fga=22, reb=8, ast=8,
                             starter=1))
    return pd.DataFrame(rows)


def _pick(source):
    return pd.DataFrame([dict(source=source, sport="nba", game="NO @ LAL", player="Bench Guard", stat="pts",
                              side="under", line=9.5)])


def _priced(**kw):
    r = dict(player="Bench Guard", stat="pts", line=9.5, over=-110, under=-110, mu=8.0, season=8.0, model_over=0.40,
             rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)
    r.update(kw)
    return pd.DataFrame([r])


NAMES = {"LAL": "Los Angeles Lakers", "NO": "New Orleans Pelicans"}
INJ = pd.DataFrame([dict(team_name="Los Angeles Lakers", player="Big Star", status="Out")])
LIVE = pd.DataFrame([dict(stale=False, game="NO @ LAL", player="Bench Guard", team="LAL", stat="pts", line=9.5,
                          over=-110, under=-110, now=4.0, mins=10.0, mins_left=12.0, need=6.0, exp_left=5.0,
                          model_over=0.40, edge_over=-0.1, edge_under=0.1, pf=1.0, period=2, starter=0,
                          team_lead=2.0)])


def _msgs(source, live=None, **kw):
    return PF.nba_checks(_pick(source), _priced(**kw), _box(), INJ, NAMES, live=live)[0][2]


def test_live_under_with_a_fresh_30_minute_absence_is_blocked():
    hit = [(lvl, m) for lvl, m in _msgs("extra", live=LIVE) if m.startswith("live under with a fresh absence")]
    assert hit and hit[0][0] == "BLOCK" and "Big Star (37 min)" in hit[0][1]


def test_pregame_under_with_the_same_absence_is_not_given_the_live_block():
    assert not [m for _, m in _msgs("mine") if m.startswith("live under with a fresh absence")]


def _over_pick():
    return pd.DataFrame([dict(source="mine", sport="nba", game="NO @ LAL", player="Bench Guard", stat="reb",
                              side="over", line=7.5)])


def _raw(over, under, model_over):
    r = _priced(stat="reb", line=7.5, over=over, under=under, model_over=model_over, mu=9.0, season=8.0)
    return [(lvl, m) for lvl, m in PF.nba_checks(_over_pick(), r, _box(), INJ, NAMES)[0][2] if "raw edge" in m]


def test_over_raw_edge_block_uses_the_no_vig_price():
    # Carter Dec 14: -129 / +100ish. Vigged implied 56.3%, no-vig about 53.2%; model 0.70 -> 13.7% vigged, 16.8% no-vig
    hit = _raw(-129, 100, 0.70)
    assert hit and hit[0][0] == "BLOCK" and "no-vig" in hit[0][1]


def test_over_raw_edge_under_the_bar_no_vig_passes():
    assert not _raw(-110, -110, 0.62)       # no-vig 50%: 12% raw edge
