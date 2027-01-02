"""Fun mode for the Challenge Account (user OK Dec 27): one price-picked pregame bet a day, 15% of the balance (25%
through Jan 1), plus up to two halftime overs at 5% (user OK Jan 1)."""
import numpy as np
import pandas as pd
import pytest

from sportsedge import challenge, funmode as F, learn


def _cons(**kw):
    base = dict(game="A @ B", commence="2026-12-28T00:00:00Z", player="P One", stat="reb", line=5.5, over=100, under=-125,
                n_books=5, cons_over=0.52, sharp_over=np.nan)
    return pd.DataFrame([{**base, **kw}])


def test_stake_is_15_percent_and_never_more_than_the_goal_needs():
    assert F.stake(614.27) == 92 and F.stake(614.27, f=F.HT_STAKE_F) == 31
    assert F.stake(1450, -110) == 55                      # wins exactly the last $50
    assert F.stake(1500) == 0 and F.stake(9) == 0
    assert F.stake(12) == 2 and F.stake(12, f=F.HT_STAKE_F) == 1


def test_a_side_needs_a_fair_price_from_solid_reads():
    c = F.candidates(_cons())
    assert len(c) == 1 and c.side[0] == "over" and c.edge[0] == 0.02
    assert F.candidates(_cons(n_books=2)).empty            # thin: fewer than 3 books and no Pinnacle
    assert F.candidates(_cons(cons_over=0.49)).empty       # DK is worse than fair on both sides
    assert F.candidates(_cons(sharp_over=0.48)).empty      # Pinnacle more than 1 point against it
    assert F.candidates(_cons(over=200, under=-250, cons_over=0.40)).empty        # longer than +130
    assert F.candidates(_cons(), now=pd.Timestamp("2026-12-28T01:00Z")).empty        # already started


def test_choose_takes_the_best_checked_side():
    c = pd.concat([F.candidates(_cons(player=p, game=g, cons_over=f)) for p, g, f in
                   (("P One", "A @ B", 0.54), ("P Two", "C @ D", 0.53), ("P Three", "E @ F", 0.52))], ignore_index=True)
    row = dict(stat="reb", side="over", line=5.5)
    gate = pd.DataFrame([dict(player="P One", reasons="BLOCK: x | PASS: if overridden: INFORMATION BLOCK, not caution (y).", **row),
                         dict(player="P Two", reasons="BLOCK: rule: low volume | PASS: if overridden: caution only (z)", **row)])
    got = F.choose(c, 443.34, gate)
    assert [(g["player"], g["stake"]) for g in got] == [("P Two", 67)]        # One has news, Three was never checked
    assert F.news_problem("WAIT: player is Questionable") and not F.news_problem("WARN: thin")


def test_worst_price_is_the_fair_price():
    assert F.worst_price(0.5) == -100 and F.worst_price(0.52) == -108 and F.worst_price(0.48) == 109


def test_a_pinnacle_only_fair_number_says_so_mistake82():
    c = F.candidates(_cons(stat="pts", line=7.5, over=-131, under=102, n_books=2, cons_over=0.5302, sharp_over=0.5711))
    assert len(c) == 1 and c.reads[0] == 1                 # still qualifies: the label changes, not the rule
    assert F.fair_source(c.iloc[0].to_dict()) == "Pinnacle alone (2 other books at this line: 53.0%)"
    assert F.fair_source(F.candidates(_cons()).iloc[0].to_dict()) == "5 other books"
    assert F.fair_source(F.candidates(_cons(sharp_over=0.51)).iloc[0].to_dict()) == "Pinnacle and 5 other books"
    assert F.fair_source(dict(reads=1, n_books=2)) == "Pinnacle alone"       # a shortlist saved before books_fair


