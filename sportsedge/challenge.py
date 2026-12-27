"""Challenge Account: a separate $500 bankroll grown with disciplined bets ("Grow it" style).

Kept apart from every other pick: its own ledger (history/challenge_bets.csv) and its own
dashboard. The user places exactly the bets listed here, at the stakes listed here.

How it bets (CHALLENGE.md has the full playbook):
- Only bet types the track record shows are winning: NFL player props (volume and yards), NBA
  rebounds and assists overs, and NFL unders whose hit rates agree. No NBA points or threes overs,
  no long-shot parlays, no anytime TDs.
- A bet needs a positive edge after shrinking the model halfway to the market price.
- Stake: quarter-Kelly on that shrunk probability, kept between 2% and 5% of the current bankroll.
- At most 6 bets a day and at most 20% of the bankroll at risk on one day.
"""
from __future__ import annotations

import json
from datetime import date as _date

import numpy as np
import pandas as pd

from . import config
from .pricing import decimal, implied_prob
from .props import _norm
from .staking import kelly_fraction, model_weight, shrunk

START_BANKROLL = 500.0
START_DATE = "2026-11-29"
PATH = config.HISTORY_DIR / "challenge_bets.csv"
COLS = ["id", "date", "sport", "game", "player", "stat", "side", "line", "price", "stake", "model_p",
        "why", "status", "final", "profit"]
MIN_F, MAX_F, DAY_CAP, MAX_BETS, MAX_UNDERS = 0.02, 0.05, 0.20, 6, 3
STAT_WORDS = {"pts": "pts", "reb": "reb", "ast": "ast", "3pm": "threes", "rec": "catches", "rec_yds": "rec yds",
              "rush_yds": "rush yds", "pass_yds": "pass yds", "pass_cmp": "completions", "pass_att": "pass attempts",
              "rush_att": "carries", "pass_tds": "pass TDs", "pass_int": "INTs"}


def load() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame(columns=COLS)
    return pd.read_csv(PATH, dtype={"id": str})


def save(df: pd.DataFrame) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    df[COLS].to_csv(PATH, index=False)


def bankroll(df: pd.DataFrame | None = None) -> float:
    df = load() if df is None else df
    return round(START_BANKROLL + pd.to_numeric(df.profit, errors="coerce").fillna(0).sum(), 2)


def pick_text(r) -> str:
    if r["side"] == "over":
        return f"{r['player']} {int(np.floor(float(r['line'])) + 1)}+ {STAT_WORDS.get(r['stat'], r['stat'])}"
    return f"{r['player']} under {r['line']} {STAT_WORDS.get(r['stat'], r['stat'])}"


def _stake(model_p: float, price: float, bank: float, other: float | None = None, sport: str | None = None) -> float:
    from .learn import load as learned
    L = learned()
    p = shrunk(model_p, price, model_weight(sport, learned=L), other)
    if p - implied_prob(price) < 0.015:
        return 0.0
    f = float(np.clip(0.25 * kelly_fraction(p, price), MIN_F, MAX_F)) * L["stake_mult"]   # drawdown brake
    return float(round(f * bank))


