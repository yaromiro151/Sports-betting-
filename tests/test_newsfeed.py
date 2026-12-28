"""Shadow news signal (user OK Dec 15): official injury report + Rotowire lineups/minutes parsers and
the morning grading. Logged only; nothing here prices or places a bet."""
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from sportsedge import newsfeed as N

FIX = Path(__file__).parent / "fixtures" / "injury_report_2026-12-15.txt"


def test_name_key_matches_report_and_common_spellings():
    assert N.name_key("Fox,De'Aaron") == N.name_key("De'Aaron Fox")
    assert N.name_key("HolmesII,DaRon") == N.name_key("DaRon Holmes II")
    assert N.name_key("UdehJr.,Ernest") == N.name_key("Ernest Udeh Jr.")
    assert N.name_key("Yang,Hansen") == N.name_key("Yang Hansen")  # family name first in the report
    assert N.name_key("Jalen Harris") != N.name_key("Jalen Harrison")


def test_team_abbr_maps_report_rotowire_and_nicknames():
    assert N.team_abbr("SanAntonioSpurs") == "SA"
    assert N.team_abbr("SAS") == "SA"
    assert N.team_abbr("Trail Blazers") == "POR"
    assert N.team_abbr("LAClippers") == "LAC"
    assert N.team_abbr("Philadelphia76ers") == "PHI"
    assert N.team_abbr("Reaction") is None


def test_report_url_rounds_down_to_the_quarter_hour_in_et():
    t = datetime(2026, 12, 15, 19, 44, tzinfo=timezone.utc)  # 2:44 PM ET
    assert N.report_url(t).endswith("Injury-Report_2026-12-15_02_30PM.pdf")
    t = datetime(2026, 12, 15, 16, 5, tzinfo=timezone.utc)  # 11:05 AM ET
    assert N.report_url(t).endswith("Injury-Report_2026-12-15_11_00AM.pdf")


def test_parse_report_rows_teams_statuses_and_wrapped_reasons():
    d = N.parse_report(FIX.read_text())
    d = d[d.player.notna()].set_index("key")
    assert d.loc[N.name_key("Dylan Harper"), "status"] == "Questionable"
    assert d.loc[N.name_key("Dylan Harper"), "team"] == "SA"
    assert d.loc[N.name_key("Damian Lillard"), "status"] == "Doubtful"
    assert d.loc[N.name_key("Damian Lillard"), "game"] == "DEN@POR"
    assert d.loc[N.name_key("Evan Mobley"), "team"] == "CLE"
    tom = d.loc[N.name_key("Nae'Qwan Tomlin")]
    assert tom.status == "Out" and "LowBackStress" in tom.reason and "Reaction" in tom.reason
    assert d.loc[N.name_key("Shaedon Sharpe"), "status"] == "Out"
    assert (d.gdate == "2026-12-15").all()


def test_parse_report_marks_teams_not_yet_submitted_for_tomorrow():
    d = N.parse_report(FIX.read_text())
    ns = d[d.status == "Not submitted"]
    assert {"CLE", "ORL", "GS", "IND"} <= set(ns.team)
    assert (ns.gdate == "2026-12-16").all()


LINEUPS = """
<div class="lineup is-nba"><div class="lineup__abbr">SAS</div><div class="lineup__abbr">CLE</div>
<ul class="lineup__list is-visit">
 <li class="lineup__status is-expected">Expected Lineup</li>
 <li class="lineup__player is-pct-play-50 has-injury-status"><a title="Dylan Harper">D. Harper</a><span class="lineup__inj">Ques</span></li>
 <li class="lineup__player is-pct-play-100"><a title="Victor Wembanyama">V. Wembanyama</a></li>
 <li class="lineup__title is-middle">MAY NOT PLAY</li>
 <li class="lineup__player is-pct-play-50 has-injury-status"><a title="Dylan Harper">D. Harper</a><span class="lineup__inj">Ques</span></li>
 <li class="lineup__player is-pct-play-0 has-injury-status"><a title="De'Aaron Fox">D. Fox</a><span class="lineup__inj">Out</span></li>
</ul>
<ul class="lineup__list is-home">
 <li class="lineup__status is-confirmed">Confirmed Lineup</li>
 <li class="lineup__player is-pct-play-100"><a title="James Harden">James Harden</a></li>
</ul></div>
"""

MINUTES = """
<div class="lineup proj-min"><div class="lineup__abbr">Cavaliers</div><div class="lineups-viz-wall">x</div></div>
<div class="lineup proj-min"><div class="lineup__abbr">Spurs</div>
 <ul class="lineups-viz__players">
  <li class="lineups-viz__player"><div class="lineups-viz__player-name"><a><span>Victor Wembanyama</span></a></div>
   <div class="minutes-meter"><div class="minutes-meter__range" data-proj=37></div></div></li>
  <li class="lineups-viz__player"><div class="lineups-viz__player-name"><a><span>De'Aaron Fox</span></a>
   <span class="lineups-viz__inj">Out</span></div>
   <div class="minutes-meter"><div class="minutes-meter__range" data-proj=0></div></div></li>
 </ul></div>
"""


