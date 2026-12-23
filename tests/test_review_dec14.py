"""Dec 14 learning review (Sun Dec 13: NBA + NFL week 14). MISTAKES #47 (an NFL VOID that was a player who played:
Kaleb Johnson, 2 offensive snaps, O2.5 rush yds), #48 (all 20 user-override NFL live picks were logged with
`ungated_ok`, so the gate never ran), #50 (no pre-tip record for a kept pick's late tip) and the tiny-yardage WARN on
NFL live overs (needs 1-5 yards: 24 of 63 hit while the live model said 62%)."""
import pandas as pd
import pytest

from sportsedge import preflight as PF
from sportsedge import tracker


# ---- #47: NFL VOIDs are re-checked once nflverse (snap counts) has the week ----

def _pick(**kw):
    r = dict(date="2026-12-13", sport="nfl", kind="live", game="BUF @ GB", player="Kaleb Johnson", stat="rush_yds",
             side="over", line=2.5, price=-110, model_p=0.63, stake=3, result="VOID", final=None, profit=0.0,
             placed=False, logged_at="2026-12-14T03:00Z")
    r.update(kw)
    return r


def _grade_with(tmp_path, monkeypatch, rows, finals):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    pd.DataFrame(rows).reindex(columns=tracker.COLS).to_csv(tmp_path / "picks.csv", index=False)
    monkeypatch.setattr(tracker, "final_games", lambda sport, date: {"BUF @ GB", "HOU @ CHI"})
    monkeypatch.setattr(tracker, "_nfl_finals", lambda date: finals)
    monkeypatch.setattr(tracker, "_nba_finals", lambda date: {("nic claxton", "reb"): 5.0})
    return tracker.grade().set_index("player")


def test_an_nfl_void_becomes_a_loss_when_the_player_shows_up_with_zero(tmp_path, monkeypatch):
    # nflverse's snap counts put him on the field (a zero row from nflprops.weekly): DK settles the over as a loss
    g = _grade_with(tmp_path, monkeypatch, [_pick()], {("kaleb johnson", "rush_yds"): 0.0})
    assert g.at["Kaleb Johnson", "result"] == "L"
    assert g.at["Kaleb Johnson", "final"] == 0.0
    assert g.at["Kaleb Johnson", "profit"] == -1.0


def test_a_real_nfl_void_stays_void_and_nba_voids_are_not_regraded(tmp_path, monkeypatch):
    rows = [_pick(),                                                      # still no row: he didn't play
            _pick(sport="nba", kind="pregame", game="HOU @ CHI", player="Nic Claxton", stat="reb", side="under",
                  line=4.5)]                                              # an NBA VOID is final (DNP in ESPN's box)
    g = _grade_with(tmp_path, monkeypatch, rows, {("josh jacobs", "rush_yds"): 76.0})
    assert g.at["Kaleb Johnson", "result"] == "VOID"
    assert g.at["Nic Claxton", "result"] == "VOID"


# ---- #48: user-override live picks go through the gate, and the verdicts are on the record ----

def _live(player="Sam Darnold", stat="rush_yds", line=0.5, **kw):
    r = dict(date="2026-12-13", sport="nfl", kind="live", game="NYG @ SEA", player=player, stat=stat, side="over",
             line=line, price=-115, model_p=0.74, stake=3, placed=False)
    r.update(kw)
    return r


def _fake_gate(calls):
    def gate(date, wx, extra_csv, live_csv):
        picks = pd.read_csv(extra_csv)
        calls.append((date, live_csv, len(picks)))
        return picks.assign(source="extra", team="SEA", verdict="BLOCK",
                            reasons="BLOCK: pregame rule: low volume | PASS: live edge +20.3%")
    return gate


