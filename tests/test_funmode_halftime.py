"""Halftime overs in fun mode (user OK Jan 1): up to two a day at 5% of the balance, teams up 6-14 only."""
import pandas as pd
import pytest

from sportsedge import challenge, funmode as F, halftime as H, learn

DAY = "2027-01-02"


def _row(player="D Jenkins", stat="3pm", line=4.5, over=-160, game="ORL @ DET (Halftime, 54-65)", team="DET", lead=11.0,
         now=4.0, need=1.0, exp_left=1.8, model=0.744, role=True):
    from sportsedge.pricing import implied_prob
    return dict(stale=False, game=game, player=player, team=team, stat=stat, line=line, over=over, under=110, now=now,
                need=need, exp_left=exp_left, model_over=model, edge_over=model - implied_prob(over), role=role, period=2,
                team_lead=lead)


def _audit(rows, verdict="KEEP"):
    return pd.DataFrame([dict(player=r["player"], stat=r["stat"], side="over", line=r["line"], verdict=verdict) for r in rows])


def _dk(rows, **price):
    def quotes(game):
        return pd.DataFrame([dict(player=r["player"], stat=r["stat"], line=r["line"], over=price.get(r["player"][0], r["over"]))
                             for r in rows if r["game"].startswith(game)])
    return quotes


LIVE = [dict(away="ORL", home="DET", period=2, played=24), dict(away="LAC", home="TOR", period=2, played=24)]
TOR = dict(game="LAC @ TOR (0.0 - 2nd, 47-60)", team="TOR", lead=13.0, stat="pts", line=13.5, over=-120, now=9.0, need=5.0,
           exp_left=6.1, model=0.665)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    old = dict(id="2027-01-01-1", date="2027-01-01", sport="nba", game="ORL @ DET", player="W Carter", stat="reb", side="over",
               line=7.5, price=112, stake=205, status="lost", profit=114.27, why="Fun mode: x")       # balance 614.27
    challenge.save(pd.DataFrame([old]).reindex(columns=challenge.COLS))


def _bet(rows, audit=None, **kw):
    kw.setdefault("quotes", _dk(rows))
    return F.halftime_bets(DAY, pd.DataFrame(rows), _audit(rows) if audit is None else audit, games=kw.pop("games", LIVE), **kw)


def test_two_bets_at_5_percent_one_per_game(ledger, capsys):
    rows = [_row(), _row(stat="pts", line=22.5, over=-135, now=16.0, need=7.0, exp_left=9.8, model=0.761),
            _row("J Battle", **TOR), ]
    got = _bet(rows)
    assert [(r.id, r.player, r.stat, r.price, r.stake) for r in got.itertuples()] == [
        ("2027-01-02-1", "D Jenkins", "3pm", -160, 31), ("2027-01-02-2", "J Battle", "pts", -120, 31)]
    assert got.why.str.startswith(F.HT_TAG).all() and "already a halftime bet on ORL @ DET" in capsys.readouterr().out
    assert _bet([_row("T Third", game="AAA @ BBB (Halftime, 50-60)")]).empty                    # two a day is the limit
    assert "2 already today" in capsys.readouterr().out


def test_only_an_audited_line_from_the_actual_half_while_it_lasts(ledger, capsys):
    r = _row()
    assert _bet([r], _audit([r], "DROP")).empty and _bet([r], _audit([])
                                                         .reindex(columns=["player", "stat", "side", "line", "verdict"])).empty
    assert _bet([{**r, "game": "ORL @ DET (3:40 - 2nd, 43-54)"}]).empty                         # the early look
    assert _bet([r], games=[{**LIVE[0], "period": 3}]).empty                                    # too late to place it
    out = capsys.readouterr().out
    for w in ("no KEEP", "isn't from the actual half", "3rd quarter has started"):
        assert w in out
    assert challenge.load().shape[0] == 1                                                        # nothing was logged


def test_only_teams_up_6_to_14(ledger):
    for lead in (3.0, 15.0, -8.0):
        assert _bet([_row(lead=lead)]).empty


