"""Dec 15 learning review (Mon Dec 14: 11 NBA games + MNF PIT @ JAX). MISTAKES #58 (a halftime stake worked out by
hand without DK's other side: Bam O28.5 about 3x the coded stake) and #59 (the fresh-absence WARN said "just went
out" for a second straight absence; the LAL deep look read Luka as out for the first time)."""
import pandas as pd

from sportsedge import preflight as PF
from sportsedge import staking


def _pin_weight(monkeypatch, w=0.2):
    monkeypatch.setattr("sportsedge.staking._ENV_WEIGHT", None)
    monkeypatch.setattr("sportsedge.learn.load", lambda: {"model_weight": w, "disabled": [], "stake_mult": 1.0})


def _verdict(lines):
    return max((lvl for lvl, _ in lines), key=PF.RANK.get, default="PASS")


# ---- #58: preflight --live prints the coded stake, with DK's other side passed ----

def _bam_row(**kw):
    """MIA @ CHI, 2:37 of the 2nd: Bam O28.5 pts at -120 / -110, live model 70.9%, team up 11 (a props-anyway line)."""
    r = dict(stale=False, game="MIA @ CHI (2:37 - 2nd, 61-50)", player="Bam Adebayo", team="MIA", stat="pts", line=28.5,
             over=-120, under=-110, now=19.0, mins=13.0, mins_left=17.6, need=10.0, exp_left=12.8, model_over=0.709,
             edge_over=0.164, edge_under=-0.233, rule10=True, role=False, heat=1.4, hot=False, pf=1.0,
             foul3_late=False, period=2, starter=1, team_lead=11.0)
    r.update(kw)
    return r


def _p(side="over", line=28.5, stat="pts"):
    return pd.DataFrame([dict(source="extra", sport="nba", game="MIA @ CHI", player="Bam Adebayo", stat=stat,
                              side=side, line=line)]).iloc[0]


def test_live_checks_print_the_coded_stake_with_the_other_side(monkeypatch):
    _pin_weight(monkeypatch)
    # up 16, not the real 11: since the Dec 30 user OK a line on a team up 6-14 prints $0 (tests/test_user_ok_dec30.py)
    out = PF.live_checks(_p(), _bam_row(team_lead=16.0))
    lines = [m for lvl, m in out if m.startswith("coded stake")]
    assert len(lines) == 1
    want = staking.single(0.709, -120, other=-110, live=True)
    hand = staking.single(0.709, -120, live=True)                 # the hand-run: no other side
    assert f"stake ${want['stake']:.0f}" in lines[0] and "other=DK under -110" in lines[0]
    assert want["stake"] < hand["stake"]                           # the hand-run over-stated it (Dec 14: about 3x)
    assert f"edge {want['edge']:+.1%}" in lines[0]
    # informational only: the verdict is the same as without the line (the lead filter BLOCKs this one)
    assert _verdict(out) == _verdict([o for o in out if not o[1].startswith("coded stake")]) == "BLOCK"


def test_live_stake_line_for_an_under_passes_the_over_price_and_says_when_it_is_missing(monkeypatch):
    _pin_weight(monkeypatch)
    lvl, msg = PF.live_stake_line("under", _bam_row(), 1 - 0.709, -110)
    assert lvl == "PASS" and "other=DK over -120" in msg
    assert f"stake ${staking.single(0.291, -110, other=-120, live=True)['stake']:.0f}" in msg
    lvl, msg = PF.live_stake_line("over", _bam_row(under=float("nan")), 0.709, -120)
    assert "no DK under price" in msg


def test_nfl_live_checks_print_the_coded_stake(monkeypatch):
    _pin_weight(monkeypatch)
    lr = dict(player="Josh Cameron", team="JAX", stat="rec_yds", line=38.5, over=-115, under=-115, now=24.0,
              need=15.0, exp_left=20.0, model_over=0.718, stale=False, qb_change=False, note="")
    p = pd.DataFrame([dict(source="extra", sport="nfl", game="PIT @ JAX", player="Josh Cameron", stat="rec_yds",
                           side="over", line=38.5)]).iloc[0]
    out = PF.nfl_live_checks(p, lr)
    st = staking.single(0.718, -115, other=-115, live=True)
    assert any(lvl == "PASS" and m.startswith("coded stake") and f"stake ${st['stake']:.0f}" in m for lvl, m in out)


