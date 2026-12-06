import pandas as pd

from sportsedge import preflight as PF


def _nfl_weekly():
    rows = []
    for wk in range(1, 7):
        z = dict(opp="CIN", week=wk, pass_yds=0, carries=0, rush_yds=0, completions=0, ints=0, pass_tds=0,
                 targets=0, rec=0, rec_yds=0, tds=0, attempts=0)
        rows.append({**z, "player": "Old Starter", "pos": "QB", "team": "NO", "attempts": 36, "completions": 24})
        rows.append({**z, "player": "Wide Out", "pos": "WR", "team": "NO", "targets": 10, "rec": 7, "rec_yds": 85})
    return pd.DataFrame(rows)


def _pick(**k):
    base = dict(source="mine", sport="nfl", game="GB @ NO", player="Wide Out", stat="rec", side="over", line=6.5)
    return pd.DataFrame([{**base, **k}])


def _priced(**k):
    base = dict(player="Wide Out", stat="rec", line=6.5, over=-110, under=-110, mu=7.0, season=7.0,
                model_over=0.58, rule_ok=True, note="", mkt_ok_o=True, mkt_ok_u=True)
    return pd.DataFrame([{**base, **k}])


def _verdict(res):
    return max((lvl for lvl, _ in res[0][2]), key=PF.RANK.get, default="PASS")


def test_nfl_qb_change_blocks():
    inj = pd.DataFrame([dict(team="x", player="Old Starter", status="Out")])
    res = PF.nfl_checks(_pick(), _priced(), _nfl_weekly(), inj, set())
    assert _verdict(res) == "BLOCK" and any("QB change" in m for _, m in res[0][2])


def test_nfl_clean_pick_passes():
    res = PF.nfl_checks(_pick(), _priced(), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert _verdict(res) == "PASS"


def test_nfl_wrong_team_and_weather_and_market():
    p = _pick(game="SF @ NYG")
    res = PF.nfl_checks(p, _priced(), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert any("plays for NO" in m for _, m in res[0][2])
    res = PF.nfl_checks(_pick(), _priced(), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), {"NO"})
    assert any("weather" in m for _, m in res[0][2])
    res = PF.nfl_checks(_pick(), _priced(mkt_ok_o=False), _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert any("market check" in m for _, m in res[0][2])


def test_nfl_model_far_from_line_blocks():
    res = PF.nfl_checks(_pick(stat="rec_yds", line=84.5, side="under"),
                        _priced(stat="rec_yds", line=84.5, mu=44.0, season=70.0, model_over=0.3),
                        _nfl_weekly(), pd.DataFrame(columns=["player", "status"]), set())
    assert _verdict(res) == "BLOCK" and any("data error" in m for _, m in res[0][2])


def _nba_box(mins_recent=20):
    rows = []
    dates = pd.date_range("2026-11-01", periods=10, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        m = mins_recent if i >= 7 else 20
        rows.append(dict(game_date=d, team="UTAH", player="Bench Guy", min=m, pts=11, reb=3, ast=2))
        rows.append(dict(game_date=d, team="UTAH", player="Big Starter", min=32, pts=20, reb=8, ast=3))
    return pd.DataFrame(rows)


def _nba_pick():
    return pd.DataFrame([dict(source="mine", sport="nba", game="MIL @ UTAH", player="Bench Guy", stat="pts",
                              side="under", line=11.5)])


def _nba_priced():
    return pd.DataFrame([dict(player="Bench Guy", stat="pts", line=11.5, over=-110, under=-110, mu=10.5,
                              season=11.0, model_over=0.42, rule_ok=False, rule_note="role player",
                              mkt_ok_o=True, mkt_ok_u=True)])


NAMES = {"UTAH": "Utah Jazz", "MIL": "Milwaukee Bucks"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status"])


def test_nba_role_change_blocks():
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(mins_recent=30), NO_INJ, NAMES)
    assert _verdict(res) == "BLOCK" and any("role changed" in m for _, m in res[0][2])


def test_nba_questionable_teammate_waits():
    inj = pd.DataFrame([dict(team_name="Utah Jazz", player="Big Starter", status="Questionable")])
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(), inj, NAMES)
    assert _verdict(res) == "WAIT"


def test_nba_clean_under_passes():
    res = PF.nba_checks(_nba_pick(), _nba_priced(), _nba_box(), NO_INJ, NAMES)
    assert _verdict(res) == "PASS"
