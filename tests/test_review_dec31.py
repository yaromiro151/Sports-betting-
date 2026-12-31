"""Dec 31 learning review (Wed Dec 30: 6 NBA games).
MISTAKES #87: the fun-mode bet had won and the account only changed when the user asked.
MISTAKES #88: DraftKings writes "Carlton Carrington"; the box score has Bub Carrington. He was third on the Dec 30 fun-mode
shortlist and got through the gate with one WARN and no news check, while two teammates had just been ruled out."""
import pandas as pd

from sportsedge import challenge, funmode as F, preflight as PF, props

NAMES = {"WSH": "Washington Wizards", "TOR": "Toronto Raptors"}


def _box():
    rows = []
    for p, m in (("Bub Carrington", 26.0), ("Will Riley", 27.0)):
        for d in range(10, 20):
            rows.append(dict(game_id=str(d), game_date=f"2026-12-{d}", team="WSH", player=p, pid=p, min=m, starter=1, pts=10.0,
                             reb=2.0, ast=4.0, tpa=4.0, **{"3pm": 1.0}))
    return pd.DataFrame(rows)


INJ = pd.DataFrame([dict(team_name="Washington Wizards", player="Will Riley", status="Out", comment="", date="")])


def _gate(player):
    pick = pd.DataFrame([dict(source="extra", sport="nba", game="WSH @ TOR", player=player, stat="ast", side="under", line=2.5)])
    priced = pd.DataFrame(columns=["player", "stat", "line", "team"])
    (p, team, out), = PF.nba_checks(pick, priced, _box(), INJ, NAMES)
    kind = PF.override_kind(out)
    return team, out, " | ".join(f"{a}: {b}" for a, b in out + ([kind] if kind else []))


def test_draftkings_names_meet_the_box_score_mistake88():
    for dk, espn in (("Carlton Carrington", "Bub Carrington"), ("Herb Jones", "Herbert Jones"), ("Ron Holland", "Ronald Holland II")):
        assert props._norm(dk) == props._norm(espn)
    assert props.unmatched(["Carlton Carrington", "Will Riley Jr.", "Nobody Atall", None], _box()) == ["Nobody Atall"]


def test_carrington_gets_his_news_checks_mistake88():
    team, out, reasons = _gate("Carlton Carrington")
    assert team == "WSH" and any(a == "BLOCK" and b.startswith("fresh absence: Will Riley") for a, b in out)
    assert F.news_problem(reasons)


def test_a_name_with_no_box_score_is_held_mistake88():
    team, out, reasons = _gate("Carl Unknown")
    assert team == "?" and any(a == "WAIT" and "no box score" in b for a, b in out)
    assert "INFORMATION BLOCK" in reasons and F.news_problem(reasons)
    side = dict(player="Carl Unknown", stat="ast", side="under", line=2.5)
    c = pd.DataFrame([dict(sport="nba", game="WSH @ TOR", price=121.0, fair=0.4605, edge=0.008, reads=1, n_books=3, **side)])
    assert F.choose(c, 500.0, pd.DataFrame([dict(reasons=reasons, **side)])) == []


def test_a_finished_bet_still_pending_is_called_out_mistake87(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    monkeypatch.setattr(F, "DIR", tmp_path)
    row = dict(id="2026-12-30-1", date="2026-12-30", sport="nba", game="BOS @ CHI", player="Neemias Queta", stat="pts",
               side="under", line=11.5, price=103, stake=126, status="pending", why=F.TAG)
    pd.DataFrame([dict(game="BOS @ CHI", commence="2026-12-31T01:10:00Z")]).to_csv(tmp_path / "2026-12-30.csv", index=False)
    challenge.save(pd.DataFrame([row]).reindex(columns=challenge.COLS))
    assert F.overdue(pd.Timestamp("2026-12-31T03:00Z")) == ""
    assert "funmode final 2026-12-30" in F.overdue(pd.Timestamp("2026-12-31T03:45Z"))
    challenge.save(pd.DataFrame([{**row, "status": "won"}]).reindex(columns=challenge.COLS))
    assert F.overdue(pd.Timestamp("2026-12-31T05:00Z")) == ""
