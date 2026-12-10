import pandas as pd
import pytest

from sportsedge.card import upset_favorites


def _rows(*games):
    return pd.DataFrame([dict(matchup=m, model_spread=ms, dk_spread=ds) for m, ms, ds in games])


def test_home_favorite_flagged_when_model_is_much_closer():
    # Dec 10: DK PHI -4.5, model DET by 1.1 -> PHI is the upset favorite
    assert upset_favorites(_rows(("DET @ PHI", 1.1, -4.5))) == {"PHI"}


def test_away_favorite_flagged():
    assert upset_favorites(_rows(("MIN @ SAC", 4.0, 9.5))) == {"MIN"}


def test_small_favorites_and_agreeing_model_not_flagged():
    rows = _rows(("POR @ DAL", 3.6, -1.5),   # DK fav only 1.5
                 ("HOU @ LAC", 9.9, 9.5),    # model agrees
                 ("NY @ CHA", 6.4, 4.5))     # model even bigger on fav
    assert upset_favorites(rows) == set()


def test_missing_spread_skipped():
    assert upset_favorites(_rows(("A @ B", 1.0, float("nan")))) == set()


def test_wrong_columns_raise_instead_of_silently_empty():
    with pytest.raises(KeyError):
        upset_favorites(pd.DataFrame([dict(matchup="A @ B", spread_home=-6)]))
