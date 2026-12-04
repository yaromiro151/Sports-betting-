"""The user's own DraftKings bets (history/dk_bets.csv) vs the Challenge Account.

One row per leg; a bet is identified by (date, bet_id). Result W / L / V (void) / blank (pending).
Challenge bets placed on DraftKings are tagged "(Challenge)" in bet_type and counted only in the
Challenge column, so nothing is counted twice.

    python -m sportsedge.mybets      # prints the comparison and writes MYBETS.md
"""
from __future__ import annotations

import pandas as pd

from . import config, challenge

PATH = config.HISTORY_DIR / "dk_bets.csv"
REPORT = config.ROOT / "MYBETS.md"


def bets() -> pd.DataFrame:
    d = pd.read_csv(PATH)
    b = (d.groupby(["date", "bet_id"], sort=False)
         .agg(bet_type=("bet_type", "first"), game=("game", "first"), odds=("odds", "first"),
              wager=("wager", "first"), result=("result", "first"), paid=("paid", "first"),
              legs=("player", "count"), what=("prop", lambda s: "; ".join(map(str, s))),
              player=("player", lambda s: "; ".join(map(str, s))))
         .reset_index())
    b["challenge"] = b.bet_type.astype(str).str.contains("Challenge")
    b["kind"] = b.bet_type.astype(str).str.extract(r"(single|SGP|parlay)", expand=False).fillna("other")
    settled = b.result.isin(["W", "L", "V"])
    b["net"] = (pd.to_numeric(b.paid, errors="coerce").fillna(0) - b.wager).where(settled)
    b.loc[b.result.eq("V"), "net"] = 0.0
    return b


def summary(b: pd.DataFrame | None = None) -> dict:
    b = bets() if b is None else b
    mine = b[~b.challenge]
    s = mine[mine.result.isin(["W", "L"])]
    by_kind = (s.groupby(s.kind.where(s.kind.eq("single"), "parlay/SGP"))
               .agg(bets=("net", "size"), won=("result", lambda r: (r == "W").sum()),
                    staked=("wager", "sum"), net=("net", "sum")))
    by_kind["roi"] = (by_kind.net / by_kind.staked).round(3)
    by_day = (mine[mine.result.isin(["W", "L", "V"])].groupby("date")
              .agg(bets=("net", "size"), staked=("wager", "sum"), net=("net", "sum")))
    c = challenge.load()
    cs = c[c.status.isin(["won", "lost"])]
    ch = dict(bets=len(cs), won=int((cs.status == "won").sum()), staked=float(cs.stake.sum()),
              net=round(float(pd.to_numeric(cs.profit).sum()), 2), bankroll=challenge.bankroll())
    pending = mine[~mine.result.isin(["W", "L", "V"])]
    return dict(by_kind=by_kind, by_day=by_day, challenge=ch, pending=pending,
                mine=dict(bets=len(s), won=int((s.result == "W").sum()), staked=float(s.wager.sum()),
                          net=round(float(s.net.sum()), 2)))


def _md(df: pd.DataFrame) -> str:
    cols = [df.index.name or ""] + list(df.columns)
    rows = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for i, r in df.iterrows():
        rows.append("| " + " | ".join([str(i)] + [f"{v:g}" if isinstance(v, float) else str(v) for v in r]) + " |")
    return "\n".join(rows)


def write_report() -> str:
    s = summary()
    m, ch = s["mine"], s["challenge"]
    roi = lambda net, st: f"{net / st:+.0%}" if st else "n/a"
    lines = ["# Your bets vs the Challenge Account", "",
             "| | Bets | Won | Staked | Net | Return |", "|---|---|---|---|---|---|",
             f"| **Your bets** | {m['bets']} | {m['won']} | ${m['staked']:.0f} | ${m['net']:+.2f} | {roi(m['net'], m['staked'])} |",
             f"| **Challenge** | {ch['bets']} | {ch['won']} | ${ch['staked']:.0f} | ${ch['net']:+.2f} | {roi(ch['net'], ch['staked'])} |",
             "", f"Challenge bankroll: ${ch['bankroll']:.2f} (started $500).", "",
             "## Your bets by type", "", _md(s["by_kind"]), "",
             "## Your bets by day", "", _md(s["by_day"]), ""]
    if not s["pending"].empty:
        lines += ["## Still open", ""] + [f"- {r.date} {r.bet_type} ${r.wager:g} at {r.odds:+g}: {r.what}"
                                          for r in s["pending"].itertuples()] + [""]
    text = "\n".join(lines)
    REPORT.write_text(text)
    return text


if __name__ == "__main__":
    print(write_report())
