"""Floors and ceilings (Dec 30 variability study)."""
import pandas as pd

from sportsedge import ranges as R


def test_the_center_gives_back_dks_own_price():
    for stat, line, o, u in (("pts", 24.5, -115, -105), ("reb", 7.5, 120, -150), ("ast", 5.5, -140, 110), ("3pm", 2.5, 105, -135)):
        m = R.center(line, o, u, stat)
        po, pu = R.implied_prob(o), R.implied_prob(u)
        assert abs(R.chance(m, stat, int(line) + 1) - po / (po + pu)) < 0.003


def test_floor_and_ceiling_bracket_the_line_and_mean_what_they_say():
    for stat, line in (("pts", 24.5), ("reb", 7.5), ("ast", 5.5), ("3pm", 2.5)):
        r = R.player_range(line, -110, -110, stat)
        m = R.center(line, -110, -110, stat)
        assert r["floor"] < line < r["ceiling"]
        assert r["floor_p"] >= 0.80 > R.chance(m, stat, r["floor"] + 1)
        assert r["ceiling_p"] <= 0.20 < R.chance(m, stat, r["ceiling"] - 1)


def test_a_low_line_has_no_floor():
    assert R.player_range(0.5, 130, -170, "3pm")["floor"] == 0


def test_newest_board_prefers_the_latest_pretip(tmp_path, monkeypatch):
    monkeypatch.setattr(R.config, "DATA_DIR", tmp_path)
    assert R.newest_board("2026-12-30") is None
    for n in ("", "-pretip", "-pretip2"):
        (tmp_path / f"props_2026-12-30{n}.csv").write_text("x")
        assert R.newest_board("2026-12-30").stem == f"props_2026-12-30{n}"


def test_table_skips_one_sided_lines():
    b = pd.DataFrame([dict(commence="t", away="A", home="B", player="P", stat="pts", line=20.5, over=-110, under=-110),
                      dict(commence="t", away="A", home="B", player="Q", stat="pts", line=20.5, over=-110, under=None)])
    assert list(R.table(b).player) == ["P"]
