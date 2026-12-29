"""Dec 29 learning review (Mon Dec 28: 4 NBA games, NYG @ DET).
MISTAKES #84: the CLE @ BOS halftime watcher (tip 01:10Z) was started at 00:01Z with a typed 7,100-second cap and ran out at
01:59Z with 6:06 left in the 2nd quarter. A restart caught the half at 3:21, by hand. `halftime plan` said a first-tip
watcher covered the row, but not the earliest time to start one, and the cap was typed. Now `plan` has `start_from`, and
`halftime watch` takes its wait from the board's tip time and refuses a start that would end too early."""
import pandas as pd
import pytest

from sportsedge import halftime as H

BOARD = pd.DataFrame([dict(away=a, home=h, commence=c, player=f"p{i}", stat="pts", line=10.5)
                      for i, (a, h, c) in enumerate([("NO", "TOR", "2026-12-29T00:40:00Z"),
                                                     ("CLE", "BOS", "2026-12-29T01:10:00Z"),
                                                     ("MIN", "DEN", "2026-12-29T03:40:00Z")])])
at = lambda s: pd.Timestamp(s, tz="UTC")


def test_a_watcher_started_too_early_is_refused_with_the_right_start_time_mistake84():
    secs, msg = H.watch_seconds(BOARD, ["CLE", "BOS"], at("2026-12-29 00:01"))          # the Dec 28 start
    assert secs == 0 and "TOO EARLY" in msg and "00:35Z or later" in msg
    secs, msg = H.watch_seconds(BOARD, ["cle", "bos"], at("2026-12-29 00:35"))
    assert secs == 7200 and "until 02:35Z" in msg                                       # the half came at about 02:03Z
    assert H.watch_seconds(BOARD, ["CLE", "BOS"], at("2026-12-29 01:59"))[0] == 36 * 60  # the restart


def test_a_watcher_needs_its_teams_on_the_board_and_a_half_still_to_come_mistake84():
    now = at("2026-12-29 00:45")
    assert H.watch_seconds(BOARD, ["CLE", "BKN"], now) == (0, "not on the day's props board: BKN")
    assert H.watch_seconds(pd.DataFrame(), ["CLE"], now)[0] == 0
    secs, msg = H.watch_seconds(BOARD, ["NO", "TOR"], at("2026-12-29 02:10"))
    assert secs == 0 and "half is over" in msg


def test_plan_prints_the_earliest_start_for_each_row_mistake84():
    w = H.waves(BOARD).set_index("games")
    assert w.start_from.to_dict() == {"NO @ TOR": "00:05Z", "CLE @ BOS": "00:35Z", "MIN @ DEN": "03:05Z"}
    assert "start_from" in H.plan_text(BOARD, "2026-12-28") and "halftime watch" in H.plan_text(BOARD, "2026-12-28")


def test_watch_fires_on_the_trigger_survives_a_failed_poll_and_says_when_it_times_out(monkeypatch, tmp_path, capsys):
    (tmp_path / "data").mkdir()
    BOARD.to_csv(tmp_path / "data/props_2026-12-28.csv", index=False)
    monkeypatch.setattr(H, "ROOT", tmp_path)
    clock = {"t": at("2026-12-29 01:59")}
    monkeypatch.setattr(H.pd.Timestamp, "now", classmethod(lambda cls, tz=None: clock["t"]), raising=False)
    monkeypatch.setattr(H.time, "time", lambda: clock["t"].timestamp())

    def sleep(s):
        clock["t"] += pd.Timedelta(seconds=s)
    monkeypatch.setattr(H.time, "sleep", sleep)
    game = lambda played, detail: dict(away="CLE", home="BOS", period=2, played=played, detail=detail)
    polls = iter([[game(17.9, "6:06 - 2nd")], RuntimeError("espn"), [game(20.6, "3:21 - 2nd")]])

    def live_games():
        x = next(polls)
        if isinstance(x, Exception):
            raise x
        return x
    monkeypatch.setattr(H.L, "live_games", live_games)
    assert H.watch(["CLE", "BOS"], "2026-12-28") is True
    assert "due: CLE @ BOS (3:21 - 2nd)" in capsys.readouterr().out
    monkeypatch.setattr(H.L, "live_games", lambda: [game(12.0, "Delay")])
    assert H.watch(["CLE", "BOS"], "2026-12-28") is False
    assert "TIMEOUT, no snapshot taken" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:                    # past the half: no snapshot, no odds call
        H.main(["watch", "CLE,BOS", "--tag", "x", "--date", "2026-12-28"])
    assert e.value.code == 1