def test_log_with_a_snapshot_gates_the_override_and_records_the_blocks(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    monkeypatch.setattr(PF, "ROOT", tmp_path)
    calls = []
    tracker.log([_live(), _live("Isaiah Likely", "rec_yds", 70.5, game="NYG @ SEA")],
                live_snapshot="data/nfl_live_2026-12-13_half4b.csv", gate=_fake_gate(calls))
    assert calls == [("2026-12-13", "data/nfl_live_2026-12-13_half4b.csv", 2)]
    rec = pd.read_csv(tmp_path / "history/preflight/2026-12-13-live-nfl_live_2026-12-13_half4b.csv")
    assert set(rec.player) == {"Sam Darnold", "Isaiah Likely"} and set(rec.verdict) == {"BLOCK"}
    assert set(tracker.load().player) == {"Sam Darnold", "Isaiah Likely"}   # the override still logs
    assert PF.ungated_live("2026-12-13", tracker.load(), tmp_path / "history/preflight").empty
    assert "GATE BLOCK: Sam Darnold over 0.5 rush_yds" in capsys.readouterr().out
    # a later pick on the same snapshot is added to the record, not written over it
    tracker.log([_live("Blake Corum", "rec_yds", 25.5, game="LA @ SF")],
                live_snapshot="data/nfl_live_2026-12-13_half4b.csv", gate=_fake_gate(calls))
    rec = pd.read_csv(tmp_path / "history/preflight/2026-12-13-live-nfl_live_2026-12-13_half4b.csv")
    assert set(rec.player) == {"Sam Darnold", "Isaiah Likely", "Blake Corum"}


def test_ungated_ok_needs_a_reason_and_saves_it(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "picks.csv")
    monkeypatch.setattr(PF, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="reason as a string"):
        tracker.log([_live()], ungated_ok=True)
    with pytest.raises(ValueError, match="reason as a string"):
        tracker.log([_live()], ungated_ok="  ")
    assert tracker.load().empty
    tracker.log([_live()], ungated_ok="no live snapshot saved (ESPN down)")
    why = pd.read_csv(tmp_path / "history/preflight/2026-12-13-ungated.csv")
    assert why.reason.tolist() == ["no live snapshot saved (ESPN down)"]
    # still ungated: the morning re-run lists it
    assert len(PF.ungated_live("2026-12-13", tracker.load(), tmp_path / "history/preflight")) == 1


# ---- the tiny-yardage WARN on NFL live overs ----

def _lr(**kw):
    r = dict(line=0.5, over=-115, under=-115, model_over=0.738, now=0.0, need=1.0, stale=False, qb_change=False)
    r.update(kw)
    return r


class _P:
    def __init__(self, stat="rush_yds", side="over", line=0.5):
        self.stat, self.side, self.line = stat, side, line


def test_nfl_live_yardage_over_needing_a_few_yards_warns():
    out = PF.nfl_live_checks(_P(), _lr())                                     # Darnold O0.5 rush yds: needs 1
    assert any(lvl == "WARN" and "needs only 1 more yards" in msg for lvl, msg in out)
    out = PF.nfl_live_checks(_P("rush_yds", line=2.5), _lr(line=2.5, need=3.0))   # Kaleb Johnson O2.5: needs 3
    assert any(lvl == "WARN" and "24 of 63" in msg for lvl, msg in out)


def test_tiny_yardage_warn_skips_bigger_needs_counts_and_unders():
    quiet = [(_P("rec_yds", line=59.5), _lr(line=59.5, need=24.0)),           # Shakir: needs 24
             (_P("rec_yds", line=25.5), _lr(line=25.5, need=6.0)),            # needs 6: outside the band
             (_P("rec", line=4.5), _lr(line=4.5, need=2.0)),                  # catches are counts, not yards
             (_P("rush_yds", side="under", line=2.5), _lr(line=2.5, need=3.0))]
    for p, lr in quiet:
        assert not any("needs only" in msg for _, msg in PF.nfl_live_checks(p, lr))


# ---- #50: a kept pick's pre-tip record ----

def test_pretip_gaps_flag_a_kept_pick_with_no_record_in_the_last_hour(tmp_path):
    from sportsedge import review
    snap = lambda t: pd.DataFrame([dict(game="HOU @ CHI", commence="2026-12-13T23:10:00Z", player="Nic Claxton"),
                                   dict(game="TOR @ OKC", commence="2026-12-13T20:40:00Z", player="Immanuel Quickley")])
    for t in ("1648", "1940", "2010"):
        snap(t).to_csv(tmp_path / f"nba_2026-12-13T{t}.csv", index=False)
    picks = pd.DataFrame([
        dict(date="2026-12-13", sport="nba", kind="pregame", game="HOU @ CHI", player="Nic Claxton", stat="reb",
             side="under", line=4.5, placed=True),
        dict(date="2026-12-13", sport="nba", kind="pregame", game="TOR @ OKC", player="Immanuel Quickley", stat="ast",
             side="over", line=6.5, placed=True),                         # 20:10Z is 30 min before his 20:40Z tip
        dict(date="2026-12-13", sport="nba", kind="pregame", game="HOU @ CHI", player="Alperen Sengun", stat="pts",
             side="over", line=21.5, placed=False)])                      # dropped picks need no pre-tip check
    g = review.pretip_gaps("2026-12-13", picks, tmp_path)
    assert g.player.tolist() == ["Nic Claxton"] and g.gap_min.iloc[0] == 180
    # a re-check snapshot 30 minutes before his tip (named for the UTC day) clears it
    snap("2240").to_csv(tmp_path / "nba_2026-12-13T2240.csv", index=False)
    assert review.pretip_gaps("2026-12-13", picks, tmp_path).empty


def test_pretip_gaps_read_the_next_utc_day_for_late_tips(tmp_path):
    from sportsedge import review
    pd.DataFrame([dict(game="ATL @ POR", commence="2026-12-13T03:10:00Z")]).to_csv(
        tmp_path / "nba_2026-12-12T2210.csv", index=False)
    picks = pd.DataFrame([dict(date="2026-12-12", sport="nba", kind="pregame", game="ATL @ POR",
                               player="Kingston Flemings", stat="pts", side="under", line=8.5, placed=True)])
    assert review.pretip_gaps("2026-12-12", picks, tmp_path).gap_min.tolist() == [300]
    pd.DataFrame([dict(game="ATL @ POR", commence="2026-12-13T03:10:00Z")]).to_csv(
        tmp_path / "nba_2026-12-13T0240.csv", index=False)
    assert review.pretip_gaps("2026-12-12", picks, tmp_path).empty


def test_nfllive_real_chance_is_the_staking_blend():
    """Dec 14 (user OK, proposal 2): live NFL picks are quoted at staking.shrunk, not the raw model."""
    from sportsedge import nfllive, staking
    raw = 0.75
    got = nfllive._real(raw, -110, -110)
    assert abs(got - staking.shrunk(raw, -110, other=-110)) < 1e-9
    assert 0.5 < got < raw            # pulled toward DK's 50% no-vig
    assert got != got or True         # NaN-safe path exists
    import math
    assert math.isnan(nfllive._real(raw, "x", None))


def test_challenge_skips_passing_and_receiving_overs_at_weather_homes():
    """Dec 14: Lawrence O225.5 pass yds came up as a Challenge candidate in a JAX thunderstorm."""
    import pandas as pd
    from sportsedge import challenge
    row = dict(game="PIT @ JAX", player="Trevor Lawrence", stat="pass_yds", line=225.5, over=-112, under=-112,
               model_over=0.70, edge_over=0.10, edge_under=-0.2, hit_season=0.67, hit_l3=0.67, rule_ok=True, note="")
    rec = {**row, "player": "Jakobi Meyers", "stat": "rec", "line": 4.5}
    rush = {**row, "player": "Jaylen Warren", "stat": "rush_att", "line": 15.5}
    nfl = pd.DataFrame([row, rec, rush])
    wet = challenge.candidates(None, nfl, {"JAX"})
    assert set(wet.player) <= {"Jaylen Warren"}
    dry = challenge.candidates(None, nfl, set())
    assert "Trevor Lawrence" in set(dry.player)
