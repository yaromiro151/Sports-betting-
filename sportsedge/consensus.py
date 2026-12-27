"""Market consensus: is DraftKings out of line with the other sportsbooks?

For each player prop it pulls the same market from several US books, removes each book's margin
(de-vig: over share of the two implied probabilities at the same line), and averages the other
books' fair over-probability at DraftKings' exact line. That consensus is the market's best guess;
when DraftKings' price is meaningfully off it, that gap is an edge that does not depend on our model.

    python -m sportsedge.consensus nba        # today's NBA board vs the consensus (writes history/consensus/)
    python -m sportsedge.consensus nfl

Cost: per game, one US request (all US books share it) plus one EU request for Pinnacle, the sharp book.
Every snapshot is saved so the gap can later be tested against results before it drives stakes.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

from . import config
from .pricing import implied_prob
from .sources import oddsapi, oddsapi_nfl

BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "espnbet", "betrivers", "fanatics"]
SHARP = "pinnacle"      # takes sharp/syndicate money at low margins: its price is the best public read of them
SPORTS = {
    "nba": ("basketball_nba", oddsapi.MARKETS, oddsapi.TEAM_ABBR),
    "nfl": ("americanfootball_nfl", oddsapi_nfl.MARKETS, None),
}
OUT = config.HISTORY_DIR / "consensus"
RAW = config.HISTORY_DIR / "books"


def _fetch(sport: str, event_ids: list[str] | None = None) -> tuple[pd.DataFrame, int | None]:
    key, markets, abbr = SPORTS[sport]
    base = f"https://api.the-odds-api.com/v4/sports/{key}"
    evs = requests.get(f"{base}/events", params={"apiKey": oddsapi._key()}, timeout=30).json()
    if event_ids:
        evs = [e for e in evs if e["id"] in event_ids]
    rows, remaining = [], None
    name = (lambda t: abbr.get(t, t)) if abbr else (lambda t: t)
    for e in evs:
        # one call for all 8 books: up to 10 named books bill as one region (Dec 27: 4 credits a game, was 8)
        r = requests.get(f"{base}/events/{e['id']}/odds", timeout=30, params=dict(
            apiKey=oddsapi._key(), bookmakers=",".join(BOOKS + [SHARP]), markets=",".join(markets), oddsFormat="american"))
        if r.status_code != 200:
            continue
        remaining = r.headers.get("x-requests-remaining", remaining)
        books = r.json().get("bookmakers", [])
        for b in books:
            for m in b["markets"]:
                if m["key"] not in markets:
                    continue
                sides = {}
                for o in m["outcomes"]:
                    sides.setdefault((o["description"], o.get("point")), {})[o["name"]] = o["price"]
                for (player, point), p in sides.items():
                    rows.append(dict(event_id=e["id"], game=f"{name(e['away_team'])} @ {name(e['home_team'])}",
                                     commence=e["commence_time"], book=b["key"], player=player,
                                     stat=markets[m["key"]], line=point, over=p.get("Over"), under=p.get("Under")))
    return pd.DataFrame(rows), (int(remaining) if remaining is not None else None)


def fair_over(over: float, under: float) -> float:
    if pd.isna(over) or pd.isna(under):
        return np.nan
    io, iu = implied_prob(over), implied_prob(under)
    return io / (io + iu)


def compare(df: pd.DataFrame, target: str = "draftkings") -> pd.DataFrame:
    """One row per DraftKings prop: consensus fair over-probability from the other books at the same line."""
    if df.empty:
        return df
    df = df.assign(fair=[fair_over(o, u) for o, u in zip(df.over, df.under)])
    dk = df[df.book == target]
    sharp = (df[(df.book == SHARP) & df.fair.notna()][["player", "stat", "line", "fair"]]
             .rename(columns={"fair": "sharp_over"}).drop_duplicates(["player", "stat", "line"]))
    others = df[(df.book != target) & (df.book != SHARP) & df.fair.notna()]
    cons = (others.groupby(["player", "stat", "line"])
            .agg(n_books=("book", "nunique"), cons_over=("fair", "mean"), cons_sd=("fair", "std"))
            .reset_index())
    # books that hang a different line tell us which way the market leans even without a price match
    alt = (others.groupby(["player", "stat"]).line.median().rename("cons_line").reset_index())
    out = (dk.merge(cons, on=["player", "stat", "line"], how="left").merge(alt, on=["player", "stat"], how="left")
           .merge(sharp, on=["player", "stat", "line"], how="left"))
    out["dk_fair_over"] = [fair_over(o, u) for o, u in zip(out.over, out.under)]
    out["edge_over"] = out.cons_over - [implied_prob(p) if pd.notna(p) else np.nan for p in out.over]
    out["edge_under"] = (1 - out.cons_over) - [implied_prob(p) if pd.notna(p) else np.nan for p in out.under]
    out["line_gap"] = out.cons_line - out.line          # + means other books hang a higher line
    # versus the sharp book alone: the cleanest "what do the syndicates think" signal
    out["sharp_edge_over"] = out.sharp_over - [implied_prob(p) if pd.notna(p) else np.nan for p in out.over]
    out["sharp_edge_under"] = (1 - out.sharp_over) - [implied_prob(p) if pd.notna(p) else np.nan for p in out.under]
    return out.drop(columns=["book"])


# The market check: skip a bet when DraftKings' price is 3+ points worse than the market's fair price.
# It may only block when the market read is solid: Pinnacle prices the prop, or 3+ other books do
# (user decision, Dec 5: Kyrie U22.5 was dropped Dec 4 on one book's quote and would have won).
MKT_BLOCK, MIN_BOOKS = -0.03, 3


def add_market(board: pd.DataFrame, cons: pd.DataFrame) -> pd.DataFrame:
    """Merge the consensus into a priced board and add the market check for each side.

    mkt_o / mkt_u: market fair probability (Pinnacle when it prices the prop, else the other books'
    average) minus DraftKings' implied probability, per side. mkt_solid: Pinnacle or 3+ books.
    mkt_ok_o / mkt_ok_u: False only when the read is solid and DraftKings is 3+ points worse.
    """
    keep = ["player", "stat", "line", "cons_over", "sharp_over", "n_books"]
    n = board.drop(columns=[c for c in keep[3:] if c in board.columns]).merge(
        cons[keep], on=["player", "stat", "line"], how="left")
    fair = n.sharp_over.where(n.sharp_over.notna(), n.cons_over)
    imp = lambda col: np.array([implied_prob(p) if pd.notna(p) else np.nan for p in n[col]], dtype=float)
    n["mkt_o"] = fair - imp("over")
    n["mkt_u"] = (1 - fair) - imp("under")
    n["mkt_solid"] = n.sharp_over.notna() | (n.n_books.fillna(0) >= MIN_BOOKS)
    for side in ("o", "u"):
        gap = n[f"mkt_{side}"]
        n[f"mkt_ok_{side}"] = ~n.mkt_solid | gap.isna() | (gap > MKT_BLOCK)
    return n


def snapshot(sport: str) -> tuple[pd.DataFrame, int | None]:
    raw, credits = _fetch(sport)
    out = compare(raw)
    if not out.empty:
        OUT.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M")
        out.assign(snapshot=stamp).to_csv(OUT / f"{sport}_{stamp}.csv", index=False)
        # every book's own price (Dec 27): shows which book moves first, and what DK had before the news (newslag)
        RAW.mkdir(parents=True, exist_ok=True)
        raw.assign(ts=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")).to_csv(
            RAW / f"{sport}_{stamp}.csv.gz", index=False)
    return out, credits


if __name__ == "__main__":
    sport = sys.argv[1] if len(sys.argv) > 1 else "nba"
    out, credits = snapshot(sport)
    pd.set_option("display.width", 200)
    if out.empty:
        print("No props on the board.")
    else:
        best = out[(out.n_books >= 3)].assign(best=lambda d: d[["edge_over", "edge_under"]].max(axis=1))
        print(best.sort_values("best", ascending=False).head(25)[
            ["game", "player", "stat", "line", "over", "under", "n_books", "cons_over", "sharp_over", "edge_over",
             "edge_under", "sharp_edge_over", "sharp_edge_under"]].round(3).to_string(index=False))
    print("credits left:", credits)