def candidates(nba: pd.DataFrame | None, nfl: pd.DataFrame | None, windy_homes: set | None = None) -> pd.DataFrame:
    rows = []
    if nba is not None and not nba.empty:
        n = nba[nba.rule_ok & nba.stat.isin(["reb", "ast"]) & (nba.edge_over >= 0.04) & (nba.hit_l10 >= 0.6)
                & nba.over.between(-200, 150)]
        for r in n.itertuples(index=False):
            rows.append(dict(sport="nba", game=r.matchup, player=r.player, stat=r.stat, side="over", line=r.line,
                             price=r.over, other=r.under, model_p=r.model_over,
                             why=f"Model {r.model_over:.0%} vs DK {implied_prob(r.over):.0%}; hit {r.hit_l10:.0%} of last 10"
                                 + (f"; usage +{(r.usage - 1):.0%} from injuries" if getattr(r, "usage", 1) > 1.02 else "")))
    if nfl is not None and not nfl.empty:
        keep = ["rec", "rec_yds", "rush_yds", "rush_att", "pass_cmp", "pass_att", "pass_yds"]
        o = nfl[nfl.rule_ok & nfl.stat.isin(keep) & nfl.edge_over.between(0.04, 0.15) & (nfl.hit_season >= 0.6)
                & nfl.over.between(-200, 150)]
        for r in o.itertuples(index=False):
            # Dec 14: rain/wind at the home stadium = no passing or receiving overs (RULES NFL 2). Preflight BLOCKs
            # these, but select() logged them first (Lawrence O225.5 pass yds in a JAX thunderstorm).
            if (r.stat.startswith("pass") or r.stat.startswith("rec")) and windy_homes \
                    and r.game.split(" @ ")[-1] in windy_homes:
                continue
            rows.append(dict(sport="nfl", game=r.game, player=r.player, stat=r.stat, side="over", line=r.line,
                             price=r.over, other=r.under, model_p=r.model_over,
                             why=f"Model {r.model_over:.0%} vs DK {implied_prob(r.over):.0%}; hit {r.hit_season:.0%} this season"))
        u = nfl[nfl.stat.isin(keep) & (nfl.edge_under >= 0.06) & (nfl.hit_season <= 0.4) & (nfl.hit_l3 <= 0.34)
                & nfl.under.between(-200, 150) & ~nfl.note.fillna("").str.contains("low volume|QUESTIONABLE|QB change")]
        for r in u.itertuples(index=False):
            # wind and rain push teams to run: no rushing unders in those games
            if r.stat in ("rush_att", "rush_yds") and windy_homes and r.game.split(" @ ")[-1] in windy_homes:
                continue
            rows.append(dict(sport="nfl", game=r.game, player=r.player, stat=r.stat, side="under", line=r.line,
                             price=r.under, other=r.over, model_p=1 - r.model_over,
                             why=f"Under: model {1 - r.model_over:.0%}; over in only {r.hit_season:.0%} of games"))
    c = pd.DataFrame(rows)
    if c.empty:
        return c
    from .learn import load as learned, is_disabled
    L = learned()
    c = c[[not is_disabled(sp, st, sd, L) for sp, st, sd in zip(c.sport, c.stat, c.side)]]
    if c.empty:
        return c
    c["p_shrunk"] = [shrunk(m, p, model_weight(sp, learned=L), o) for m, p, o, sp in zip(c.model_p, c.price, c.other, c.sport)]
    c["edge"] = c.p_shrunk - [implied_prob(p) for p in c.price]
    return c.sort_values("edge", ascending=False)


# MISTAKES #60 (Dec 14): the Monday weekly learn ran at 19:30Z, 2.5 hours after the 11:47 run had picked the Challenge
# bet with last week's settings. The learn moved the model weight 0.30 -> 0.20 and turned NBA pregame points unders off.
# At 0.20 the Challenge's Carter O7.5 reb (-136) has a shrunk edge of 0.0%, under the 1.5% bar: it would not have been
# picked ($9, lost). The weekly learn has to run first.
LEARN_MAX_AGE_DAYS = 7


def learn_stale(day: str, learned: dict | None = None) -> str | None:
    """A reason to wait when this week's learn hasn't run (learned.json last updated 7+ days before `day`)."""
    if learned is None:
        from .learn import load as _load
        learned = _load()
    up = learned.get("updated")
    if not up:
        return "no weekly learn on record: run `python -m sportsedge learn` before picking"
    age = (_date.fromisoformat(day) - _date.fromisoformat(str(up)[:10])).days
    if age >= LEARN_MAX_AGE_DAYS:
        return (f"the weekly learn last ran {up} ({age} days before {day}): run `python -m sportsedge learn` first; it "
                "sets the model weight and the bet-type switches `select` uses (MISTAKES #60)")
    return None