def test_parse_lineups_starters_play_chance_and_no_duplicate():
    d = N.parse_lineups(LINEUPS)
    assert list(d.game.unique()) == ["SA@CLE"]
    h = d[d.player == "Dylan Harper"]
    assert len(h) == 1 and h.iloc[0].starter and h.iloc[0].pct_play == 50 and h.iloc[0].status == "Ques"
    fox = d[d.player == "De'Aaron Fox"].iloc[0]
    assert not fox.starter and fox.pct_play == 0
    assert d[d.player == "James Harden"].iloc[0].reason == "confirmed"
    assert d[d.player == "James Harden"].iloc[0].team == "CLE"


def test_parse_minutes_skips_paywalled_teams():
    d = N.parse_minutes(MINUTES)
    assert set(d.team) == {"SA"}
    assert d.set_index("player").loc["Victor Wembanyama", "proj_min"] == 37
    assert d.set_index("player").loc["De'Aaron Fox", "status"] == "Out"


def test_grade_scores_status_minutes_and_disagreements():
    day = "2026-12-15"
    log = pd.DataFrame([
        dict(ts_utc="2026-12-15T19:30Z", day=day, source="official", team="POR", player="Damian Lillard",
             key=N.name_key("Damian Lillard"), status="Doubtful"),
        dict(ts_utc="2026-12-15T23:30Z", day=day, source="official", team="POR", player="Damian Lillard",
             key=N.name_key("Damian Lillard"), status="Doubtful"),  # every report relists him (MISTAKES #79)
        dict(ts_utc="2026-12-15T19:30Z", day=day, source="espn", team="POR", player="Damian Lillard",
             key=N.name_key("Damian Lillard"), status="Out"),
        dict(ts_utc="2026-12-15T19:30Z", day=day, source="official", team="SA", player="Dylan Harper",
             key=N.name_key("Dylan Harper"), status="Questionable"),
        dict(ts_utc="2026-12-15T23:30Z", day=day, source="official", team="SA", player="Dylan Harper",
             key=N.name_key("Dylan Harper"), status="Available"),  # the later snapshot wins
        dict(ts_utc="2026-12-15T19:30Z", day=day, source="minutes", team="SA", player="Victor Wembanyama",
             key=N.name_key("Victor Wembanyama"), proj_min=37.0),
        dict(ts_utc="2026-12-15T19:30Z", day=day, source="lineups", team="SA", player="Victor Wembanyama",
             key=N.name_key("Victor Wembanyama"), starter=True),
    ])
    box = pd.DataFrame([
        dict(game_date="2026-12-15", team="SA", player="Victor Wembanyama", min=33, starter=True),
        dict(game_date="2026-12-15", team="SA", player="Dylan Harper", min=28, starter=True),
        dict(game_date="2026-12-15", team="POR", player="Deni Avdija", min=36, starter=True),
    ] + [dict(game_date=f"2026-12-{d:02d}", team="SA", player="Victor Wembanyama", min=34, starter=True)
         for d in range(1, 11)])
    r = N.grade(day, box=box, log=log, save=False)
    assert r["official"]["Available"] == "1/1 played"
    assert r["official"]["Doubtful"] == "0/1 played"
    assert r["disagree"][0]["player"] == "Damian Lillard"
    assert r["minutes_mae_rotowire"] == 4.0 and r["minutes_mae_last10"] == 1.0
    assert r["starters_right"] == "1/1"


def test_grade_twice_replaces_the_day(tmp_path, monkeypatch):
    """Dec 17: re-running `newsfeed grade <day>` appended a second copy of the day's rows."""
    monkeypatch.setattr(N, "GRADED", tmp_path / "graded.csv")
    day = "2026-12-15"
    log = pd.DataFrame([dict(ts_utc="2026-12-15T19:30Z", day=day, source="official", team="SA",
                             player="Dylan Harper", key=N.name_key("Dylan Harper"), status="Available",
                             proj_min=None, starter=None)])
    box = pd.DataFrame([dict(game_date=day, team="SA", player="Dylan Harper", min=28, starter=True)])
    pd.DataFrame([dict(day="2026-12-14", source="official", player="Old Row")]).to_csv(N.GRADED, index=False)
    N.grade(day, box=box, log=log)
    N.grade(day, box=box, log=log)
    g = pd.read_csv(N.GRADED)
    assert (g.day == day).sum() == 1 and (g.day == "2026-12-14").sum() == 1