def test_select_logs_once_and_needs_graded_bets(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    c = F.candidates(_cons())
    gate = pd.DataFrame([dict(player="P One", stat="reb", side="over", line=5.5, reasons="")])
    new = F.select("2026-12-27", c, gate)
    assert len(new) == 1 and new.stake.iloc[0] == 75 and new.why.iloc[0].startswith("Fun mode")
    assert len(F.select("2026-12-27", c, gate)) == 1 and len(challenge.load()) == 1
    with pytest.raises(RuntimeError, match="grade the pending"):
        F.select("2026-12-28", c, gate)


def test_the_model_never_learns_from_fun_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    row = {**dict.fromkeys(challenge.COLS), "sport": "nba", "stat": "reb", "side": "over", "price": -110, "stake": 10,
           "status": "won", "profit": 9.1, "model_p": 0.6}
    before = pd.DataFrame([{**row, "id": "a", "date": "2026-12-01", "why": "Model 60%"}])
    challenge.save(before)
    n = len(learn._graded())
    challenge.save(pd.concat([before, pd.DataFrame([{**row, "id": "b", "date": "2026-12-27", "why": "Fun mode: x"}])]))
    assert len(learn._graded()) == n


def test_the_old_selector_is_off_in_fun_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    with pytest.raises(RuntimeError, match="fun mode"):
        challenge.select("2026-12-27")


def test_a_day_with_no_qualifying_side_still_goes_through_the_gate(tmp_path):
    """Dec 30: the 11:47 shortlist was empty, and preflight --csv crashed on a file with no header."""
    from sportsedge import funmode as F, preflight as PF
    cons = pd.DataFrame([dict(game="AAA @ BBB", commence="2030-01-01T00:00:00Z", player="No Edge", stat="ast", line=5.5,
                              over=-120, under=-120, sharp_over=0.50, cons_over=0.50, n_books=6)])
    c = F.candidates(cons)
    assert c.empty and list(c.columns) == F.CAND_COLS
    f = tmp_path / "2030-01-01.csv"
    c.to_csv(f, index=False)
    assert PF.load_picks("2030-01-01", str(f)).empty
    assert F.choose(pd.read_csv(f), 500.0, pd.DataFrame(columns=["player", "stat", "side", "line", "verdict", "reasons"])) == []


def _espn(done):
    def fake(url, params=None, retries=3):
        if url.endswith("/scoreboard"):
            comp = [{"homeAway": "home", "team": {"abbreviation": "CHI"}}, {"homeAway": "away", "team": {"abbreviation": "BOS"}}]
            return {"events": [{"id": "1", "status": {"type": {"completed": done}}, "competitions": [{"competitors": comp}]}]}
        ath = [{"athlete": {"displayName": "Neemias Queta"}, "stats": ["20", "11", "1-1", "2", "0"]}]
        return {"boxscore": {"players": [{"statistics": [{"labels": ["MIN", "PTS", "3PT", "REB", "AST"], "athletes": ath}]}]}}
    return fake


def test_the_bet_is_graded_when_its_game_ends(tmp_path, monkeypatch):
    """Dec 30: Queta's under had won, but the account only changed when the user asked."""
    from sportsedge.sources import espn
    monkeypatch.setattr(challenge, "PATH", tmp_path / "c.csv")
    row = dict(id="2026-12-30-1", date="2026-12-30", sport="nba", game="BOS @ CHI", player="Neemias Queta", stat="pts",
               side="under", line=11.5, price=103, stake=126, status="pending", why=F.TAG)
    challenge.save(pd.DataFrame([row]).reindex(columns=challenge.COLS))
    monkeypatch.setattr(espn, "get_json", _espn(False))
    assert F.grade_final("2026-12-30") is None                       # still playing: nothing changes
    assert challenge.load().status.iloc[0] == "pending"
    monkeypatch.setattr(espn, "get_json", _espn(True))
    g = F.grade_final("2026-12-30").iloc[0]
    assert (g.status, g.final, g.profit) == ("won", 11.0, 129.78)
    assert F.grade_final("2026-12-30").iloc[0].status == "won"       # a second run changes nothing


def test_unfiled_injury_report_holds_a_side():
    """Dec 31 (MISTAKES #77): Murray led the shortlist with only WARNs, one of them that NY and PHX hadn't filed."""
    import inspect
    from sportsedge import funmode as F, preflight as PF
    assert F.UNFILED in inspect.getsource(PF)                      # the gate still uses these words
    held = 'WARN: no official injury report yet from NY or PHX: "not listed" proves nothing | PASS: if overridden: caution only'
    assert F.news_problem(held)
    assert not F.news_problem("BLOCK: rule: role player | PASS: if overridden: caution only")


def test_select_looks_at_dk_again_before_logging_mistake91(capsys):
    """Jan 1: Duncan Robinson U13.5 was -108 in the snapshot and -123 two minutes later. Fair 52.8% needs -111 or better."""
    c = pd.concat([F.candidates(_cons(player="Duncan Robinson", stat="pts", line=13.5, over=-118, under=-108,
                                      cons_over=0.4813, sharp_over=0.4621)),
                   F.candidates(_cons(player="P Two", game="C @ D", cons_over=0.505))], ignore_index=True)
    gate = c[["player", "stat", "side", "line"]].assign(reasons="")
    two = pd.DataFrame([dict(player="P Two", stat="reb", line=5.5, over=102, under=-130)])

    def dk(under, line=13.5):
        rob = pd.DataFrame([dict(player="Duncan Robinson", stat="pts", line=line, over=-102, under=under)])
        return lambda game: rob if game == "A @ B" else two

    got = F.choose(F.confirm(c, 819.27, gate, dk(-123)), 819.27, gate)
    assert [(g["player"], g["price"]) for g in got] == [("P Two", 102)]           # next side, at tonight's price
    assert "DK was -108, now -123, worse than -111" in capsys.readouterr().out
    assert F.choose(F.confirm(c, 819.27, gate, dk(-110)), 819.27, gate)[0]["price"] == -110     # moved, still fair
    assert F.choose(F.confirm(c, 819.27, gate, dk(-108, 12.5)), 819.27, gate)[0]["player"] == "P Two"     # line moved
    assert F.confirm(c, 819.27, gate, lambda game: pd.DataFrame()).empty          # DK has taken everything down
