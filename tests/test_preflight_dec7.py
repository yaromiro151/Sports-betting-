"""Preflight checks added in the Dec 7 review (night of Dec 6).

- Gillespie U3.5 ast: he started PHX's last game in place of Jalen Green, who had no DK props on Dec 6. Under on a
  likely replacement starter (Dec 2 rule): WARN for a new starter and for a regular teammate missing from the board.
- McDaniels and Anunoby were "Day-To-Day" on ESPN with "has been ruled out" in the comment: treat as Out.
"""
import pandas as pd

from sportsedge import preflight as PF

NAMES = {"PHX": "Phoenix Suns", "HOU": "Houston Rockets"}
NO_INJ = pd.DataFrame(columns=["team_name", "player", "status", "comment"])


def _box(new_starter=True, starter_plays_last=False):
    rows = []
    dates = pd.date_range("2026-11-01", periods=10, freq="2D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        last = i == len(dates) - 1
        rows.append(dict(game_date=d, team="PHX", player="Bench Guard", min=25, pts=10, reb=3, ast=3,
                         starter=int(new_starter and last)))
        if not last or starter_plays_last:
            rows.append(dict(game_date=d, team="PHX", player="Usual Starter", min=30, pts=18, reb=4, ast=3, starter=1))
        for k in range(3):
            rows.append(dict(game_date=d, team="PHX", player=f"Regular {k}", min=30, pts=12, reb=5, ast=2, starter=1))
    return pd.DataFrame(rows)


def _pick():
    return pd.DataFrame([dict(source="mine", sport="nba", game="PHX @ HOU", player="Bench Guard", stat="ast",
                              side="under", line=3.5)])


def _priced(with_starter=False):
    names = ["Bench Guard", "Regular 0", "Regular 1", "Regular 2"] + (["Usual Starter"] if with_starter else [])
    return pd.DataFrame([dict(player=n, team="PHX", stat="ast", line=3.5, over=-125, under=-105, mu=3.1, season=3.0,
                              model_over=0.37, rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)
                         for n in names])


def _msgs(res):
    return [m for _, m in res[0][2]]


def test_new_starter_under_warns():
    res = PF.nba_checks(_pick(), _priced(with_starter=True), _box(), NO_INJ, NAMES)
    assert any("new starter" in m for m in _msgs(res))


def test_regular_missing_from_board_warns():
    res = PF.nba_checks(_pick(), _priced(with_starter=False), _box(), NO_INJ, NAMES)
    assert any("Usual Starter" in m and "no DK props" in m for m in _msgs(res))


def test_bench_regular_missing_from_board_is_ignored():
    box = _box(new_starter=False, starter_plays_last=True)
    box.loc[box.player == "Usual Starter", "starter"] = 0          # a 30-minute bench player DK didn't cover
    res = PF.nba_checks(_pick(), _priced(with_starter=False), box, NO_INJ, NAMES)
    assert not any("no DK props" in m for m in _msgs(res))


def test_no_warn_when_role_and_board_are_normal():
    res = PF.nba_checks(_pick(), _priced(with_starter=True), _box(new_starter=False, starter_plays_last=True),
                        NO_INJ, NAMES)
    assert not any("new starter" in m or "no DK props" in m for m in _msgs(res))


def test_ruled_out_comment_counts_as_out():
    inj = pd.DataFrame([dict(team_name="Phoenix Suns", player="Regular 0", status="Day-To-Day",
                             comment="Regular 0 (illness) has been ruled out for Sunday's game against the Rockets.")])
    assert PF.ruled_out(inj).status.iloc[0] == "Out"
    res = PF.nba_checks(_pick(), _priced(with_starter=True), _box(new_starter=False, starter_plays_last=True),
                        inj, NAMES)
    msgs = _msgs(res)
    assert any("fresh absence: Regular 0" in m for m in msgs)
    assert not any("questionable" in m for m in msgs)


def test_rerun_does_not_overwrite_the_pregame_record():
    assert PF.out_path("2026-12-06", today="2026-12-06").name == "2026-12-06.csv"
    assert PF.out_path("2026-12-06", today="2026-12-07").name == "2026-12-06-rerun.csv"


def test_old_ruled_out_comment_is_ignored():
    inj = pd.DataFrame([dict(team_name="Phoenix Suns", player="Regular 0", status="Day-To-Day",
                             comment="Regular 0 was ruled out for Friday's game.", date="2026-12-02T20:00Z"),
                        dict(team_name="Phoenix Suns", player="Regular 1", status="Day-To-Day",
                             comment="Regular 1 has been ruled out for Sunday's game.", date="2026-12-06T21:00Z")])
    st = PF.ruled_out(inj, now="2026-12-06T23:00Z").set_index("player").status
    assert st["Regular 0"] == "Day-To-Day" and st["Regular 1"] == "Out"