# ---- #59: the fresh-absence WARN says whether it is his first game out ----

def _box(star_sat_last=True):
    """8 LAL games. Star (37 min) played games 1-6; sat game 7 (and game 8 is tonight). Guard plays every game."""
    rows = []
    dates = pd.date_range("2026-11-20", periods=7, freq="3D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates):
        rows.append(dict(game_date=d, team="LAL", player="Bench Guard", min=15, pts=8, fga=7, reb=2, ast=2, starter=0))
        if i < 6 or not star_sat_last:
            rows.append(dict(game_date=d, team="LAL", player="Big Star", min=37, pts=30, fga=22, reb=8, ast=8,
                             starter=1))
    return pd.DataFrame(rows)


def _pick():
    return pd.DataFrame([dict(source="mine", sport="nba", game="NO @ LAL", player="Bench Guard", stat="pts",
                              side="under", line=9.5)])


def _priced():
    return pd.DataFrame([dict(player="Bench Guard", stat="pts", line=9.5, over=-110, under=-110, mu=8.0, season=8.0,
                              model_over=0.40, rule_ok=True, rule_note="", mkt_ok_o=True, mkt_ok_u=True)])


NAMES = {"LAL": "Los Angeles Lakers", "NO": "New Orleans Pelicans"}
INJ = pd.DataFrame([dict(team_name="Los Angeles Lakers", player="Big Star", status="Out")])


def test_fresh_absence_says_out_again_when_he_sat_the_last_game_too():
    msgs = [m for _, m in PF.nba_checks(_pick(), _priced(), _box(star_sat_last=True), INJ, NAMES)[0][2]]
    hit = [m for m in msgs if m.startswith("fresh absence: Big Star")]
    assert len(hit) == 1
    assert "is out again" in hit[0] and "not his first game out" in hit[0] and "just went out" not in hit[0]
    assert "1 of this player's 7 games were without him" in hit[0]


def test_fresh_absence_says_just_went_out_on_his_first_game_out():
    msgs = [m for _, m in PF.nba_checks(_pick(), _priced(), _box(star_sat_last=False), INJ, NAMES)[0][2]]
    hit = [m for m in msgs if m.startswith("fresh absence: Big Star")]
    assert len(hit) == 1
    assert "just went out (played the team's last game)" in hit[0]
    assert "0 of this player's 7 games were without him" in hit[0]


# ---- #60: the Challenge doesn't pick before this week's learn has run ----

def test_learn_stale_after_seven_days():
    from sportsedge import challenge
    assert challenge.learn_stale("2026-12-14", {"updated": "2026-12-07"}) is not None     # Monday, learn not run yet
    assert "MISTAKES #60" in challenge.learn_stale("2026-12-14", {"updated": "2026-12-07"})
    assert challenge.learn_stale("2026-12-14", {"updated": "2026-12-14"}) is None
    assert challenge.learn_stale("2026-12-20", {"updated": "2026-12-14"}) is None         # Sunday: 6 days
    assert challenge.learn_stale("2026-12-14", {"updated": None}) is not None


def test_select_refuses_with_a_stale_learn_and_writes_nothing(monkeypatch):
    import pytest
    from sportsedge import challenge
    saved = []
    monkeypatch.setattr(challenge, "load", lambda: pd.DataFrame(columns=challenge.COLS))
    monkeypatch.setattr(challenge, "save", lambda df: saved.append(df))
    monkeypatch.setattr("sportsedge.learn.load", lambda: {"model_weight": 0.3, "disabled": [], "stake_mult": 1.0,
                                                          "updated": "2026-12-07"})
    with pytest.raises(RuntimeError, match="weekly learn"):
        challenge.select("2026-12-14")
    assert saved == []
    # the WCJ numbers behind #60: at 0.30 the shrunk edge clears the 1.5% bar, at 0.20 it doesn't
    from sportsedge.pricing import implied_prob
    e30 = staking.shrunk(0.725, -136, 0.30, 103) - implied_prob(-136)
    e20 = staking.shrunk(0.725, -136, 0.20, 103) - implied_prob(-136)
    assert e30 >= 0.015 > e20
