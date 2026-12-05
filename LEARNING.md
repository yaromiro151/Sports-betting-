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

## Outside research applied (2026-12-03)
Sources: history/reviews/outside_research.md (WC2026 agents, KellyBench, Foresight Arena, DeVig-AI). Every serious public test found the market hard to beat and the best blend gives the model only ~15-20% weight.
- **No-vig anchor:** `staking.shrunk` now blends the model with the market's no-vig price (de-vigged with the other side when known, otherwise implied/1.045). Blending with DK's vigged price had been leaving the book's margin on our side on paper.
- **Weight search floor 0.25 -> 0.10:** the old "best fit 0.25" was the search floor. A full search on 233 graded picks gives 0.20 overall (NBA pregame 0.15, NBA live 0.05). The weekly review still moves at most 0.1 per week (0.40 -> 0.30 next).
- **One weight everywhere:** `python -m sportsedge stake` and staking.single/parlay now use the learned weight instead of a fixed 0.5.
- Watch: the model said 71% on average on picks that won 55% (DK implied 54%). Overconfidence is the core issue; the lower weight and the no-vig anchor both address it.
- Next: log closing prices for CLV (about 1,700 credits a month), per-sport and pregame/live weights, and reuse the consensus call's DK rows for pricing to save credits.
- **Pinnacle added (Dec 3):** the sharp book (takes syndicate money, low margin) is available for NBA props through the Odds API's EU region (~3 credits per game). `consensus.py` now reports `sharp_over` and edges versus Pinnacle alone. First NBA read: 95 DK props matched; DK again shades overs (Clingan reb, Trae Young threes, Giannis pts, Harden pts 3-5 points richer than Pinnacle's fair price), so those unders are the cheaper side. Kalshi's public market API is reachable (next); the NBA's official injury-report PDFs are blocked from this server.

## Learning coach review 2026-12-03 (written Dec 4; full write-up: history/reviews/2026-12-03.md)
- Night: logged picks 12-17 (-7.2 units); the bets actually kept went 7-10 (-3.9). The 12 picks
  dropped at the 7:05 pre-tip check would have gone 5-7 (-3.3), so dropping them helped. TNF was
  4-9 (-6.3); the four KC passing unders lost together. The Challenge had no bet; the skipped
  Kyren/Walker overs would both have lost (14 and 60 yds vs 38.5 and 62.5).
- All time: NBA 153-144 (-10.9 units), NFL 56-47 (-0.7). Challenge $450.39 (9 bets, 4-5).
- **Usage freshness (`usage.fresh_share`, in `league_factors`):** each injury boost is now scaled by
  the share of the team's last 5 games the missing players still played. On 329 boosted props
  (Nov 29 to Dec 3), output came in at 0.877 of the boosted projection (0.85-0.90 every night). It
  was 0.85 when the teammate had already sat the previous game and 1.02 for new absences. With the
  scaling, 0.967. Medium confidence: a projection with no usage layer had about the same average error.
- **CLV helper (`review.clv`, `python -m sportsedge.review clv <snapshot> <date>`).** On Dec 3, 8
  picks had a saved later price: +0.56 points toward us on average. Only 8 of 18 pregame picks could
  be measured; no later consensus snapshot was saved.
- Not changed: model weight (Monday's learn run), bet-type switches (none has 30+ new bets).

## Learning coach review 2026-12-05 (night of Dec 4; full write-up: history/reviews/2026-12-05.md)
- Night: logged picks 5-2 (+2.4 units); the bets actually kept went 4-1 (+2.6). The two unders
  dropped at 6:40pm split 1-1 (-0.1).
  - Daniels U10.5 (17) was a hot night: 8 of 10 shooting, plus 4 extra minutes after Dort hurt his
    shoulder.
  - Gafford U6.5 (11) was a minutes misread: 33 minutes vs a 23.4 average. Lawal was irrelevant.
  - The user's $20 Hawks-unders parlay lost on Daniels.
- All time: NBA 158-146 (-8.5 units), NFL 60-47 (+2.6; the CAR @ TB picks now grade, 4-0).
  Challenge $450.39 (9 bets, 4-5); no bet on Dec 3 or Dec 4.
- **Market-check test (2 nights, NBA boards):**
  - The 3 Challenge candidates it blocked all lost (about $18 saved).
  - On 64 model-edge sides it's a coin flip: blocked 21-11 vs passed 18-14 counting every side, but
    8-9 vs 14-9 counting each player once.
  - DraftKings' margin averages 3.3 points per side, so the -3 threshold blocks 57% of the board. 29
    of the 32 blocked model sides had DraftKings and Pinnacle agreeing within 2 points (no-vig).
  - Model log loss 0.712, vs 0.693 for a coin flip and 0.685 for DraftKings (249 props).
  - Kept as is. The user decides on two proposals: require Pinnacle or 3+ books before the check can
    block, and possibly a no-vig version at 30 blocked candidates.
- **Waitlist trigger clarified (RULES.md):** a questionable teammate counts only if he averages 20+
  minutes and played the team's last game.
- **CLV log started** (`history/reviews/clv_log.csv`): 10 pregame picks measured at the close; 6
  moved toward us, 1 against, 3 flat. The CLV helper now skips live rows.
- Audit: flags regular teammates who left early. New `review.market_test`. 5 new tests (25 pass).
- Not changed: stakes, caps, bet-type switches (none has 30+ new bets), model weight (Monday's
  learn run).

## Dec 5: market check requires Pinnacle or 3+ books (user approved)
- The coach proposed it from the Kyrie points drop on Dec 4 (medium-low confidence, one case). The
  user said yes.
- Effect on the Dec 5 board: it unblocks 11 thin-market sides, none of which the rules allow tonight
  (role-player overs, guard rebounds, low-volume threes, a second Coward under). So no pick changed.
- Measured going forward: blocked vs passed candidates are logged in the snapshots, and
  `review.market_test` re-runs at 30 blocked Challenge candidates.
