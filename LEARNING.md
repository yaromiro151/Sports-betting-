# Learning log

Every weekly review of the betting system: what it changed and the numbers behind it.
Guardrails it never changes: 5% max per bet, 20% max per day, injury re-check, wind rule.

## Review 2026-11-29
- Graded bets: 130; model weight kept at 0.50 (0 bets with a model probability; need 40); no settled Challenge bets yet
- No changes: not enough new evidence.

## Review 2026-11-30
- Graded bets: 270; model weight 0.50 -> 0.40 (best fit 0.25 on 132 bets); bankroll $478 vs peak $500 (96%) -> stakes x1.0
- OFF nba reb over: 50 bets, return -10%
- model weight 0.50 -> 0.40 (best fit 0.25 on 132 bets)

## Correction 2026-11-30
- Pregame and live are now judged separately. Yesterday's "OFF nba reb over" came from 45 live bets (-3%) plus only 5 pregame bets. Live results no longer switch off pregame bet types, and 5 pregame bets is far below the 30 needed. NBA pregame rebound overs are back ON for the Challenge.

## Learning coach review 2026-12-02 (written Dec 3; nights Nov 30 to Dec 2)
- Graded: 371 picks all time (NBA 145-136, -10.0 units; NFL 52-38, +5.6). The three nights went
  47-39 (+1.1). Challenge $450.39 (9 bets, 4-5).
- Live calibration added (`live.LIVE_CAL`: ast 0.90, reb 0.95, 3pm 0.93, pts 1.00), from 1,192
  live lines graded against final box scores.
- Live minimum edge 5% -> 10% (`live.LIVE_MIN_EDGE`): the low-edge half lost 25 of 56 (-8.7
  units).
- Hot-scorer assist cut: 1/sqrt(heat) capped at 40% -> a flat 10% (`live.HOT_AST`), from 3,526
  box scores and 28 live hot cases.
- Not changed: model weight stays at 0.40 until Monday's learn run (its dry run says 0.30, best fit
  0.25 on 242 bets). No bet-type switch has 30+ new bets: pregame NBA rebound overs are 3-9 (watch).


## Market consensus started (2026-12-03)
- New `sportsedge/consensus.py`: pulls the same props from 7 US books, removes each book's margin, and compares DraftKings to the other books' fair price at the same line. Snapshots are saved to `history/consensus/` every run.
- First NFL read (207 props with 3+ books): DraftKings tracks the consensus closely (gap sd 1.1 points, mean -0.3). Its biggest outliers shade **overs on catches** by 2-4 points (Klare, Waddle, Cook, Kupp, Chase), so DK's unders there are the cheaper side.
- Use for now: a filter, not a stake driver. Skip a pick when DK's price is 3+ points worse than the other books' fair price; prefer picks where DK is cheaper. After ~2 weeks of snapshots, the learning coach tests whether anchoring the model to the no-vig consensus (instead of DK's own price) predicts results better.
