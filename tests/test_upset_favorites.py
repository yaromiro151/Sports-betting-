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


def test_small_favorite_flagged_when_model_takes_the_dog():
    # Rule 9 has no minimum favorite size. Dec 10: DK DAL -1.5, model POR by 3.6 (5.1 closer) -> DAL
    assert upset_favorites(_rows(("POR @ DAL", 3.6, -1.5))) == {"DAL"}


def test_agreeing_model_and_small_gaps_not_flagged():
    rows = _rows(("HOU @ LAC", 9.9, 9.5),    # model agrees
                 ("NY @ CHA", 6.4, 4.5),     # model even bigger on fav
                 ("OKC @ PHX", 0.5, 3.5),    # dog only 3.0 closer
                 ("A @ B", 5.0, 0.0))        # pick'em: no favorite
    assert upset_favorites(rows) == set()


def test_dec10_slates():
    nba = _rows(("NY @ CHA", 6.4, 4.5), ("CHI @ ORL", -5.9, -8.5), ("IND @ WSH", 3.6, 4.5), ("DET @ PHI", 1.1, -4.5),
                ("NO @ BKN", -1.6, -1.5), ("CLE @ MIA", -3.2, -1.5), ("TOR @ MIL", 5.6, 6.5), ("POR @ DAL", 3.6, -1.5),
                ("OKC @ PHX", 0.5, 3.5), ("DEN @ GS", -0.4, 1.5), ("UTAH @ LAL", -7.4, -6.5), ("MIN @ SAC", 14.7, 9.5),
                ("HOU @ LAC", 9.9, 9.5), ("SA @ BOS", 1.8, 2.5))
    assert upset_favorites(nba) == {"PHI", "DAL"}
    # NFL rule 3, TNF: DK MIN -4.5, model NE by 0.8
    assert upset_favorites(_rows(("MIN @ NE", -0.8, 4.5))) == {"MIN"}


def test_missing_spread_skipped():
    assert upset_favorites(_rows(("A @ B", 1.0, float("nan")), ("C @ D", -3.0, -3.5))) == set()


def test_no_spreads_at_all_raise_instead_of_silently_empty():
    with pytest.raises(ValueError):
        upset_favorites(_rows(("A @ B", 1.0, float("nan")), ("C @ D", float("nan"), -3.5)))


def test_wrong_columns_raise_instead_of_silently_empty():
    with pytest.raises(KeyError):
        upset_favorites(pd.DataFrame([dict(matchup="A @ B", spread_home=-6)]))
