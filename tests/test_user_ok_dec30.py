"""User OK, Dec 30: halftime overs on teams up 6-14 are a WARN at a $0 stake, not a BLOCK (review of Dec 29, proposal 1)."""
import pandas as pd
import pytest

from sportsedge import halftime as HT
from sportsedge import live as L
from sportsedge import preflight as PF
from test_halftime_playbook import NAMES, NO_INJ, _box, _live_pick, _pick, _pregame, _row


def _up(n, **kw):
    return _row(game=f"NY @ CHA (Halftime, {50 + n}-50)", **kw)


@pytest.mark.parametrize("lead,verdict", [(5, None), (6, "WARN"), (14, "WARN"), (15, "BLOCK"), (-6, "BLOCK")])
def test_the_lead_decides_warn_or_block(lead, verdict):
    res = [(lvl, m) for lvl, m in PF.live_checks(_pick(), _up(lead)) if "halftime playbook: team" in m]
    assert [lvl for lvl, _ in res] == ([verdict] if verdict else [])
    assert L.lead_caution(_up(lead)) is (verdict == "WARN")


def test_anything_else_wrong_still_blocks():
    for bad in (dict(stat="ast"), dict(need=3.0), dict(over=125), dict(stale=True)):
        res = PF.live_checks(_pick(stat=bad.get("stat", "3pm")), _up(10, **bad))
        assert any(lvl == "BLOCK" and "halftime playbook: team up 10" in m for lvl, m in res), bad
        assert not L.lead_caution(_up(10, **bad))
    assert not L.lead_caution(_up(10, edge_over=0.05))                       # under the 10% live minimum
    res = PF.live_checks(_pick(), _up(10, model_over=0.56))
    assert any(lvl == "BLOCK" and "live minimum" in m for lvl, m in res)
    res = PF.live_checks(_pick(side="under"), _up(10))                       # unders are not part of the OK
    assert any(lvl == "BLOCK" and "live unders lost" in m for lvl, m in res)


def test_the_gate_lets_a_caution_line_through_but_keeps_news_checks():
    pre = _pregame().assign(mkt_ok_o=False)                                  # role rule and market both miss
    res = PF.nba_checks(_live_pick(), pre, _box(), NO_INJ, NAMES, live=pd.DataFrame([_up(10)]))[0][2]
    assert not any(lvl == "BLOCK" for lvl, _ in res)
    assert sum(lvl == "WARN" for lvl, _ in res) >= 3
    out = pd.DataFrame([dict(team_name="New York Knicks", player="Bench Shooter", status="Out")])
    res = PF.nba_checks(_live_pick(), pre, _box(), out, NAMES, live=pd.DataFrame([_up(10)]))[0][2]
    assert any(lvl == "BLOCK" for lvl, _ in res)


def test_a_caution_line_never_counts_as_a_playbook_over_and_is_never_staked(tmp_path, monkeypatch):
    from sportsedge import staking
    monkeypatch.setattr(staking, "model_weight", lambda *a, **k: 0.3)       # a weight that would stake this line
    monkeypatch.setattr(HT, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "history/preflight").mkdir(parents=True)
    seen = {}

    def gate(date, extra_csv, live_csv):
        seen["picks"] = pd.read_csv(extra_csv)
        return seen["picks"].assign(source="extra", verdict="WARN", reasons="")
    monkeypatch.setattr(PF, "run", gate)
    hot = dict(model_over=0.72, over=-130, under=100, edge_over=0.155)
    priced = pd.DataFrame([_up(10, player="Up Ten", **hot), _up(20, player="Up Twenty", **hot), _row(player="Close", **hot)])
    res = HT.run(["NY", "CHA"], "t", date="2026-12-30", priced=priced)
    assert list(res["picks"].player) == ["Close"] and res["picks"].stake.iloc[0] > 0
    assert list(res["cautions"].player) == ["Up Ten"] and res["cautions"].stake.iloc[0] == 0
    assert list(res["board"].player) == ["Close", "Up Ten", "Up Twenty"]
    assert list(seen["picks"].player) == ["Close", "Up Ten"]                 # both lists go through the gate
    msgs = [m for _, m in PF.live_checks(_pick(), _up(10, **hot))]
    assert any(m.startswith("coded stake: $0") for m in msgs)


def test_props_anyway_doesnt_repeat_the_caution_list(tmp_path, monkeypatch):
    monkeypatch.setattr(HT, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "history/preflight").mkdir(parents=True)
    monkeypatch.setattr(PF, "run", lambda *a, **k: pd.DataFrame(dict(source=["extra"])))
    res = HT.run(["NY", "CHA"], "t", date="2026-12-30",
                 priced=pd.DataFrame([_up(10, player="Up Ten"), _up(20, player="Up Twenty")]))
    assert res["picks"].empty
    assert list(res["cautions"].player) == ["Up Ten"] and list(res["anyway"].player) == ["Up Twenty"]