def test_the_second_look_at_dk(ledger, capsys):
    r = _row()                                                     # 74.4% live: 64.4% is the most DK may charge, -180
    assert _bet([r], quotes=_dk([r], D=-190)).empty and "needs -180 or better" in capsys.readouterr().out
    assert _bet([r], quotes=lambda g: pd.DataFrame()).empty and "the line is gone" in capsys.readouterr().out
    got = _bet([r], quotes=_dk([r], D=-170))
    assert got.price.iloc[0] == -170 and "no bet below -180" in got.why.iloc[0]


def test_a_halftime_bet_does_not_use_up_the_days_pick(ledger):
    _bet([_row()])
    c = F.candidates(pd.DataFrame([dict(game="A @ B", commence="2027-01-03T00:00:00Z", player="P One", stat="reb", line=5.5,
                                        over=100, under=-125, n_books=5, cons_over=0.52, sharp_over=float("nan"))]))
    gate = pd.DataFrame([dict(player="P One", stat="reb", side="over", line=5.5, reasons="")])
    new = F.select(DAY, c, gate)
    assert [(r.id, r.stake) for r in new.itertuples()] == [("2027-01-02-2", 92)]
    with pytest.raises(RuntimeError, match="grade the pending"):
        F.select("2027-01-03", c, gate)                            # a halftime bet left open blocks the next day's stake


def test_they_stop_after_30_if_they_lost_money(ledger, capsys):
    base, learned = challenge.load(), len(learn._graded())

    def with_record(profits):
        h = pd.DataFrame([dict(id=f"2027-01-0{3 + i // 9}-{i}", date="2026-12-31", sport="nba", game="A @ B", player=f"P{i}", stat="pts",
                               side="over", line=9.5, price=-110, stake=10, status="won" if p > 0 else "lost", profit=p,
                               why=F.HT_TAG + ": x") for i, p in enumerate(profits)]).reindex(columns=challenge.COLS)
        challenge.save(pd.concat([base, h], ignore_index=True))
    with_record([9, -10] * 15)
    assert not F.halftime_record()["on"] and _bet([_row()]).empty and "halftime bets are off: 15-15" in capsys.readouterr().out
    with_record([11, -10] * 15)
    assert F.halftime_record()["on"]
    with_record([9, -10] * 14)
    assert F.halftime_record()["on"]                               # 28 graded: too early to judge
    assert len(learn._graded()) == learned                         # the model never learns from them


def test_each_bet_is_graded_when_its_own_game_ends(ledger, monkeypatch):
    _bet([_row(), _row("J Battle", **TOR)])
    box = {"ORL @ DET": (True, {(F._norm("D Jenkins"), "3pm"): 5.0}), "LAC @ TOR": (False, {})}
    monkeypatch.setattr(F, "espn_box", lambda game, day: box[game])
    assert F.grade_final(DAY, "ORL @ DET").status.tolist() == ["won"]
    assert F.grade_final(DAY) is None and challenge.load().status.tolist()[-1] == "pending"      # Toronto is still playing
    box["LAC @ TOR"] = (True, {(F._norm("J Battle"), "pts"): 9.0})
    assert F.grade_final(DAY).status.tolist() == ["won", "lost"]


def test_an_open_halftime_bet_gets_the_grade_me_line(ledger, tmp_path, monkeypatch):
    _bet([_row()])
    monkeypatch.setattr(F, "tip_of", lambda day, game: pd.Timestamp("2027-01-03T00:40Z"))
    assert F.overdue(pd.Timestamp("2027-01-03T03:00Z")) == ""
    assert "ORL @ DET (D Jenkins)" in F.overdue(pd.Timestamp("2027-01-03T03:20Z"))


def test_half_ready_waits_for_the_break():
    g = dict(away="ORL", home="DET", period=2, played=20.4, detail="3:40 - 2nd")
    assert not H.half_ready([g], ["ORL", "DET"])[0] and not H.half_ready([], ["ORL"])[0]
    assert H.half_ready([{**g, "played": 24.0}], ["ORL", "DET"])[0]
    other = dict(away="LAC", home="TOR", period=2, played=24.0, detail="Halftime")
    assert not H.half_ready([g, other], ["ORL", "DET", "LAC", "TOR"])[0]                         # why each game gets its own job
    assert H.half_ready([g, {**other, "period": 3}], ["ORL", "DET", "LAC", "TOR"])[0]
