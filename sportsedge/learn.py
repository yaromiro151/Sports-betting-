"""Learning layer: the system reviews its own results and adjusts itself, within guardrails.

Run weekly (`python -m sportsedge learn`). It reads every graded pick (history/prop_picks.csv and
history/challenge_bets.csv) and writes history/learned.json, which the Challenge Account reads.

What it can change, and the evidence it needs:
- **Bet types on/off** (sport + stat + side): switched off after 30+ graded bets with a return
  below -8%; switched back on when the last 30 return above +3%. Small samples never move a switch.
- **How much to trust the model** (`model_weight`, the blend of model vs DraftKings' price): refit
  on graded bets that recorded a model probability, once there are 40+, by the blend that would have
  predicted results best (log loss). It moves at most 0.1 per review and stays within 0.10-0.75.
- **Stake size** (`stake_mult`): a drawdown brake for real life's bad runs. Below 85% of the
  account's peak, stakes halve; below 70%, they quarter. They return to normal at a new peak.

What it never changes: the caps (5% per bet, 20% a day), the injury re-check, the wind rule. Every
change is written to LEARNING.md with the numbers behind it, so a person can see why.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import config
from .pricing import decimal, implied_prob

PATH = config.HISTORY_DIR / "learned.json"
LOG = config.ROOT / "LEARNING.md"
DEFAULT = {"model_weight": 0.5, "disabled": [["nba", "pts", "over"], ["nba", "3pm", "over"]], "stake_mult": 1.0,
           "updated": None}
MIN_N_SWITCH, OFF_ROI, ON_ROI, MIN_N_FIT = 30, -0.08, 0.03, 40
W_MIN, W_MAX = 0.10, 0.75     # floor lowered from 0.25 (Dec 3): the old search stopped at its own floor


def load() -> dict:
    if PATH.exists():
        return {**DEFAULT, **json.loads(PATH.read_text())}
    return dict(DEFAULT)


def save(d: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(d, indent=1))


def is_disabled(sport: str, stat: str, side: str, learned: dict | None = None) -> bool:
    learned = learned or load()
    return [sport, stat, side] in learned["disabled"]


def _graded() -> pd.DataFrame:
    from . import tracker, challenge
    a = tracker.load()
    a = a[a.result.isin(["W", "L"])].assign(win=lambda d: (d.result == "W").astype(float))
    b = challenge.load()
    # fun mode (Dec 27) picks by price, not by the model: its bets say nothing about the model's weight or bet types
    b = b[b.status.isin(["won", "lost"]) & ~b.why.fillna("").astype(str).str.startswith("Fun mode")].assign(win=lambda d: (d.status == "won").astype(float))
    a = a.assign(phase=np.where(a.kind.eq("live"), "live", "pre"))
    b = b.assign(phase="pre")
    cols = ["date", "sport", "stat", "side", "phase", "price", "model_p", "win"]
    df = pd.concat([a.reindex(columns=cols), b.reindex(columns=cols)], ignore_index=True)
    df["price"] = pd.to_numeric(df.price, errors="coerce")
    df["model_p"] = pd.to_numeric(df.model_p, errors="coerce")
    df["profit"] = [(decimal(p) - 1) if w == 1 else -1.0 if pd.notna(p) else np.nan for p, w in zip(df.price, df.win)]
    return df.sort_values("date")


def _fit_weight(df: pd.DataFrame, current: float) -> tuple[float, str]:
    d = df.dropna(subset=["model_p", "price"])
    if len(d) < MIN_N_FIT:
        return current, f"kept at {current:.2f} ({len(d)} bets with a model probability; need {MIN_N_FIT})"
    imp = np.array([implied_prob(p) for p in d.price])
    best, best_ll = current, np.inf
    for w in np.arange(W_MIN, W_MAX + 0.001, 0.05):
        p = np.clip(w * d.model_p.to_numpy() + (1 - w) * imp, 0.01, 0.99)
        ll = -np.mean(d.win * np.log(p) + (1 - d.win) * np.log(1 - p))
        if ll < best_ll:
            best, best_ll = w, ll
    new = float(np.clip(best, max(current - 0.1, W_MIN), min(current + 0.1, W_MAX)))
    return round(new, 2), f"{current:.2f} -> {new:.2f} (best fit {best:.2f} on {len(d)} bets)"


def _drawdown() -> tuple[float, str]:
    from . import challenge
    c = challenge.load()
    prof = pd.to_numeric(c.profit, errors="coerce").fillna(0)
    bank = challenge.START_BANKROLL + prof.cumsum()
    if bank.empty:
        return 1.0, "no settled Challenge bets yet"
    peak, now = max(challenge.START_BANKROLL, bank.max()), bank.iloc[-1]
    ratio = now / peak
    mult = 1.0 if ratio >= 0.85 else 0.5 if ratio >= 0.70 else 0.25
    return mult, f"bankroll ${now:.0f} vs peak ${peak:.0f} ({ratio:.0%}) -> stakes x{mult}"


def review(write: bool = True) -> dict:
    learned = load()
    df = _graded()
    changes = []
    disabled = [list(x) for x in learned["disabled"]]
    # pregame and live are judged separately: live results never switch off a pregame bet type
    for (sport, stat, side, phase), g in df.dropna(subset=["profit"]).groupby(["sport", "stat", "side", "phase"]):
        key = [sport, stat, side] if phase == "pre" else [sport, stat, side, "live"]
        roi_all = g.profit.mean()
        last = g.tail(MIN_N_SWITCH)
        if key not in disabled and len(g) >= MIN_N_SWITCH and roi_all < OFF_ROI:
            disabled.append(key)
            changes.append(f"OFF {' '.join(key)}: {len(g)} bets, return {roi_all:+.0%}")
        elif key in disabled and len(last) >= MIN_N_SWITCH and last.profit.mean() > ON_ROI:
            disabled.remove(key)
            changes.append(f"ON {' '.join(key)}: last {len(last)} bets return {last.profit.mean():+.0%}")
    w, wmsg = _fit_weight(df, learned["model_weight"])
    mult, dmsg = _drawdown()
    if w != learned["model_weight"]:
        changes.append(f"model weight {wmsg}")
    if mult != learned["stake_mult"]:
        changes.append(f"drawdown brake: {dmsg}")
    out = {**learned, "model_weight": w, "disabled": disabled, "stake_mult": mult,     # keeps model_weight_nfl (Dec 27)
           "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
    summary = (df.dropna(subset=["profit"]).groupby(["sport", "stat", "side", "phase"])
               .agg(n=("win", "size"), hit=("win", "mean"), roi=("profit", "mean")).round(3))
    if write:
        save(out)
        with open(LOG, "a") as f:
            if LOG.stat().st_size == 0 if LOG.exists() else True:
                pass
            f.write(f"\n## Review {out['updated']}\n")
            f.write(f"- Graded bets: {len(df)}; model weight {wmsg}; {dmsg}\n")
            for c in changes or ["No changes: not enough new evidence."]:
                f.write(f"- {c}\n")
    return {"learned": out, "changes": changes, "weight": wmsg, "drawdown": dmsg, "summary": summary}