def select(day: str, nba: pd.DataFrame | None = None, nfl: pd.DataFrame | None = None,
           windy_homes: set | None = None) -> pd.DataFrame:
    """Pick today's bets (one per player), size them, log them. Returns the new rows. Refuses to pick when this
    week's learn hasn't run (MISTAKES #60)."""
    df = load()
    if (df.date == day).any():
        return df[df.date == day]
    from . import funmode
    if day >= funmode.START:
        raise RuntimeError("the Challenge Account is in fun mode since Dec 27: use `python -m sportsedge.funmode`")
    stale = learn_stale(day)
    if stale:
        raise RuntimeError(stale)
    bank = bankroll(df)
    c = candidates(nba, nfl, windy_homes)
    picks, used, games, risk, unders = [], set(), set(), 0.0, 0
    for r in c.to_dict("records"):
        # spread the risk: one bet per player and per game, and at most 3 unders a day
        if len(picks) >= MAX_BETS or _norm(r["player"]) in used or r["game"] in games:
            continue
        if r["side"] == "under" and unders >= MAX_UNDERS:
            continue
        stake = _stake(r["model_p"], r["price"], bank, r.get("other"), r.get("sport"))
        if stake <= 0 or risk + stake > DAY_CAP * bank:
            continue
        used.add(_norm(r["player"]))
        games.add(r["game"])
        unders += r["side"] == "under"
        risk += stake
        picks.append({**r, "date": day, "stake": stake, "status": "pending"})
    new = pd.DataFrame(picks).reindex(columns=COLS)
    if not new.empty:
        new["id"] = [f"{day}-{i + 1}" for i in range(len(new))]
        new["status"] = "pending"
    save(pd.concat([df, new], ignore_index=True))
    return new


def grade() -> pd.DataFrame:
    from .tracker import _nba_finals, _nfl_finals
    df = load()
    for col in ("status",):
        df[col] = df[col].astype(object)
    df["final"] = pd.to_numeric(df.final, errors="coerce")
    df["profit"] = pd.to_numeric(df.profit, errors="coerce")
    from .tracker import final_games
    cache, done = {}, {}
    for i, r in df[df.status == "pending"].iterrows():
        k = (r.sport, r.date)
        if k not in done:
            done[k] = final_games(r.sport, r.date)
        if r.game not in done[k]:
            continue                                   # game not finished: never void it early
        if k not in cache:
            try:
                cache[k] = _nba_finals(r.date) if r.sport == "nba" else _nfl_finals(r.date)
            except Exception:
                cache[k] = {}
        finals = cache[k]
        if not finals:
            continue
        v = finals.get((_norm(r.player), r.stat))
        if v is None or (isinstance(v, float) and np.isnan(v)):
            df.loc[i, ["status", "profit"]] = ["void", 0.0]
            continue
        line, stake = float(r.line), float(r.stake)
        won = v > line if r.side == "over" else v < line
        if v == line:
            df.loc[i, ["status", "final", "profit"]] = ["push", v, 0.0]
        else:
            df.loc[i, ["status", "final", "profit"]] = ["won" if won else "lost", v,
                                                         round(stake * (decimal(float(r.price)) - 1), 2) if won else -stake]
    save(df)
    return df


def dashboard_docs() -> dict:
    """Store documents for the Challenge Account dashboard: one per bet and one per day."""
    df = load()
    bets = {}
    for r in df.to_dict("records"):
        bets[f"data/challenge/bets/{r['id']}"] = {
            "date": r["date"], "sport": r["sport"].upper(), "game": r["game"], "pick": pick_text(r),
            "price": int(r["price"]), "stake": float(r["stake"]),
            "status": r["status"], "profit": None if pd.isna(r["profit"]) else float(r["profit"]),
            "why": r["why"]}
    days = {}
    bank = START_BANKROLL
    days[f"data/challenge/days/{START_DATE}-start"] = {"date": START_DATE, "bankroll": bank, "label": "Start"}
    for d, g in df.sort_values("date").groupby("date"):
        settled = g[g.status.isin(["won", "lost", "push", "void"])]
        if settled.empty or len(settled) < len(g):
            continue
        bank = round(bank + pd.to_numeric(g.profit, errors="coerce").fillna(0).sum(), 2)
        days[f"data/challenge/days/{d}"] = {"date": d, "bankroll": bank, "label": d}
    return {"bets": bets, "days": days}


if __name__ == "__main__":
    print(json.dumps(dashboard_docs(), indent=1))
