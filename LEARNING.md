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

## Learning coach review 2026-12-06 (night of Dec 5; full write-up: history/reviews/2026-12-06.md)
- Night: placed bets 4-6 (-1.81 units). The 11:47 unders went 2-4 (-2.16) and live went 2-2 (+0.35).
  The three POR unders dropped at 7:10 (Holiday ruled out) would have gone 2-1 (+0.64).
- **Variance vs error:**
  - All six placed unders moved toward us or stayed flat by tip. Same line, +1.7 points vig-inclusive;
    about fair (-0.3) against the no-vig close.
  - At closing prices they were worth 3.1 wins; 2-4 happens about 1 night in 3.
  - The model claimed 69% (4.15 wins). Overconfidence, not bad picks, is the error. Monday's scheduled
    weight step (0.40 -> 0.30) addresses it.
- **One model error: Kris Murray U7.5 (9).** He has started since Nov 23 (8.0 points a game), but
  the 60/40 season blend priced him on a 3.8 average that includes 13 bench games, so the 26% edge
  was fake.
  - Pregame unders with the line 1.4x+ the season average are 8-10, vs 29-19 for the rest.
  - The league-wide test is mixed. Watch list, not a rule.
- **Waitlist drops to date:** 8 picks, 4-4; dropping saved 0.62 units net (Dec 5 cost 0.64).
  - At 7:10 the written market check would have kept Morant assists and Avdija (both won) and
    blocked Morant points (lost).
- **Star unders:** 11-3; 7-3 with a spread of 5.5 or less; 6-2 in the four Cup knockout games. No
  sign they underperform in close games.
  - Regulars played 1.036x their usual minutes in the knockout games (43 player-games). Non-star
    unders there went 2-5.
- **Market check, re-run under the approved rule (Pinnacle or 3+ books):**
  - It blocks 45% of sides.
  - Blocked model-edge sides 24-10 vs passed 32-32 (one per player: 13-6 vs 19-23), nearly all
    unders.
  - The 11 sides it unblocked on Dec 5 all failed other rules. The user decides at about 60 blocked
    unders.
- **Live:**
  - 2 post-calibration games (78 lines): points 1.04, rebounds 1.01, assists 0.81, threes 0.89,
    minutes 1.07. No re-fit until 300+ lines.
  - Saved snapshots (262 sides at 10%+): role-player overs with `rule10 = False` 71-61, starters'
    points overs 33-35, rebound overs needing 2+ 33-23 (in-sample).
  - Logged live overs: starters 47-46 (-7.4), role players 38-29 (+6.5).
- **Code (measurement only):**
  - `review.market_test`: `blocked` needs a solid read; the old flag is kept as `blocked_any`.
  - The audit records `line_vs_avg` and summarizes unders at 1.4x+.
  - New `tests/test_review_dec6.py`, including "Paul Reed Jr" grading against ESPN's "Paul Reed".
    33 tests pass.
- Not changed: RULES.md, stakes, caps, bet-type switches, the market check (user decision).

## Dec 6: live rebound overs needing 2+ turned back on (user approved, trial)
- Evidence (coach, Dec 6 review): calibrated live snapshots, 2+-needed rebound overs at 10%+ edge went 33-23
  (+8.3 units). That is in-sample for the calibration, and logged bets were 25-23 (low-medium confidence).
- Rule: allowed when the calibrated probability clears LIVE_MIN_EDGE (10%). Re-judge at 30 logged bets, and
  switch off if they hit under 50%. Pregame rebound overs stay off.
- Not changed: the market check on unders (proposal 1). The user chose to wait; re-test at ~60 blocked unders.

## 2026-12-06: Olave priced on the wrong QB
- Chris Olave O5.5 catches went out (Challenge $9, user single, parlay leg) on history built entirely with Tyler Shough. Shough was inactive and Spencer Rattler started. The user caught it.
- DK's 5.5 at -105 already priced in Rattler, and 4 books agreed, so the real edge was about zero, not 11%.
- Fix: nflprops.price flags "QB change" when a team's last starter is Out, Doubtful or on IR, and blocks that team's passing and receiving props. The Challenge under filter skips them too. 2 new tests.
- Also: I wrongly paired Joe Milton with ARI. He is PHI's QB, so McBride (ARI) never conflicted with the Milton under. Check team membership from data, not memory.

## 2026-12-06: Pick auditor and preflight gate (user request)
- New `sportsedge/preflight.py`: coded checks built from every past mistake.
  - BLOCK: QB change, wrong team, player out, weather, role change (minutes ±25%), line vs season >35%, model vs line >35%, market check, over not rule-ok, raw over edge ≥15%.
  - WAIT: questionable player or teammate.
  - WARN: big under edge, short history, fresh absence, stacks.
- 7 new tests.
- New `MISTAKES.md` (9 entries plus a manual checklist) and a `pick-auditor` agent. The learning coach now logs process mistakes there.
- First run caught Sensabaugh U15.5 (minutes 20 → 29 over the last 3 games). It was dropped before tip.

## Learning coach review 2026-12-07 (night of Dec 6; full write-up: history/reviews/2026-12-07.md)
- **Night:** placed 7-9 (-2.58 units): NBA 5-5, NFL 2-4.
  - Both drops would have lost (Sensabaugh by preflight BLOCK, Brunson at the waitlist check).
  - Challenge 1-2 (-$6.09), now $444.30.
- **All time:** NBA 169-160 (-12.0 units), NFL 62-51 (+0.4).
- **Losses:** 7 fair-price losses (3 by one), 1 news (Ingram; McDaniels ruled out after we placed), 2 process
  (Olave #4, Gillespie #12).
- **Under confidence:**
  - 81 graded pregame unders went 41-40. The model said 73%; the price said 52% no-vig.
  - The best weight on the model for unders is 0.0 (overs 0.8 on 55; live overs 0.05 on 148).
  - Edge size doesn't predict wins: 10-15% went 11-14, 15-20% went 12-9, 20%+ went 18-16.
  - Proposed (user decision): minimum stakes on unders.
- **Late line moves (1,229 board props, 9 slates):**
  - When the line rose 1+ by tip, the morning under won 41% vs 47% priced; at the new line it won 50% vs 53% fair.
  - Proposed for the waitlist: drop a held under after a 1+ move against it. Medium-low; judge at 20.
- **Opponent fresh absence:** no scoring lift league-wide (0.98x on 469 player-games). No blanket check; watch list.
- **Proposals A and B:**
  - A: in 148 QB-change games, receivers caught 0.90x the model mean vs 0.91x without; "held across 3+ QBs"
    was 0.89x (10 cases).
  - B: in 2025 rain games, first-half yards per pass predicted nothing after the break (r = 0.01, 28 team-games);
    PIT's second half on Dec 6 came in at 0.5x.
  - Recommended no on both.
- **Code:**
  - Tracker: NBA "WSH" was being renamed "WAS", which left Brunson ungraded.
  - `nfllive.qb_change_live` marks QB-change rows stale (MISTAKES #11).
  - Preflight: WARNs for a new starter's under and for a regular starter missing from the DK board (#12);
    "ruled out" comments count as Out; past-date runs use earlier games only and write `-rerun.csv`.
  - 57 tests pass.
- **Not changed:** stakes, caps, bet-type switches, the weather rule. Monday's learn run (weight 0.40 → 0.30) is due.

## Review 2026-12-07
- Graded bets: 454; model weight 0.40 -> 0.30 (best fit 0.10 on 316 bets); bankroll $444 vs peak $500 (89%) -> stakes x1.0
- model weight 0.40 -> 0.30 (best fit 0.10 on 316 bets)

## 2026-12-07: Applied from the coach's Dec 6 review
- Weekly `learn` run: model weight 0.40 → 0.30 (best fit 0.10 on 316 bets). Drawdown 89% of peak: stakes ×1.0.
- New trial rule: drop a held under after a 1+ point line move against us (judge at 20).
- `props.load_injuries` now applies `preflight.ruled_out`, so pricing and preflight agree on who is Out.
- Live NFL: picks go through preflight --csv; stale and qb_change rows are skipped.
- Waiting on the user: Proposal A (no), Proposal B (no), and minimum stakes on pregame unders.

## Learning coach review 2026-12-08 (night of Dec 7; full write-up: history/reviews/2026-12-08.md)
- **Night:** placed NBA unders 1-1 with 1 void (-$5.31): Fears U1.5 threes L (2, lost by one), Jalen Smith U8.5 reb W
  (5), Giddey U12.5 pts void (ruled out at 6:54 PM, after we placed). No Challenge bet ($444.30, 5-7). Your SGP D401
  lost (-$80): 1 of 4 legs hit in SEA's 36-10 win on 14 Seattle passes.
- **All time (every logged pick):** NBA 170-161 (-12.3 units), NFL 62-51 (+0.4).
- **Pregame unders with a model probability, 83 bets:** 42-41. The model said 73.5%, the price 54.3%; they won 50.6%.
- **Mistakes:** #15 (the Green trade wasn't seen; "no news" in the audit was wrong) and #16 (a cold run accepted as the
  reason for a 23% threes-under edge). #13 now has an automatic check.
- **Code (tests: 64 pass):**
  - `nflprops.fill_zero_games` fills zero games from snap counts (522 rows; Horton's 1+ catch rate 83% → 45%).
  - Preflight WARNs: team-game gaps when the snap fill can't run; a cold run on a threes under; roster arrivals
    and departures (ESPN).
  - A market-test unit test depended on the learned model weight and broke when Monday's learn run moved it.
    The test now pins the weight.
- **Evidence (no rule change):**
  - Threes model: predicting from attempts x shrunk 3P% instead of makes fits better (Poisson deviance 1.33 vs 1.39
    on 2,325 player-games; for cold shooters 1.50 vs 1.61). Proposed.
  - Per-possession defense ranks separate star scoring better than per-game ranks: stars 0.93x vs 1.01x their
    average against good/bad per-100 defenses, against 0.965x vs 0.985x by per-game rank (316 star-games). CHA:
    10th per game, 22nd per 100 possessions, slowest pace. Proposal only: it would loosen the rule for slow teams.
  - The NFL blowout script is real for volume: RBs on 6+ point underdogs carried 0.90x their average (194 games),
    and 0.75x when their team lost by 17+. Proposed for SGP pricing.
  - Close-game star minutes: the pregame spread doesn't predict them here. Star minutes ran 1.015x, 0.973x, 1.003x
    and 0.984x of average across spread buckets; DK star points lines hit 41-46% over in every bucket (275).
    Not worth building now.
- **Not changed:** stakes, caps, model weight, bet-type switches, the weather rule, the QB-change block (#14:
  proposal for you).

## 2026-12-08: Pick auditor, 11:47 run (MISTAKES #17, #18)
- **Cold runs fool the points model too (#17).** The points base (0.6 season + 0.4 last 5) carries a cold run
  into the projection. After a cold 5-game run (last 5 at most 0.7x the season, season 5+ pts), scoring came in
  18% above the base (169 player-games in 2026-27), against 1.5% for all 2,723, with or without fewer shots.
  Flemings U7.5 pts (2, 4, 2, 11, 4 on his usual 6.4 shots) was the case. Preflight now WARNs on it.
- **An in-game injury hid a fresh absence (#18).** Dort left ATL's last game after 4 minutes, so his season
  average fell to 24.5 and the 25-minute fresh-absence check skipped him. The teammate-minutes measure is now the
  larger of the season average and the median of his last 10 games (Dort: 26), for the WAIT and fresh-absence checks.
- **Threes model on 0.5 lines (evidence, no change).** Re-priced with `threes_base`, 72 past 0.5-threes props:
  model 43.5% under, DK no-vig 44.1%, the under won 45.8%. With last-5 attempts at 0.8x the season or less
  (12 props): model 51.4%, the under won 58.3%. The attempts model isn't overconfident on these unders; samples are small.
- **Code (tests: 71 pass):** `preflight.cold_points`, `preflight.regular_minutes`; two tests in tests/test_preflight.py.
- **Not changed:** stakes, caps, model weight, bet types, the market check, the morning preflight record.

## 2026-12-08: Pick auditor, 5:30 PM re-price (MISTAKES #19)
- **Tatum U2.5 threes (DK -103) dropped.** No market edge: Pinnacle's fair under (50.8%) equals the 50.7% break-even,
  and 6 books have it at 48.1%. The model's 61.2% leans on two soft inputs: 40% weight on a 5-game dip in attempts
  (6.6 vs 8.1, steady minutes) and ATL's 0.92 threes-defense factor, which comes mostly from opponents' 33% shooting
  on league-average volume, nearly all with Dort, who is out. Take out either one and the shrunk edge is 0 or below.
- **Quoted numbers must be the function's (#19).** The pick came in at +3.2% and $4 from a hand blend toward Pinnacle's
  price; `staking.single` gives +0.9% and $2. Preflight now runs it on every priced pick and WARNs under a 1.5% shrunk
  edge (`preflight.stake_check`, `MIN_SHRUNK_EDGE`). Checklist item 12 covers prices that have moved since the board.
- **Code (tests: 73 pass):** two new tests in tests/test_preflight.py. The two "clean pick passes" fixtures priced a 58%
  model at -110 (+0.0% shrunk), so they now use 65% (+2.1%) and pin the model weight.
- **For the coach (proposals, no change):** (1) build the threes-defense factor from attempts allowed and a shrunk 3P%
  allowed, like `threes_base`, since 3P% allowed is mostly noise. (2) The cold-run threes WARN missed Tatum by 0.03 makes a game
  (0.61x vs the 0.60 bar; attempts 0.81x vs 0.80). Re-test the bars on the cold-shooter sample before moving them.
- **Not changed:** stakes, caps, model weight, bet types, the market check, the 16:49 preflight record.

## Learning coach review 2026-12-09 (night of Dec 8; full write-up: history/reviews/2026-12-09.md)
- **Night:** placed 0-1 (-$4): Flemings U0.5 threes lost (1 of 4). Luck, not a model error: he took 4 threes (3+ in
  2 of 18 games before) and made the first, in the 1st quarter. CLV was strongly positive (+109, closed -115).
  Leans 2-1 (Flemings U7.5 pts W, White U2.5 threes W, Spencer U14.5 pts L after Jerome was ruled out). The dropped
  Tatum U2.5 threes would have lost (7 of 11). No Challenge bet ($444.30). No live bets.
- **All time (every logged pick):** NBA 172-163 (-12.7 units), placed 167-158; NFL 62-51 (+0.4). Pregame unders with
  a model probability: 87, 44-43; the model said 73.3%, the price 54.3%, they won 50.6%.
- **Dort's absence:** Flemings' attempts rose (4) but not his usage (25 min, 5 shots vs 6.4). Wiggins took the
  minutes (34, 12 threes attempted).
- **Live calibration since Dec 3 (5 halftime snapshots, 196 lines):** output 0.99x of the calibrated projection,
  minutes 1.10x, assists 0.79x (31 lines). Dec 8: 0.94x; the model's side was right on 42 of 83 lines. Against
  DK's live price the live model adds nothing: Brier 0.264 vs 0.241 (161 lines), best weight 0.0; 0.1 on the 2,174
  earlier lines. Live edges of 10%+ won 20 of 46 since Dec 3.
- **Foul trouble (270 games of play-by-play, minutes rebuilt to within 1.5 of the box for 99.8% of player-games):**
  starters with 3+ first-half fouls (10+ first-half minutes) played 0.92x the live model's second-half minutes, against
  1.03x with 0-2 (182 vs 2,248). Four fouls entering the 4th made no difference (167); five did (0.83x of a usual 4th,
  18). The live model's old 5-foul cut has never run: the box parser had no fouls column. Proposed (user decision).
- **Threes model:** after a dip in attempts (last 5 at most 0.8x the season), attempts came back to 0.98-0.99x the
  season and 1.10-1.15x the model's base (164 player-games). Best weight on last-5 attempts 0.2, not 0.4 (1,937).
  Proposed. The opponent threes factor barely matters (Poisson deviance 1.343 now, 1.342 with none, 1.339 from
  attempts allowed; 2,556): no change.
- **Mistake #20** (live picks gated on pregame prices) coded: `preflight --live`, foul-trouble WARN, fouls and the
  period in the live box and snapshot. Cold-run threes WARN bar 0.6x → 0.7x. Tests: 79 pass.
- **Not changed:** stakes, caps, model weight, bet-type switches, the weather rule, the injury re-check, the live
  minutes model (the foul cut is a proposal).

## 2026-12-10: Pick auditor, 11:56 run (MISTAKES #24; #22 and #23 checked)
- **Verdicts:** KEEP Zion O21.5 pts, Sengun O20.5 pts and their 2-leg card. HOLD Bam U9.5 reb (Giannis and Klay
  both questionable). DROP Robinson U2.5 reb and P.J. Washington U1.5 ast (no concrete reason for the raw-edge WARN).
- **A questionable star who sat only the last game (#24).** Giannis (MIA, 32 min) sat Dec 7 and is questionable.
  The WAIT needs "played the last game", so it named only Klay. The market had priced Giannis in: Bam's 9.5 under
  was -138 with him on Dec 3, the line was 10.5 once he was ruled out on Dec 7, and the under is -107 today.
  Preflight now WARNs on unders for this case. The waitlist rule is unchanged (WAIT = proposal).
- **#22 tightened to the rule as written.** `card.upset_favorites` had also required a 4+ favorite and missed DAL
  (DK -1.5, model POR by 3.6). It now raises when no game has both spreads. The NFL board was priced without MIN
  (DK -4.5, model NE by 0.8) in the set; no pick was affected. CHALLENGE.md now names the function.
- **#23 holds on real data:** Jones 34.6 yds on 8.6 carries in the 8 games with Mason (53.9 over all 12); the
  board now prices him at 37.1 with "low volume".
- **Evidence, no change: a late market move against the model is not a reason to drop on its own.** On the
  Nov 27-Dec 8 boards, props priced again at the same line after the no-vig moved 8+ points against the model's side
  (the model not following): that side won 37 of 67 (55%) against 44% priced. A check on it was considered and not
  built. Robinson's under (-184 on Dec 5, -120 today) was dropped on other grounds.
- **Proposals:** (a) make the #24 line a WAIT. (b) `staking.parlay` blends each leg with a guessed margin, not
  DK's two-way no-vig as `staking.single` does; on today's card that's p 0.311 and $4 vs 0.306 and $3. (c) The
  coded line-vs-average check skips averages under 3, so RULES' "line 1.4x+ the season average" trigger is manual
  for low-count props (Robinson: 2.5 vs 1.7).
- **Code (tests: 102 pass):** `preflight` #24 WARN; `card.upset_favorites` follows rules 9 / NFL 3 as written.
- **Not changed:** stakes, caps, model weight, bet types, the market check, the waitlist rule.

## 2026-12-10: Pick auditor, Jefferson O7.5 catches (MISTAKES #25 checked; #26, #27 new)
- **Verdict: DROP** (Challenge 2026-12-10-1, $9, and the user single, $6). The 62.4% came from his 4 games with Cousins
  (13, 9, 13, 19 targets), and Jordan Addison (WR2, 5.1 targets a game) missed 3 of them and played 41% of the snaps
  in the 4th. He was a full participant this week. The bet needs about 13 targets to clear the 1.5% bar, and every
  market read (Pinnacle 46.6%, DK no-vig 45.2%, 4 books 44.0%) prices about 11.
- **#25 was incomplete.** The filter sat in `load` only, while preflight and grading use `weekly`, live used a Nov 26
  CSV, ESPN-week rows took positions by name, and the current-QB window matched week numbers across teams. All five
  paths are fixed and tested. Tonight's board: only Jefferson moved; Cody White (2 Raiders games had counted as
  Cousins games) and Cousins's rushing changed, all low volume.
- **#26:** live NFL now reads current data by default (`nflprops.load`), not the stale CSV.
- **#27:** preflight WARNs when a regular target-mate missed half or more of a receiver's current-QB window and is
  back today. The receiver room is checked now, as #23 checks the backfield.
- **Recounts:** Jefferson's season is 6.2 catches (68 in 11), over 7.5 in 4 of 11. "Hit 75% this season" in the
  Challenge note is 3 of his 4 Cousins games. Cousins's weeks 8-9 were for LV, not MIN.
- **Code (tests: 110 pass):** `nflprops.offense_only`, ESPN row filter, team-scoped QB/backfield windows,
  `nfllive.check` default, `preflight.receiver_room_change`.
- **Not changed:** stakes, caps, model weight, bet types, the market check, rule 4's 15% bar, the Challenge ledger.

## Learning coach review 2026-12-11 (night of Dec 10; full write-up: history/reviews/2026-12-11.md)
- **Night:** placed bets went 3-0 (Zion O21.5, Sengun O20.5, their card), +$18.58 on $14.
  - Pregame drops split 2-2: Bam and Jefferson lost (saved $20); Robinson and P.J. Washington won (cost $7.74).
  - No Challenge bet ($444.30, 5-7).
- **All time (every logged pick):** NBA 181-164 (-6.6 units), placed 171-158 (-8.3); NFL 62-52 (-0.6).
- **Halftime playbook, first night out of sample:**
  - 18 lines passed it (10% edge): 12-6, +21% at DK's live price. Inside the playbook at any edge: 64 lines, +9.7%.
  - Cumulative at 10%: 75 lines, 62.7% hit, +14.6%.
  - Kept 3-0 (Black, Bey, Keegan Murray rebounds). Dropped or blocked 15, which went 9-6 (+$0.77).
- **Calibration:** Dec 10 was the first of 8 graded nights on which the live model beat DK's live price (Brier 0.2453 vs
  0.2466, 517 lines). DK still leads over all 2,070 first-half lines. Threes came in at 1.19x, bench minutes at 0.91x.
- **"Team up 6+" (playbook):** overs on leading teams won 26% on 110 lines on Dec 10 (35 inside the other filters,
  +29%). Cumulative inside the filters: +6% on 145. Watch list.
- **Live minutes (evidence, no change):** 4,729 league player-games (play-by-play) and 622 snapshot player-games.
  - The auditor's re-count (last-10 median, last 3 for bench) was no closer than the model and didn't remove the bench
    bias. Bench bias: -1.7 min league-wide, -0.6 on prop players.
  - Its five Dec 10 drops all won. Applied to every saved line, the overs it removed went 14-7.
  - The real error: second-half minutes follow tonight's first-half minutes. Under 0.9x of usual pace by the half
    gave 0.53-0.83x of the projection (1,150).
  - A blend (bench 0.2 usual + 0.8 pace; starters 0.3 + 0.7) cut the error 15-19% out of sample (1,626). Proposed.
- **Bench foul trouble (evidence, no change):** bench players averaging 18+ minutes with 3+ first-half fouls played
  0.90x (69 games), about the starters' 0.89x (189). The blend absorbs it. Proposed only if the blend is declined.
- **Mistakes:**
  - #28: the foul WARN said the live minutes ignore fouls; LaRavia, a starter, was cut twice.
  - #29: NFL live history was read in row order (Cody White on LV).
  - #30: NFL live picks went through the pregame gate and replaced the day's record.
  - #31: five halftime overs were dropped on an untested minutes re-count; all won.
  - #28-#30 are coded: tonight's `starter` in snapshots, `preflight.foul_note`, `nfllive.price` sorted by week,
    `preflight --live` for NFL, `--csv` runs in their own file. #31 awaits the user.
  - Tests: 124 pass (7 new in tests/test_review_dec11.py).
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the live minutes model,
  the foul cut, the wind rule, the injury re-check.

## 2026-12-11: Pick auditor, 11:49 run, SA vs BOS NBA Cup final (MISTAKES #32)
- **Cold runs fool the rebounds model too (#32).** The rebounds base (0.6 season + 0.4 last 5) carries a cold run into
  the projection, as #17 found for points. With the last 5 at most 0.7x the season (season 2+ reb, 10+ games), the
  next game came in 1.17x the base (212 player-games in 2026-27; 1.26x on steady minutes, 117), back at the season
  level, against 0.99x for all 2,992. Monotone: 0.6-0.7x +12%, at or below 0.6x +23%. Pritchard U2.5 reb (1.8 last 5
  vs 2.9) was the case. Preflight now WARNs on it.
- **Team points defense vs bigs (evidence, proposal for the coach).** The model scales every player's points by the
  opponent's team points allowed. SA is 5th (factor 0.95), but bigs (10+ reb per 36) scored 1.125x their own
  per-minute rate against SA, 28th of 30 (bench bigs 1.155x, 14 games; even with Wembanyama playing, 1.10x on 23).
  Robinson U5.5 pts (+1.6%) rested on that 0.95. Proposal: test a position-level opponent factor (bigs, wings,
  guards) out of sample before using it. Not changed.
- **Opponent questionable star (judgment, no rule change).** The waitlist covers teammates only. An opponent's
  questionable rim protector bears on bigs' points and on both teams' rebounds. Hold such an under to his status when
  its edge leans on the opponent's defense; tonight both picks were dropped on other grounds.
- **Code (tests: 126 pass):** `preflight.cold_rebounds`; one test in tests/test_preflight.py.
- **Not changed:** stakes, caps, model weight, bet types, the market check, the waitlist rule.

## Learning coach review 2026-12-12 (night of Dec 11, the Cup final; full write-up: history/reviews/2026-12-12.md)
- **Night:** nothing placed.
  - The auditor's pregame drops split: Pritchard U2.5 reb won (1, cost $5.12), and Robinson U5.5 pts lost by one
    (saved $4).
  - The halftime "props anyway" overrides ($3, logged) went 1-1: Scheierman O13.5 won (14), Robinson O8.5 lost (6).
  - Bank $444.30, no Challenge bet.
- **All time (every logged pick):** NBA 183-166 (-6.6 units), placed 171-158 (-8.3, unchanged); NFL 62-52.
- **#32 holds out of sample.** After a cold rebounding run (last 5 at most 0.7x the season), the next game came in
  above the model's base:
  - 2025-26 regular season: 1.10x (1,944 player-games).
  - The same Oct-Dec window: 1.165x (388). There the model's unders at the nearest half-rung hit 46% against 55%
    claimed.
  - The Pritchard drop was right; the 1 rebound was variance. The closing line also moved to 3.5.
  - Written into RULES.md (Dec 12).
- **A "vs bigs" opponent factor is partly real.** Split-half reliability beyond the team factor is 0.44 (2025-26,
  about 47 games per opponent-half). SA's 1.125x would shrink to about 1.05x, so Robinson's under had no edge. To be
  built and tested before any use (proposal 2).
- **Halftime lines (both snapshots, 89):** no line passed the playbook, and none would have without the lead filters
  at the 10% edge.
  - Cumulative, inside the other filters: team up 6+ is +8% on 149 lines (4 of 8 nights positive), so it's still a
    watch item.
  - Team down 6+ at the 10% bar: +13% on 30 (9 of 17 games). A new watch item.
- **"Props anyway":** 10%+ edge overs outside the playbook lost 3% (249 lines). By filter failed:
  - lead only: +7.5% (76);
  - pts/reb needing 3-4: -37% (21);
  - rung + plus price: 1-9.
  - Proposal 1: offer only lead-only fails at the 10% edge.
- **Halftime minutes blend, first night:** minutes error 1.8 vs 3.2 at the half (13 players). The old method shorted
  starters 3.4 min in a final.
  - Pricing wasn't better (Brier 0.2475 vs 0.2448 old, DK 0.2423) because points (0.75x) and assists (0.67x) came in
    low.
  - One game; 0 of 100 trial playbook lines.
- **In-game exit:** Fox (hamstring) 3:33 into the 3rd. No pick touched. No DK bets, so no Early Exit.
- **Mistake #33 (repo, not a pick):** `git add -f data/` committed and pushed 103 ignored data files. No secrets were
  in them, and they were untracked in the next commit.
  - Guard: `tests/test_repo_hygiene.py`, plus CHALLENGE.md routine step 7.
- **Code (tests: 133 pass):** the live PASS text in `preflight.live_checks` was refreshed (it quoted a Dec 9 figure,
  "won 43%"); tests in `tests/test_review_dec12.py`.
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook filters, the
  minutes blend trial, the wind rule, the injury re-check.

## 2026-12-12: Pick auditor, 11:50 run, 8-game NBA slate (MISTAKES #34, #35)
- **Mild cold runs fool the base too (#34).** The cold checks fired at 0.7x and below, for threes, points and
  rebounds only. Miller U19.5 pts (last 5 at 0.72x) passed clean at +1.6%; Dosunmu U4.5 ast (0.74x) had no check.
  At their season bases `staking.single` gives -2.7% and +0.4%.
  - Oct-Dec, last 5 at 0.7-0.8x: the next game came in 1.07x / 1.08x the base for points (2025-26, 426 / 2026-27, 204)
    and 1.09x / 1.11x for assists (273 / 156), 0.96-1.00x the season.
  - Over the whole 2025-26 season the bands sit near 1.00x, so this is an early-season effect (a young season average).
  - Preflight now re-prices a points, rebounds or assists under at the season base when the last 5 are at or under
    0.8x, and WARNs when the edge falls under the 1.5% bar (`season_base_edge`).
- **The start that hasn't happened yet (#35).** Ament U8.5: Kuzma (starter) was ruled out after playing Dec 10, and
  Ament had started both games Kuzma missed. #12's "new starter" WARN only sees a start in the last game. Preflight
  now WARNs "likely replacement starter" (`replacement_starter`). It's a WARN like #12; making it a BLOCK, since RULES
  Dec 2 says no such unders, is a proposal for the user.
- **Fresh by the code, old in the games.** Dort played 4 minutes of ATL's Dec 4 game and sat Dec 8, so the
  fresh-absence WARN fires, but Flemings' and Daniels' last two games were already without him (4 and 5 pts; 3 and 4
  ast). Read the teammate's minutes in the last 2 games before calling an absence new.
- **A line held above a player for weeks is reputation, not a role.** Morant's assist line was 6.5 in each of his
  last 4 games, and he went under all 4 (3, 4, 1, 0), with Holiday and Lillard already out in the last 2 and Avdija
  handling. Line history (`data/priced_*.csv`) tells a new role from a sticky price.
- **Code (tests: 136 pass):** `preflight.season_base_edge`, `preflight.replacement_starter`; 3 tests in
  tests/test_preflight.py. The day's preflight record was re-run, and the only change is the 3 new WARNs.
- **Not changed:** stakes, caps, model weight, bet types, the market check, the waitlist rule, the 0.7x cold bars.

## Dec 12 override audit (user's "heating up" points overs, $3 rule-block overrides)
- Hot runs regress: Oct-Dec, last 5 at 1.2-1.35x the season, the next game came in 0.96-0.97x the model's 0.6/0.4 base (549 and 347 player-games, two seasons). Diabate O9.5 dropped at +1.2% corrected (MISTAKES #36). To code: the over mirror of `season_base_edge`.
- Overs need the waitlist too: Shamet's over lives only in games without Anunoby (6 of 6 vs 7 of 18). Held on his status (MISTAKES #37). To code: an over WAIT.
- Podziemski O11.5 alt: the raw-edge BLOCK held. At the market's own mean (5 books, about 15.2) P(12+) is 0.74-0.76 against DK's -282 (0.738), so the alt rung was fair; the 15% was the model's 18.5 against the market, not a tail effect.

## Dec 13 NFL card audit (4 picks: 1 KEEP, 3 DROP)
- Game lines go through `staking.single` too (MISTAKES #38). The CHI @ MIA total and the MIA spread were quoted at the sim's raw EV (+4.3%, +4.7%). The shrunk edge was -0.9% and -0.8%, stake $0. A wind delta fitted on recorded game-day wind against the close isn't an edge over a close set on the forecast. In the 17+ mph bucket the residual is -0.85 (n=112, about 1.3 SE). DK's +16.5 was half a point worse than the market's +17. To code: a preflight path for spread and total picks.
- A huge QB-completions under edge came from an opponent factor built on attempts (IND opponents throw 28.8 a game, league 32.6), not from an elite pass defense (IND is 31st in yards per attempt). Re-price at the season base before deciding. Milton kept at +2.1%. Mendoza dropped: he is the incumbent starter, LAC's pass defense is soft, and Bowers returns to a receiver room his history doesn't have.

## Learning coach review 2026-12-13 (night of Dec 12; full write-up: history/reviews/2026-12-13.md)
- **Night:** placed unders 2-2, -$1.29 (Embiid and Booker won).
  - Flemings lost to a teammate's in-game exit: Jalen Johnson left 9 minutes in, and Flemings played 39 minutes.
  - Morant lost on 39 minutes against a 28 average, partly covering Scoot's fouls.
  - Halftime 0-4 by ticket (logged, not marked placed).
  - Pregame drops 3-3 (-$0.17 if bet). Heating-up overrides 2-3 (-$5.26 if bet); the auditor saved $5.26 net.
  - Your D403 won $1,140 through Early Exit (Wagner, 6 ast, left in the 3rd). Bank $444.30.
- **All time:** NBA 191-178 (-12.5 units); placed 173-160 (-8.6). NFL 62-52.
- **Mistakes #39 and #40 (coded):**
  - #39: a live parlay went out with no gate. `tracker.log` now refuses ungated live picks, and the morning re-run
    lists them.
  - #40: the halftime audit missed an in-game exit. `preflight --live` WARNs from ESPN's "won't return" notes.
  - Tests: 146 pass (7 new in tests/test_review_dec13.py).
- **The halftime blend misses late fouls** (4,443 player-games, Oct 29 - Dec 12):
  - A 3rd foul before 6:00 of the 2nd: 1.15x the blend's second-half minutes (80).
  - A 3rd foul in the 2nd's last 6 minutes: 0.93x (212).
  - 4+ fouls: 0.84x (18).
  - The Dec 11 average (0.98x) hid the two cancelling errors.
  - The foul WARN text is corrected. The model change is a proposal.
- **Big raw-edge unders:** 20%+ raw edge went 15-17 (-4.1 units) while the model said 79%. 10-20% went 26-21 (+2.5).
  Kept on the WARN since Dec 6: 1-5. Proposal: BLOCK.
- **The halftime board beat the picks:**
  - 10%+ live overs went 26-13 (+12.3 units), the model at 66% against 67% hit.
  - The playbook took 3 lines (1-2), the only close game.
  - Team up 6+ went 17-5 on the board.
- **Live calibration, Dec 10-12 (955 lines):** threes 1.12x the projection, points 0.94x. Model and DK Brier tied on
  Dec 12. Watch item.
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook filters, the
  minutes blend, the wind rule, the injury re-check.
- **Dec 13 (pick-auditor, midday):** MISTAKES #41-43. #41: Sengun O21.5 pts passed preflight at 5 of his last 10; preflight
  now BLOCKs pregame NBA points overs under 60% of the last 10 (`preflight.points_over_l10`, RULES Nov 29 / Dec 3).
  #42: Challenge unders were staked at 2.9-4.5% of the bank against the Dec 8 1% cap (`challenge._stake` has a 2% floor and
  no side), had no N4 15% cap, and Mendoza was re-picked after the audit dropped it. These are proposals for the user,
  checklist 19 for now. #43: Kornet's under went out of preflight as a WAIT, but he was a likely replacement starter for a
  questionable Wembanyama who had no DK props. Checklist 9 now covers it. Not changed: stakes, caps, the Challenge ledger.
- **Dec 13 (pick-auditor, SNF BUF @ GB):** all 4 picks dropped. Mistakes #44-46. #44: preflight checked SGP alt rungs
  (Love 250+, Golden 5+, Watson 4+) against the main line without saying so. It now WARNs "isn't on the DK board"
  (`preflight.off_board_line`, NFL and NBA pregame, 2 tests). #45: the SGPs carried an under leg (N5) and a BLOCKed leg,
  and SGP2 was priced by a hand sim at fair +239; `parlay_script` gives +315 and a conflict flag. Checklist 20; a
  preflight `--sgp` path is proposed. #46: the Allen U225.5 edge was his last-3 dip (an 81-yd game); at his season base
  it is -0.5%. Checklist 11 now covers NFL unders, and an NFL season-base check is proposed. Cook O20.5 att: the 24%
  rests on GB's last 2 games of carries faced (27.5 a game through week 10, league 27.0); corrected it is +1-3%, so no
  override was recommended. Not changed: stakes, caps, rules, the Challenge ledger.
- **Dec 14 (pick-auditor, the user's 3 NBA floor parlays, +932 / +1059 / +1321):**
  - All three tickets were dropped as built. Rebuilt A (+987) and B (+856) are on HOLD to the pre-tip check, at
    -9% to -10% shrunk EV (-3% to -4% only with the Kyrie-out usage boost, which the market isn't giving).
    `staking.parlay` = $0, so any stake is the user's override.
  - Mistakes #52-#54, numbered after the morning review's #50-#51; renumber if the review uses #47-#49:
    - #52: a pregame threes over (Bane) passed on a WARN. Preflight now BLOCKs pregame NBA overs whose bet type
      learned.json disables (`disabled_over`; points overs keep #41).
    - #53: Fears 4+ ast rode a stale role. The NO trades (Green Dec 7; Porter Jr. in, Murphy and Poole out Dec 13)
      were invisible once the players had played. `roster_changes` now keeps a trade visible for the team's last 3
      games.
    - #54: Barnes 30+ pts came from a hot run built without Barrett, who is back. New `returning_teammate` WARN on
      overs; Quickley's assists get it too and were kept on the 11 and 11 since Barrett returned.
  - Checklist 16 now covers a teammate who has already returned, and new item 21 covers floors and alt ladders.
    DK's alt rungs ran 2-10% above its own main-line no-vig, and Mitchell's 9+ rung (-112) was the O8.5 main (-107)
    at a worse price.
  - For the coach: RULES disagree on pregame rebound overs (Nov 29 / Dec 6 "OFF", Dec 3 "only centers and stars"),
    and learned.json doesn't disable them.
  - Tests: 156 pass. Not changed: stakes, caps, rules, bet types, the Challenge ledger.

## Learning coach review 2026-12-14 (Sun Dec 13: NFL week 14 + 6 NBA games; full write-up: history/reviews/2026-12-14.md)
- **Night:** 17-19 logged, -2.8 units.
  - Kept by the system: 2-1. Milton U17.5 cmp and the Challenge's Bryce Young O249.5 won (+$8.04). Claxton U4.5 reb
    lost by one.
  - The user's overrides went 13-14: halftime "no blocks" 12-8 (1pm 7-2, 4pm 2-5, SNF 3-1); 4pm "bold" alt overs 1-6.
  - D404 cashed out for +$896.71; Kincaid's 38 would have lost it. Bank $452.34.
- **The NFL live model's edge is about 70% noise.** 615 halftime lines (23 games): Brier 0.2527 against DK's 0.2445.
  On 10%+ edges the model said 69%, DK 50%, and 55% happened (262 lines).
  - Fitted share of the model's edge that's real: 0.29 (90%: 0.02-0.56). `staking.single` already uses 0.3.
  - The edge size barely ranks the bets (0-5%: 57%; 15-25%: 55%).
- **NFL live yardage overs needing 1-5 yards hit 24 of 63 (38%)** while the model said 62% (DK 46%). The normal curve
  has no "no more touches" outcome. Preflight WARNs now; making it a BLOCK is proposal 1.
- **The pregame-rule BLOCK still sorts NFL halftime overs:** 49.6% when BLOCKed (123) against 59.1% rule-ok (44), at the
  10% edge. The user's overrides of it went 11-8 on Dec 13. Keep the rule, and record the overrides.
- **Mistakes #47-#51:**
  - #47: an NFL VOID was a loss (Kaleb Johnson, 2 snaps). `grade` re-checks NFL VOIDs.
  - #48: 20 override picks had no gate record. `tracker.log(live_snapshot=...)` gates and records them, and
    `ungated_ok` needs a reason.
  - #49: the bold set went out unaudited, 3 of 7 on questionable players (checklist 22).
  - #50: no pre-tip record for late tips. `review.pretip_gaps`.
  - #51: kept Claxton logged as not placed (fixed).
  - Tests: 164 pass.
- **Watch:**
  - NBA unders at a 15-20% raw edge: 13-13.
  - "Line vs season" WARN: 2-9.
  - "No DK props = likely out": 2 of 6 (Wembanyama played 39 min).
  - Script fit on the Dec 13 NFL board: script-aligned overs 44% (108) against 58% (128).
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, the minutes
  blend, the wind rule, the injury re-check.
- **Dec 14 (user decisions on the review):** proposals 2-5 approved, 1 declined. Live NFL chances are now quoted at the realistic number (`nfllive.check` adds `real_over`, the `staking.shrunk` blend; 615 lines: a raw 69% hit 55%). `placed` means kept by the audit (Milton U17.5 set to placed). Questionable star with no DK props: hold the under to pre-tip (checklist 9). The NFL live pregame-rule BLOCK stays (re-judge at 50 overrides). Tiny-need yardage overs stay a WARN, by the user's choice.
- **Dec 14, 19:45Z (pick-auditor, the 11:47 NBA picks and override tickets T1-T3; history/preflight/2026-12-14-audit-1147.md):**
  - Kept 0 of 9 logged picks. Carter O7.5 reb is BLOCKed (raw edge 16%) at the price the user bet (-129). Hart U10.5
    is held on Brunson. White (Tatum and Pritchard ruled out after logging), Coward, Suggs, Simons, McDaniels, Maluach
    and Spencer are dropped. T1-T3 are dropped: each has 2-3 BLOCKed legs.
  - MISTAKES #55 (coded): the #54 returning-teammate WARN ignored tonight's status. It still said "price from the
    games with Barrett" after Barrett was ruled out. Tests: 167 pass.
  - Tested, not coded: an "absent teammate" re-price for unders (a regular out for the last 2+ games, and the player's
    stat without him 1.1x+ his level with him). Points in the 1.2x+ band came in at 1.055x the model base in 2025-26
    (2,750) and at 1.005x this season (258). Rebounds and assists were mixed. The "without him" average overshot by
    6-14% in every band. Not enough to code (history/analysis/audit-2026-12-14/).
  - For the coach: the over BLOCK at a 15%+ raw edge measures the model against DK's vigged price, so a better DK price
    can trip it with no news. Carter PASSed at -136 and BLOCKs at -130, with the model (72.5%) and Pinnacle (55.7%)
    unchanged. Proposal: measure that bar against the no-vig market. Also, Carter was bet at -129 without re-running the
    gate at that price (checklist 12/22).
  - Not changed: stakes, caps, rules, bet types, the Challenge ledger.

## Review 2026-12-14
- Graded bets: 532; model weight 0.30 -> 0.20 (best fit 0.10 on 394 bets); bankroll $452 vs peak $500 (90%) -> stakes x1.0
- OFF nba pts under: 45 bets, return -12%
- model weight 0.30 -> 0.20 (best fit 0.10 on 394 bets)
- Dec 14, 20:05Z: with NBA pregame points unders now OFF, the held Hart U10.5 pts is dropped (no pre-tip check needed for it).
- Dec 14 (MISTAKES #57): the 20+ margin starter minutes cut now covers the late-Q2 halftime window; blowout props anyway were priced ~15% high on late-Q2 snapshots.

## Learning coach review 2026-12-15 (Mon Dec 14: 11 NBA games + MNF PIT @ JAX; full write-up: history/reviews/2026-12-15.md)
- **Night:** 10-7 logged, +2.1 units. Halftime picks 7-1 (+5.2 units, +$15.54 at logged stakes): NBA 4-1, MNF 3-0.
  The 9 pregame picks were all dropped or BLOCKed (3-6 on paper). Whether the user placed the live picks is unknown.
- **Real money:** Carter O7.5 reb, $9 at -129 (Challenge 2026-12-14-1 = DK D405), lost with 7. He played 26 minutes in
  a 32-point win by a 1.5-point home underdog. The edge was the Franz usage boost (Pinnacle: about even). Bank $443.34.
- **Drops:** the pregame under drops went 5-3 for us (+$8.69). The 23 NBA halftime drops went 12-11 (-0.33u, a wash).
  The six dropped on a re-price at the season/last-10 rate went 5-1 (+3.74u missed).
- **Props-anyway re-price test** (proposal a): 125 lines. Those whose 10% edge fails at the season rate hit 64%
  (+17.4%), those it keeps 57% (+8.3%). Hot halves (1.5x+) came in at 1.08-1.10x the season-rate projection (685
  rows). The auditor's rule drops the better half. Recommendation: no.
- **Fresh-absence unders test** (proposal b): halftime unders at a 10%+ edge with a fresh 30+ minute absence on the
  player's team hit 32 of 78 (41%, -24%, 23 team-games), against 54% (+2%, 278) without. First and second games out
  lose alike. Luka was on his 2nd straight game out, not his first (#59). Recommendation: yes, as a live-under BLOCK.
- **Live calibration:** NBA, all halftime overs k = 0.25 (2,751 lines), which supports the 0.20 weight. Props-anyway
  lines k = 0.55 (125, +12.8%). Dec 14 board Brier: model 0.2481 against DK 0.2414. Threes ran 1.12x the projection,
  Dec 10-14 (337). MNF: 1 game, realistic chance Brier 0.2691 against DK 0.2715. Logged NFL live all time: 38-28.
- **Mistakes #58-#61:**
  - #58 (coded): a hand-run stake without `other=` (Bam, about 3x). The live gate prints the coded stake.
  - #59 (coded): "just went out" on a 2nd straight absence. The WARN now says first game or repeat, and counts the
    games already without him.
  - #60 (coded): the Monday learn ran after the Challenge pick. `challenge.select` refuses on a 7+ day-old learned.json.
  - #61 (checklist 23): props-anyway drops on an untested rate re-price, with no halftime audit table.
  - 179 tests pass.
- **Watch:**
  - 2x+ hot halves run at 0.85x the live projection (356).
  - "Line vs season" WARN: 4-11.
  - Non-points pregame unders at a 15%+ raw edge: 14-14.
  - Shadow log: 31 of 100 (clean assists 7 of 10).
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, the
  props-anyway rule, the minutes blend, the wind rule, the injury re-check.
- Dec 15: user OK'd review proposals (b) live fresh-absence under BLOCK, (c) coded halftime stakes only, (4) over raw-edge BLOCK vs no-vig; declined (a).
- Dec 15: started the news shadow (official injury report + Rotowire lineups/minutes vs ESPN); graded each morning, no bets until 100+ rows.
- **Dec 16 (pick-auditor, the user's four +400 to +750 NBA parlays):** all four tickets and all five legs DROP. Every
  leg was an under (Garland U6.5 ast; Brooks, Hart, Klay and Goodwin threes unders), which breaks rule 11. Garland and
  Brooks were each on 3 tickets (rule 7). Every leg was under the bar at DK (-0.3% to -3.0%), and the quoted EV used
  Pinnacle alone (#19). Back-test on 12 saved slates: DK sides that Pinnacle priced as +EV went 54-49 (+1.8% on 103),
  which is noise. No over on the board was rule-ok and over the bar, so no replacement leg exists. Mistake #63:
  preflight now reads a `ticket` column, BLOCKs under and ATD parlay legs, and WARNs a leg on 3+ tickets (2 tests;
  193 pass). Not changed: stakes, caps, rules, the Challenge ledger.

## Learning coach review 2026-12-16 (Tue Dec 15: SA @ CLE, DEN @ POR; full write-up: history/reviews/2026-12-16.md)
- **Night:** no system bet and no Challenge bet. The one logged row, Avdija 9+ reb ($0, skipped at +151 against the +165
  needed), lost with 3. Bank $443.34. The user's D413-D415 are open (legs not shown), and D416 ($400) plays Dec 16.
- **Would-haves:** the 17 pre-tip gate lines would have gone 10-7 (+2.2u). All were BLOCK, WAIT or WARN, and none a PASS.
  The winners were mostly disabled types or 20%+ raw-edge unders. Harris's three unders (priced from one SA game) went
  0-3. The halftime candidates went 0-2, and the gate was right on both: Castle O29.5 (coded $0) and Strawther O13.5
  (BLOCK x3, coded $3). The new fresh-absence live-under BLOCK went 2 for 2.
- **Sim (Harper out):** SA by 4.5 against an actual 4. Player Brier 0.2424 against DK's 0.2540 (37 props), and 7-2 where it
  was 8+ points off DK. One game. Wemby played 31 minutes (sim 35, Rotowire 37) and scored 39.
- **Late news:** Harper (2nd straight out) was re-priced 40 minutes before tip. DK moved the 5 SA star lines 1-2 points,
  all toward the result. Lillard was Out on the 10:30 PM official report; the Avdija hold, then skip, was right.
  Mobley's and Camara's "Available" came only on the 10:30 PM report (after SA @ CLE tipped).
- **Live:** Brier model 0.2188 against DK 0.2219 (67 lines). Props anyway are now 126 lines, +11.9%. Fresh-absence
  unders are 34 of 80 (-21.6%). Close games at the half: starters +2.6 minutes over projection (28 player-snapshots,
  3 games; watch).
- **Shadows:** gap overs 36 of 100 (clean assists 7 of 11, +14.3%). News, first grade: Rotowire minutes miss 2.2
  against 3.08 for the last-10 average (20 players); official statuses 20 of 20 right.
- **Mistakes:** #63 (Dec 16 morning parlays, all unders, Pinnacle-only EV) was already coded by the auditor. #64
  (coded): disabled pregame unders now BLOCK (`preflight.disabled_under`). Record fix: live gate runs append
  (`preflight.save_record`), and Castle's overwritten row is restored. 199 tests pass.
- **Not changed:** stakes, caps, model weight, bet-type switches, the market check, LIVE_MIN_EDGE, the playbook,
  props anyway, the fresh-absence BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-17 (Wed Dec 16: 13 NBA games; full write-up: history/reviews/2026-12-17.md)
- **Night:** no system bet, no Challenge bet (46 of 49 sides BLOCKed pregame, 0 of 56 passed at pre-tip). Bank $443.34.
  27 logged rows, none confirmed placed: 12-15, -3.77u.
  - Gate-passing halftime picks: 1-3 (-2.23u). Strus O2.5 reb won. The three SA @ TOR overs lost: Castle 21, Quickley 5
    (by one), Walter 12.
  - The user's overrides: 11-12 (-1.54u).
- **Were the blocks right?** The 14 pregame overrides that carried a BLOCK when logged went 6-8 (-2.55u). The 3 WARNs
  went 2-1. Every graded pregame pick logged over a BLOCK (Dec 6-16): 13-24, -11.8u (37, 1 placed; about 18.6 wins
  expected at the prices). "Raw edge too big": 4-7 tonight, 8-12 all time. The market-check BLOCK went 4-0 tonight (4-4 all time).
- **Losses (15):** 6 bad luck (4 lost by one; George's minutes in a 35-point loss as a 1.5-point dog), 6 model error
  (Mobley, Wolf, Dieng, Sengun, Reaves, Thybulle) and 3 process mistakes (#67).
- **Mistake #67 (coded):** the deep-dive sim priced the MIL @ HOU bench overs at 29-34 minutes against 22-25 last-10
  averages. It applied a 1.20 blowout bench factor on top of projections that already carried the game script. The
  three rebound overs went 0-3. Rotation bench players play 0.99x their last 10 in 15+ point games (458). Preflight
  now WARNs on a `proj_min` that leans 4+ minutes and 15%+ toward the pick.
  - #65 (newsfeed duplicate rows) was coded this morning. #66 (a misnamed data file, a repeat of #33) is checklist 26.
- **Live:** the model lost to DK on 460 halftime lines: Brier 0.2553 against 0.2434, best weight 0 tonight.
  - The coded playbook went 3-5. Since the minutes blend started: 15 lines, 5-10, -40%. Watch: 15 of 100.
  - Props anyway: 11-12 tonight, about +8% on 149 lines.
  - Fresh-absence unders: 7-5 tonight. All time 41 of 92, about -18%, so the BLOCK holds.
- **Shadows:**
  - Gap overs: 99 graded, 44.4% hit against a 56.8% break-even, -21.6%. 63 of the 99 came from Dec 16 alone (41% hit).
    Recommendation: close the idea.
  - News, graded pre-tip (385 official + minutes rows):
    - Official Out: 0 of 128 played. ESPN said Out for 3 players its comment called questionable, and all 3 played.
    - Rotowire minutes missed by 5.18 against 4.73 for the last-10 average (163 players). Rotowire stays out of the model.
- **D416 ($400):** Bane 7 threes (won), Black 1 assist (lost), Curry DNP (Out at 6:30 PM; the ticket was placed at
  7:56 AM), Lendeborg 5 rebounds (lost). Two legs missed either way, and DK's settlement is unknown. Early Exit
  didn't apply.
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, props
  anyway, the fresh-absence BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-18 (Thu Dec 17: POR @ IND, DAL @ PHI, ATL @ DEN; TNF SF @ LAC; full write-up: history/reviews/2026-12-18.md)
- **Night:** no system bet and no Challenge bet (pregame 30 BLOCK, 6 WARN; the 49ers props 10 BLOCK, 2 WARN). Bank
  $443.34. The two DAL @ PHI halftime KEEPs won: Aldama O16.5 (23; 39 minutes with Irving out) and LeBron O20.5 (21,
  by a half point). +1.64u, +$3.95 at the coded stakes, not confirmed placed.
- **Blocked-picks record (every Dec 17 BLOCK / WARN side graded as if bet, 1 unit at DK):** 11-24, -8.66u (35 graded,
  5 VOID). About 16.5 wins were expected at the prices, and the model expected 22.8. NBA 5-9 (-5.05u); NFL 6-15
  (-3.61u; the 4 graded TD sides netted +4.0u on Juszczyk's +700, so without TDs 5-12, -7.61u). WARN sides 3-5.
  - The 49ers role BLOCKs were right: Deebo O8.5 rush yds had 1 carry for 4 yards (questionable, shoulder; 1 carry in
    his previous game), and Keenan Allen O36.5 rec yds had 2-13 on 3 targets (38, 13, 99, 29 yards since Evans returned).
    The model's 21.6 and 57.1 leaned on old roles: Deebo's 78-yard game, and Allen's Colts and pre-Evans games.
  - TNF board: model Brier 0.293 against DK 0.248 (44 props). Where the model was 20+ points from DK, its side went 1-7.
- **Pooled NBA pregame record (Dec 6-17, 256 sides by first verdict):** BLOCK 77-85, -20.5% (118 priced); WARN 31-28,
  -7.2%; PASS 7-7. The over raw-edge BLOCK: 24-33, -36.5% (57). The line-vs-season WARN: 18-25 (43), but only 6-9 (15)
  where it was the only flag. Cold-run under WARNs: 11-2 (13). Watch.
- **Live (2 games, 85 lines):** Brier model 0.2507 against DK 0.2316, best weight 0. The model under-called overs (said
  45%, DK 50%, hit 52%). Coded playbook 2-0; since the minutes blend 7-10 (17). Props anyway 1-0 (Nesmith O15.5,
  outside the playbook only because IND was down 9), 88-62 on 150.
- **Back-to-back halftime overs, now scripted:** 10%+ overs on b2b teams went 12-23 (-36%, 35 lines, 12 games),
  against 180-144 (+7.2%) for the rest. Inside the coded playbook since Dec 10 there were only 2 (1-1), and 3 in props
  anyway. Watch, not a filter.
- **Shadows:**
  - Gap overs: 105 graded, -21.1%. Recommendation: close it.
  - News, Dec 15-17 pre-tip: official Out 0 of 156 played, ESPN Out 5 of 119 (all 5 officially Available). Rotowire
    minutes missed by 5.16 against 4.93 for the last 10 (191); a 50/50 blend 4.77. "PhilonJr." isn't a parser bug: the
    key matched, and he was a DNP-Coach's Decision (test added).
- **Mistake #68 (coded):** the halftime note said "PHI played MEM Tuesday"; PHI's last game was Mon Dec 14 @ ORL. The
  live gate now prints each team's rest from the box (`preflight.rest_checks`, PASS-level). 212 tests pass.
- **D416 ($400):** settled lost, $0. Curry's DNP (Out at 6:30 PM; the ticket was placed at 7:56 AM) didn't matter,
  because Black and Lendeborg missed. Early Exit doesn't cover a DNP, so it saved $0.
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, props
  anyway, the fresh-absence BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-19 (Fri Dec 18: 12 NBA games; full write-up: history/reviews/2026-12-19.md)
- **Night:** no system bet, no Challenge bet. 11:47: 49 sides, 42 BLOCK. Pre-tip: 0 PASS. Bank $443.34.
  - The user's 28 "all props, no blocks" overrides went 10-16, 2 VOID: -7.08u, -$23.33 at the coded stakes. DK's prices
    expected 13.7 wins. None is confirmed placed.
  - Kept at pre-tip, 7-11; dropped, 3-5. The drops saved $6.02, but the dropped and kept lost at the same rate
    (about -27%).
  - Halftime KEEPs 3-0 (Allen, Harris, Achiuwa), +2.26u.
- **The main session's warning / cleanest labels carried no information:** 6-5 against 2-6 (19 graded; Fisher
  p = 0.35). The gate's own split gave the same answer: information BLOCK 6-5, policy BLOCK 2-7. Three "cleanest"
  picks carried information (MISTAKES #70).
- **Losses (16):** bad luck 5 (3 lost by one; Diabate benched in the 2nd half; Curry's late news, dropped), model
  error 8, process mistakes 3 (#69: Bitadze, Rollins, Ware).
- **Late line move, out of sample** (DK snapshots Dec 7-18, 11 slates):
  - After a 1+ rise by pre-tip, the morning under won 40.5% against 46.5% priced (289; 95% 35-46%). At the new line,
    52.2% against 53.2%. The Dec 7 finding holds.
  - After a 1+ fall, the under at the new line won 47.1% against 45.8% (308), about fair. The Dec 7 study's 37% didn't
    repeat.
  - Coded: `preflight.late_line_move` BLOCKs a held under whose line rose (#69). Ending the trial and extending it to
    overs is a proposal.
- **Gate record, Dec 6-18 (327 NBA pregame sides):**
  - BLOCK 102-120, -21.1% on 178 priced; Dec 18 alone, 25-35. Jalen Suggs scored 45 against a U14.5 BLOCK.
  - Fresh-absence WARN unders: 35-48 (83), -21%. Where it decided the verdict, 10-16 (26). Watch until 30.
  - Hot-run WARN overs: 7-20, all already BLOCKed.
- **Live (11 games, 379 lines):** Brier model 0.2442 against DK 0.2443, a tie. Pooled Dec 16-18 (924), the best model
  weight is exactly 0.20.
  - Coded playbook 4-6 tonight: 3 KEEPs 3-0, the 7 gate stops 1-6, and the role-changed BLOCK 0-3. Since the minutes
    blend: 11-16 (27).
  - Props anyway 4-1. Four of the five weren't shown, because the playbook had picks. Watch.
  - Six in-game exits (Miller, Poeltl, A. Mitchell, Queta, Ingram, Brooks). None was a bet player.
- **Shadows:**
  - Gap overs: 148 graded, 47.3% against a 57.1% break-even, -17.3%, every bucket. Close (pending).
  - News, Dec 15-18:
    - official Out: 0 of 273 played;
    - decisive official-vs-ESPN disagreements: official right 24 of 26;
    - 42 disagreements in all, past the 30 set before pricing.
  - Rotowire minutes are now a tie with the last 10: 5.08 against 5.06 (312). A 50/50 blend 4.84.
- **Mistakes #69-#71 (coded, 7 tests, 219 pass):**
  - #69: held-under rules at pre-tip. `late_line_move`; a WAIT is a hold, not a block.
  - #70: hand labels. `override_kind` prints "if overridden: INFORMATION BLOCK / caution only".
  - #71: no LAC @ MIA halftime snapshot (ATL @ DEN, Dec 17). `halftime plan` / `halftime gaps`, and one watcher per
    tip wave.
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, props
  anyway, the fresh-absence BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-20 (Sat Dec 19: 4 NBA games; NFL SEA @ PHI, CHI @ BUF; full write-up: history/reviews/2026-12-20.md)
- **No system or Challenge bet** (11:47: 68 sides, 58 BLOCK, 10 WARN; 0 PASS at pre-tip). Bank $443.34 (6-8).
- **Halftime KEEPs 1-1** (-0.20u, -$0.80 coded; not confirmed placed): Henderson O17.5 W (18, by half a point, all in
  regulation); Carter Jr. O9.5 L (7). Carter was variance: 35 minutes, 3 fouls, ATL by 8, 1 of 4 on his usual
  second-half shot rate. KEEPs since Dec 17: 6-1. The gate's one playbook stop (Kispert reb, role changed) lost.
- **The dropped Challenge unders:** Milton U29.5 att would have won (24) only because he was hurt with 7:15 left and
  PHI trailing (McKee threw the last 6). Allen U255.5 would have lost (296). Both drops right (N4, N14).
- **Blocks graded as if bet (92):** 43-49, -3.53u; DK expected 42.9 wins, the model 61.4.
  - NBA BLOCK 17-9 (+6.08u), the gate's costliest night of 13. 15 of the 17 wins were unders.
  - NFL BLOCK 19-31 (-7.86u); TDs 2-11.
  - Dec 6-19 NBA BLOCKs: 119-129, -15.5% (204 priced).
- **NFL pregame model vs DK (new):** every saved board, Nov 29 - Dec 19, 2,025 two-sided props: Brier 0.2844 against
  0.2466. Best blend weight 0.00 (8 of 10 slates at 0.05 or less), every stat worse, 10%+ under leans -7.9% (501),
  QB-stat unders -8.3% (107). Proposal: fit NFL's weight separately at Monday's learn. Not changed.
- **Live (4 games, 153 lines):** DK better in all 4 (0.2572 against 0.2372). Pooled Dec 16-19 (1,077) best weight 0.10,
  0.0001 better than 0.20: watch. Playbook since the minutes blend 12-18 (30).
- **Late line move (DK snapshots, Dec 7-19):**
  - Unders after a 1+ rise: 42.1% against 46.4% priced (309; Dec 19 went 13 of 20 the other way, mostly a CHI
    blowout).
  - Overs after a 1+ fall: 37.0% against 45.9% (335; Dec 19 agreed).
- **Shadows:**
  - Gap overs: 156 graded, 47.4% against 57.2%, -17.0%; six of six nights lost.
  - News, Dec 15-19:
    - official Out: 0 of 311 played;
    - decisive disagreements: official right 29 of 32 (the 3 misses were Available players who sat);
    - 58 in all.
  - Rotowire minutes: 5.16 against 5.04 for the last 10 (350). Where they differ by 5+: 6.42 against 5.40.
- **Watch:** the fresh-absence WARN where it decided is 12-17 (29), one short of 30, and Dec 19 went the other way.
  The season-base WARN where it decided: 5-12 (17).
- **Mistake #72 (coded, 4 tests, 223 pass):** the morning re-run returned at "No picks to check" before its
  ungated-live check on live-only days (Dec 17, Dec 19). No cost; `preflight.ungated_report` now always runs and
  says "all gated".
- **Not changed:** stakes, caps, model weight, bet types, the market check, LIVE_MIN_EDGE, the playbook, props
  anyway, the fresh-absence BLOCK, the late-line-move BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-21 (Sun Dec 20: 10 NBA games, 12 NFL games; full write-up: history/reviews/2026-12-21.md)
- **No system or Challenge bet** (11:47: 203 sides, 188 BLOCK, 2 WAIT, 13 WARN; pre-tip 96 BLOCK, 8 WARN, 0 PASS).
  Bank $443.34 (6-8).
- **Halftime KEEPs 2-0** (+1.54u, +$3.85 coded; not confirmed placed): Toppin O12.5 (16), Lopez O9.5 (21). KEEPs
  since Dec 17: 8-1. The three $0-stake playbook drops (Ingram, Toppin reb, Grant) all lost.
- **The dropped Challenge under would have won:** Sanders U32.5 att, 25 (+$7.56 at $9). CLE led for three quarters,
  so the trailing-QB script never came until the 4th. The drop followed N4 and N14: bad luck for the drop, not a
  mistake. The other N14 drops: 6-6 with Sanders, -0.61u; INT unders 0-3.
- **Blocks graded as if bet (216):** 101-115, +6.94u; DK expected 101.0 wins, the model 153.6.
  - NBA BLOCK 30-35 (-7.89u), a save night; pregame points unders (off) 12-20.
  - NFL BLOCK 64-72 (+16.21u), but long-shot TDs 7-25 for +11.70u; without TDs 57-47.
  - Dec 6-20 NBA BLOCKs: 149-164, -14.7% (269 priced).
- **Rain at GB** (light, before kickoff and in the 2nd quarter): 35 points against 45.5; every QB volume and yardage
  line under; pass and receiving overs 10 of 28 (DK 50%). One game, same direction as N20.
- **NFL pregame model vs DK, 11 slates (2,491 props):** 0.2808 against 0.2461, best weight still 0.00. Dec 20 (466)
  was the first big slate where 0.20 helped (0.2425 against 0.2437).
- **Live (9 of 10 games, 352 lines):** DK better in 7 of 9 (0.2604 against 0.2413). Pooled Dec 16-20 (1,429) best weight
  0.00; 0.20 costs 0.0005. 10%+ halftime unders 19-34. Playbook since the minutes blend 14-21 (35).
- **Late line move (Dec 7-20):** unders after a 1+ rise 41.1% against 46.4% (343); overs after a 1+ fall 37.5% against
  45.9% (376). Both held.
- **Shadows:**
  - Gap overs: 182 graded, 47.3% against 57.0%, -17.0%; seven of seven nights lost.
  - News, Dec 15-20: official Out 0 of 403 played; decisive disagreements official right 34 of 38 (all 4 misses
    Available players who sat; Andrew Wiggins tonight, personal reasons).
  - Rotowire minutes 4.79 against 4.76 for the last 10 (452), a tie; Rotowire won Dec 20.
- **Late scratch nobody listed:** Herro (MIL) had DK props past 20:10Z and no listing in any read, and sat. No pick.
- **Weekly learn due today:** a dry run moves the weight 0.20 to 0.10 (best fit on 475 bets, the floor) and turns NBA
  pregame rebound unders off (30 bets, -11%).
- **Watch:** the fresh-absence WARN where it decided reached 31: 13-18, -10.8% (proposal, low-medium). Halftime
  score-filter overs up 6+ went 4-0.
- **Mistake #73 (coded, 5 tests, 228 pass):** one watcher for two tip waves 30 minutes apart; WSH @ BKN has no
  halftime snapshot. `halftime due` is the coded trigger, `run` names games past the half, and `plan` says one watcher
  per row.
- **Not changed:** stakes, caps, model weight (until the learn runs), bet types, the market check, LIVE_MIN_EDGE, the
  playbook, props anyway, the fresh-absence BLOCK, the late-line-move BLOCK, the minutes blend, the wind rule, the
  injury re-check.

## Review 2026-12-21
- Graded bets: 613; model weight 0.20 -> 0.10 (best fit 0.10 on 475 bets); bankroll $443 vs peak $500 (89%) -> stakes x1.0
- OFF nba reb under: 30 bets, return -11%
- model weight 0.20 -> 0.10 (best fit 0.10 on 475 bets)

## Learning coach review 2026-12-22 (Mon Dec 21: 10 NBA games, NE @ KC; full write-up: history/reviews/2026-12-22.md)
- **No bet of any kind.** Bank $443.34 (6-8).
- **First day at the learned weight 0.10.** Staked sides at 11:47 went from 57 (what 0.20 would have staked) to 9. NBA
  pre-tip went from 77 to 15. Graded as if bet, all 20 gate sides went 6-14, -8.11u (DK expected 8.7 wins, the model
  15.0): saves.
  - The cut is structural. At 0.10 a -110 side needs about a 26% raw edge for a $1 stake, above the raw-edge BLOCKs
    (15% / 20%), so 0 of 16 NBA sides staked on the Dec 16-21 boards could pass.
  - Halftime stakes: 4 of 33 halftime-era overs keep a stake (29 at 0.20). All nine Dec 17-20 KEEPs (8-1) would have
    been $0.
  - The learn is right on calibration (live best weight 0.00 on 1,796 lines; NFL board 0.00 on 2,532; NBA BLOCKs -15.5%
    on 283), but it didn't weigh the gate's BLOCKs. Put to the user (proposal 7). Nothing changed.
- **Bench unders after a fresh absence:** the model said 78-99% (average 90%), DK 41-55%, and 6 of 15 won. The switches
  and the role and raw-edge BLOCKs caught all 15.
- **Halftime:** the 4 playbook overs at $0 went 3-1 (+1.12u). Score-filter BLOCKs 12-7 (+3.27u): up 6+ 10-4 (14-4 over
  Dec 20-21, 18 lines), down 6+ 2-3 (3-9). Playbook since the minutes blend: 17-22, -8.78u (39).
- **Live:** DK better in 6 of 10 games (0.2583 against 0.2486). Pooled Dec 16-21 best weight 0.00.
- **The `due` trigger covered all 10 games**, but fired with same-tip games 0.4-1.3 game minutes short of the window
  (snapshots at 3:29-5:17 of the 2nd) and called them separate waves. Tweaked: the row waits, but not past the first
  game's halftime.
- **Wind at KC (17-20 mph, gusts to 32):** Mahomes went under all three lines (109 yards); DeVito went over all three
  (255) in a 23-20 comeback. Passing and receiving overs hit 16 of 34 (DK 49%). The Gray O10.5 weather BLOCK was right
  (10). One game.
- **NFL board, 12 slates (2,532):** best weight 0.00; NE @ KC was the model's worst slate (0.3095 against 0.2487).
- **Late line move (Dec 7-21):** unders after a 1+ rise 42.1% against 46.5% (387; Dec 21 went 22 of 44 the other way);
  overs after a 1+ fall 37.0% against 46.0% (413).
- **Shadows:**
  - Gap overs: 210 graded, 47.6% against 56.9%, -16.4%; eight of eight nights lost.
  - News: official Out 0 of 495; decisive disagreements official right 40 of 44 (Wiggins: Available, played).
  - Rotowire minutes 4.83 against 4.76 (551); it lost Dec 21.
- **Mistake #74 (coded, 3 tests):** the Dec 20-21 pre-tip gates read the 11:47 board. One verdict changed (Poole WAIT,
  should have been BLOCK); no money. Trigger tweak, 2 tests; 235 pass.
- **Not changed:** stakes, caps, the model weight (0.10), bet types, the market check, LIVE_MIN_EDGE, the playbook,
  props anyway, the fresh-absence BLOCK, the late-line-move BLOCK, the minutes blend, the wind rule, the injury re-check.

## Learning coach review 2026-12-23 (Tue Dec 22: TOR @ WSH, DET @ OKC, DAL @ GS; full write-up: history/reviews/2026-12-23.md)
- **No bet of any kind.** Bank $443.34 (Challenge 6-8). Second day at 0.10: no 11:47 side staked. One pre-tip side,
  Topic U2.5 ast (+111, $3), was BLOCKed (role, model far from line, raw edge 38%); he had 3, so the BLOCK was right. The
  gate read the `-pretip` board (the #74 fix's first clean night).
- **The b2b list (20 Dec 21 teams, none on the slate) was harmless:** `price_board` only tests each player's own team;
  all 276 rows match an empty-list re-price.
- **Halftime (one game per row, snapshots at 3:51-4:01 of the 2nd):** the 3 playbook overs at $0 went 2-1, +1.10u (the
  $0 drops are 5-5 over Dec 20-22). Score-filter BLOCKs 2-0 (DAL up 8); up 6+ is 16-4 at the gate over Dec 20-22 (20
  lines; test at 30). Playbook since the minutes blend 19-23, -7.68u (42).
- **Live:** the model beat DK (0.2402 against 0.2519, 2 of 3 games). The pooled best weight (Dec 16-22, 1,906) moved
  from 0.00 to about 0.08, flat from 0.00 to 0.15.
- **What 0.10 dropped:** of the 0.20-staked pregame sides a 0.20 gate could pass, 1-1 at 11:47 and 2-2 at pre-tip. The
  GS bench unders with Curry newly out went 0-3 at 0.20 (the Dec 21 pattern again).
- **Late line move (Dec 7-22):** unders after a 1+ rise 42.8% against 46.5% (411; 95% 38.0-47.6%, two nights against
  it); overs after a 1+ fall 37.6% against 46.0% (428).
- **Shadows:**
  - Gap overs: 222 graded, 48.6% against 57.1%, -14.9%. Dec 22 was the first winning night of nine.
  - News: official Out 0 of 526. Coded decisive disagreements, official right 42 of 46. But ESPN was right on both
    conflicting Outs tonight (de Larrea Probable, Melton Questionable; both sat). An ESPN Out the official report didn't
    share has played 16 of 20.
  - Rotowire minutes: 4.78 against 4.73 (581); Rotowire won Dec 22 (3.77 against 4.05).
- **No new mistakes, no code changes, 235 tests pass. Nothing changed** (stakes, caps, weight, bet types and every
  BLOCK as on Dec 22).

## Learning coach review 2026-12-24 (Wed Dec 23: 15 NBA games; full write-up: history/reviews/2026-12-24.md)
- **No bet of any kind.** Bank $443.34 (Challenge 6-8). Third day at 0.10: 5 sides staked at 11:47 and 9 at pre-tip, all
  BLOCK. The gate read the `-pretip` board. As if bet, the 11 distinct sides went 5-6, -1.18u. Vucevic, Bona (pts),
  Porter Jr. and Gordon lost on role or history misreads the BLOCKs named.
- **Halftime trigger, first multi-game rows:** 15 of 15 games. Rows 2 and 3 fired at the first halftime with the slow
  game 1:34 and 0:25 short (HOU @ PHI 5:34, TOR @ MEM 4:25). No game was lost and no false wave warning printed.
- **Halftime:** the playbook overs at $0 went 2-0, +1.60u (McDaniels, Toppin). The $0 drops are 7-5, +0.82u over Dec
  20-23, and the playbook is 21-23 since the minutes blend (44).
  - Score-filter BLOCKs went 15-7: up 6+ 11-3 (all three losses by one), down 6+ 4-4.
- **Score filter, up 6+, at its test size:** 34 gate lines, 27-7, +16.10u. Hit 79% (95% 63-90%) against a 54% break-even;
  return +47% (95% +24% to +73% by team-game).
  - The original sample (Nov 25 - Dec 8) had all overs up 6+ at -9% (373), and the same kind of line 15-17, -13% (32).
    Pooled it's +18%, and the interval crosses zero.
  - Proposed to the user as BLOCK to WARN (#9, low-medium confidence). Every line was a $0 stake at 0.10. Down 6+:
    7-13, -37% (20).
- **Live:** model 0.2453 against DK 0.2440 (558). Pooled best weight Dec 16-23 about 0.17 (2,464), flat from 0.10 to 0.25.
- **What 0.10 dropped:** a 0.20 gate could have passed 3-2 at 11:47 and 3-0 at pre-tip (+4.81u, other BLOCKs not
  re-run), plus +1.60u at halftime.
- **News:** the 8 official "Available" non-players were 7 two-way / G League rows (printed that way on the report) and
  one end-of-bench player. Not a data error.
  - Without the G League rows, Available played 64 of 69 and official Out 0 of 454 (0 of 293 rotation players). The
    grade now prints the split.
  - ESPN beat official Questionable on 3 of 4 Outs (Poeltl, Gillespie, Biberovic sat; Draymond played).
- **Rotowire minutes:** 4.91 against 4.71 (745), now worse than the last 10. The blend is 4.2% better.
- **Late line move (Dec 7-23):** unders after a 1+ rise 43.1% against 46.4% (469); overs after a 1+ fall 37.6% against
  46.0% (484).
- **Shadows:** gap overs 269 graded, 48.7% against 57.2%, -15.1%; nine of ten nights lost.
- **No new mistakes.** Reporting change in `newsfeed.grade` (G League split), 3 tests; 238 pass. **Nothing changed:**
  stakes, caps, weight, bet types and every BLOCK as on Dec 23.

## Learning coach review 2026-12-25 (Thu Dec 24: TNF HOU 17 @ PHI 13, rain; no NBA; full write-up: history/reviews/2026-12-25.md)
- **No bet of any kind.** Bank $443.34 (Challenge 6-8). All 27 staked sides BLOCK (12 at 11:47, 15 pre-kick, on the
  right boards, `--wx PHI` both times). As if bet the 20 distinct sides went 6-14, +2.07u; without TDs 5-13, -8.93u
  (DK expected 9.0 wins, the model 16.2).
- **Rain killed the passing:** QB volume overs 0 of 6, passing and receiving overs 7 of 30 (DK 47%), rushing overs 6 of 8.
  The weather BLOCK's sides went 3-12; since Dec 13 7-15, -8.58u (22). Board-wide in the 10 weather homes since Dec 6,
  passing and receiving overs hit 45.1% (366) against 54.4% elsewhere, with DK pricing them alike.
- **Bigsby's lead-back lines:** a split backfield (12 carries, 69 yards). The model's 97-100% unders went 3-3, DK's 3.0
  expected; Dillon's yards unders 0-2. The model has no usage shift for a fresh RB1 absence; the line-vs-season and
  model-vs-line BLOCKs caught it.
- **QB change:** McKee priced from October starts with no weather; every McKee over BLOCKed (0-4 as if bet). QB-change
  sides since Dec 6: 12-15 (27); the QB's own lines 0-5, receivers and backs 12-10.
- **NFL model vs DK:** 2,593 props, 13 slates, best weight 0.00 (bootstrap 0.00-0.05). Dec 24 its worst slate.
- **What 0.10 dropped:** a 0.20 weight stakes 63 NFL sides; a real 0.20 gate BLOCKs all 63. Cost $0.
- **Data after the container move:** the rebuilt NBA cache matches the history (454 pick finals, 456 gate sides); six
  later ESPN stat corrections flipped two calibration lines and no pick. **MISTAKES #75:** the Dec 11 #33 clean-up
  untracked 82 dated boards "kept locally", and the move lost them; two running records changed silently (NFL sample
  2,532 to 1,766 props, NBA BLOCK record 3 prices). Restored from history and tracked; a hygiene test now fails if a
  dated board is untracked. 240 tests pass.
- **Nothing changed:** stakes, caps, weight, bet types and every BLOCK as on Dec 24.

## Learning coach review 2026-12-26 (Fri Dec 25, Christmas: 5 NBA, 3 NFL; full write-up: history/reviews/2026-12-26.md)
- **No bet of any kind.** Bank $443.34 (Challenge 6-8). All 29 staked side-rows BLOCK (20 at 11:47, 9 pre-tip, right
  boards). As if bet the 21 distinct sides went 3-17, -14.17u: NFL 1-17 (TDs 0-9; the rest 1-8, DK expected 4.3 wins,
  the model 7.5), NBA 2-0. The NFL losses were old roles the market had (Kyren Williams behind Corum, Jonnu Smith with
  Kraft out, Harvey's bigger share), all caught by line-vs-season / model-vs-line BLOCKs.
- **Chicago wind (--wx CHI):** passing and receiving overs 11 of 37 against DK's 51%; Caleb Williams 120 yards. Weather
  homes since Dec 6: 43.7% on 403 props against 54.4% elsewhere, 8 of 11 games under DK's price. No staked side needed
  the rule at 0.10; at 0.20 it would have stopped 7 receiving overs (3-4).
- **Halftime:** 5 of 5 games. Bassey's $0 playbook over lost (BLOCK right: 1 more minute). Score-filter lines 0-7
  (three by one). Up 6+ now 39 lines, 27-12, +28% with a team-game interval of -1% to +57%: decision 9 down to low.
  Down 6+ 22 lines, -43% (interval below zero).
- **Live model:** DK better in 4 of 5 games (0.2708 against 0.2520). Pooled 2,677 lines: model alone 0.2533, DK 0.2444,
  best blend 0.13. **NFL board:** 2,756 props, 14 slates, best weight 0.00 (bootstrap 0.00-0.05).
- **Is there an edge? No bucket shows one.** 599 graded logged picks, -3.4% (95% by night -11% to +3%). Live +0.8%
  (-8% to +9%, 303), "under" picks +2.4% (-11% to +21%, 85), NFL +0.9% (-20% to +19%, 145): none can be told from zero or
  from the -4.5% vig drag. "Pregame" picks -20.8% (-29% to -10%, 112) are the one clear result, and it's a loss. A +3%
  edge needs about 3,800 picks to show against zero. The gate's NBA BLOCKs lost -14.9% on 297: it filters out the model's
  worst ideas, it doesn't find winners. No pick has cleared the gate since the weight fell to 0.10 (Dec 21).
- **No new mistakes, no code change, 240 tests pass. Nothing changed:** stakes, caps, weight, bet types and every BLOCK
  as on Dec 25.

## Dec 27: user OK on decisions 1-9, and the DK-lag test
- Applied: gap-overs shadow closed; official injury report as a WARN; held overs whose line fell 1+ are a BLOCK; pregame
  NFL weight 0.00; a fresh absence BLOCKs an NBA pregame under. Kept: 0.10, no Rotowire minutes, the up-6+ BLOCK (RULES Dec 27).
- DK against Pinnacle (1%+ edge, 330 bets): -5.5% (-15.5% to +5.8%), the same as every prop's better side (-5.3%). NBA
  +2.2%, NFL -20.2%. Against 3+ US books at 1%+: +7.6% on 98, -17% to +35%. Not a bet; re-run at 300
  (history/analysis/dk-lag-2026-12-27).

## Learning coach review 2026-12-27 (Sat Dec 26: 8 NBA, 2 NFL indoors; full write-up: history/reviews/2026-12-27.md)
- **No bet of any kind.** Bank $443.34 (Challenge 6-8). As if bet, the 34 distinct gate sides went 13-19, -6.52u (2 VOID;
  DK expected 14.5 wins, the model 26). BLOCKs 11-19, -9.18u; the two 11:47 WARN-only sides 2-0. NFL 12-16, NBA 1-3.
  - The losses were old roles the market had: Riley in George's spot (24 and 9), Perine with Chase Brown out (20 for 137),
    Dulin, Rachaad White, Taylor's catches. All BLOCKed. #76's stale board would have passed two Perine unders ($10 lost).
- **Halftime:** 8 of 8 games. Playbook overs at $0 went 4-3, +0.60u; the $0 drops are 11-8, +1.42u (19) and the playbook
  since the minutes blend 25-27, -6.48u (52). Score filter, up 6+: 43 lines, 30-13, +29% (+2% to +55% by team-game), +11%
  with the build sample (-11% to +34%). Down 6+: 8-15, -37% (23). Both stay BLOCKs.
- **Live model:** 0.2513 against DK's 0.2433 (287). Pooled Dec 16-26, 2,964 lines: 0.2531 against 0.2443, best weight
  0.14; 0.10 scores the same. No drift.
- **NFL model vs DK:** 2,885 props, 15 slates, best weight 0.00 (0.00-0.05). NFL BLOCKs Dec 19-26: 100-155, -17.70u.
  NBA BLOCKs Dec 6-26: 162-183, -46.58u on 301 priced.
- **News:** official Out 0 of 735 played; ESPN Out 26 of 573; ESPN Out with the official report playable 23 of 33; clear
  disagreements, official right 53 of 59.
  - **ESPN's own note splits its "Out":** with "questionable / probable / doubtful" in the note 22 of 34 played (18 of 22 at
    15+ minutes); otherwise 4 of 539, all four on day-old notes.
  - **It doesn't make prices better.** Re-pricing 11 nights with the official list changed 175 props (15 team-games): average
    miss 2.619 to 2.635 (-0.009 to +0.039). By ESPN's note: 177 props, 2.589 to 2.601 (-0.014 to +0.035). One staked side
    flips in 11 nights, a bet type that's off. On Dec 26 it moved 52-55 props by up to 1.4 and no side. The official report
    stays a WARN; re-test at 30 team-games.
  - Fresh 25+ minute "Outs" (the new BLOCK's trigger): 1 of 67 played, with a soft note.
- **Rotowire minutes:** 4.98 against 4.67 for the last 10 (870).
- **No new mistakes, no proposals, no code change. Nothing changed:** stakes, caps, weights, bet types and every BLOCK as
  set on Dec 27.

## Review 2026-12-28
- Graded bets: 613; model weight 0.10 -> 0.10 (best fit 0.10 on 475 bets); bankroll $552 vs peak $552 (100%) -> stakes x1.0
- No changes: not enough new evidence.

## Learning coach review 2026-12-28 (Sun Dec 27: 12 NBA, 9 NFL; full write-up: history/reviews/2026-12-28.md)
- **Fun-mode bet 1 won:** Durant U3.5 ast (3), $111 at -102, bank $552.16 (7-8). Process right (fair 51.8% then 51.9%
  against 50.5% paid). The user hasn't confirmed the bet or the price. The two picks it replaced would have won too (Clingan
  U11.5 reb: 10; Hart O4.5 ast: 6); both drops were right. The two shortlists as if bet: 3-5 and 7-7.
- **As if bet, the 12 model sides went 4-6, -2.10u** (2 VOID), all BLOCK. Five of six losses were old roles the market had.
  The fresh-absence BLOCK's first night: 2-2. NBA BLOCKs Dec 6-27: 166-189, -48.82u on 311 priced (fun-mode sides left out).
- **Three mistakes, no cost, all coded (268 tests pass):**
  - **#79: the injury-source record graded players a source had already dropped.** ESPN "Out" really played 17 of 647, not 30
    of 661; clear disagreements, official right 15 of 18, not 55 of 62 (13 of 14 when decision 2 was made, not 51 of 55).
    ESPN "Out" with a note that agrees: 0 of 618; with a questionable-type note 17 of 29. The pricing tests never used those
    rows. **This replaces every earlier ESPN count in this log.** Decision 2 (WARN only) stands.
  - **#80: the over WAIT for a returning teammate went quiet once he was cleared.** New WARN `cleared teammate`. DK prices
    these returns: overs 48.6% against 49.4% (1,452 props, 85 team-games).
  - **#81: the official-report WARN named a traded-away player** (Hachimura) as a teammate.
- **Halftime:** 12 of 12 games. Playbook overs at $0 went 4-4, -0.50u; since the minutes blend 29-31, -6.98u (60). Score
  filter up 6+: 52 lines, 36-16, +27% (+4% to +50%), +12% with the build sample (-8% to +32%). Down 6+ reached 30: 11-19,
  -33% (-69% to -1%); that BLOCK is right.
- **Live model:** 0.2484 against DK's 0.2406 (446). Pooled Dec 16-27, 3,410 lines: 0.2525 against 0.2438, best weight 0.14.
- **NFL model vs DK:** 3,235 props, 16 slates, best weight 0.00 (0.00-0.05).
- **Rotowire minutes:** 5.00 against 5.30 last night (113), 4.98 against 4.74 pooled (983). Stays out.
- **Official list in pricing:** 200 props, 17 team-games, average miss 2.602 to 2.620 (-0.005 to +0.037). Re-test at 30.
- **News-speed test, day 1:** 16 items, 192 of 240 credits, T1 3-2 (5), T2 17-18 (35). Mechanics sound; one stale starting
  status (Grayson Allen, no bet from it) and one ruling just before the watch began (Naz Reid). No conclusion.
- **No proposals. Nothing loosened:** stakes, caps, weights, bet types and every BLOCK as set on Dec 27.

## Dec 28 (pick-auditor, 16:40Z)
- **#82: fun mode quoted a Pinnacle-only fair number as "the other books"** (Clingan Dec 27, Goodwin Dec 28; no bet affected). The shortlist and ledger
  text now name the source. Label only: the pick rule, stakes and BLOCKs are unchanged. 269 tests pass.
- **#83: the gate judged the second fun-mode shortlist on 95-minute-old prices.** It now WARNs when DK has moved since the board and redoes the market
  check at the new price. Never lifts a BLOCK. 270 tests pass.
- **DK moving alone isn't a lead on the other books** (saved snapshots to Dec 27). When DK agreed with the market, moved 3+ no-vig points while the others moved
  1 or less, and ended up the cheaper side: 110 props went 55-55 (50.0%) against 50.5% at DK's price. By the last snapshot DK had come back 1.3 points
  and the others hadn't moved (77). DK moves of 4+ points: 54 of 121 (44.6%) against 50.5%, within noise. No edge either way.

## Learning coach review 2026-12-29 (Mon Dec 28: 4 NBA, NYG @ DET; full write-up: history/reviews/2026-12-29.md)
- **Fun-mode bet 2 lost:** White O14.5 pts (12), $138 at -105, bank $414.16 (7-9). Bad luck, not a mistake: 33 minutes, 4 of 10
  shooting. The price wasn't good either: fair closed at 50.5% against 51.2% paid (-0.7 points; it was +1.7 at the pick), DK's
  own close 46.9%. DK moved first and the other books followed. One bet, no rule change.
- **Fun mode's edge doesn't last to the close** (23 saved days, Dec 4-28; analysis/review-2026-12-29/fun_linevalue.py): 111 sides
  averaged +0.5 points at the pick, -0.3 at the last snapshot (-0.6 to +0.1), -1.5 against DK's own close. Every side at DK's
  price: -3.2. So it halves DK's cut or better, and has no edge, as fun mode says.
- **The hot-run WARN says nothing about DK's price:** 1,911 overs with the last 5 at 1.15x+ the season hit 47.8% against
  DK's 49.2%, the same gap as everyone else's. It stays a check on our own model (its model overs: 12-28).
- **Mistake #84 (coded, 4 tests):** a halftime watcher started too early ran out before the half; caught by hand. New
  `halftime watch` and `start_from`.
- **As if bet:** 1 model side, 1-0 (BLOCKed). Shortlists 3-4 and 2-4. NBA BLOCKs Dec 6-28: 167-189, -47.99u on 312 priced.
- **Halftime:** 4 of 4 games, no playbook over. Score filter at $0 went 4-1: up 6+ is 38-16 on 54 (+30%), down 6+ 13-20 on 33 (-29%,
  interval now -62% to +1%). Live model 0.2398 against DK's 0.2379 (152); pooled 3,562 lines, best weight 0.15 (0.00-0.33).
- **NFL model vs DK:** 3,270 props, 17 slates, best weight 0.00 (0.00-0.05). **Rotowire minutes:** 4.96 against 4.73 (1,026).
- **News-speed test, day 2:** one item, no paper bet. It missed Kuminga (34 min), ruled out at 20:00Z, before the watch began.
  Second day in a row (Naz Reid). Proposed: start the watch with the 11:47 run.
- **Nothing loosened:** stakes, caps, weights, bet types and every BLOCK as set on Dec 27.

## Learning coach review 2026-12-30 (Tue Dec 29: 9 NBA; full write-up: history/reviews/2026-12-30.md)
- **Fun-mode bet 3 won:** Suggs U5.5 ast (3), $104 at -117, bank $503.05 (8-9). Fair closed at 54.7% against 53.9% paid (+0.8 points; +0.9
  at the pick), DK's own close 50.5%. The three bets average +0.5 at the close.
- **Fun mode's edge at the close,** 24 saved days: 113 sides, +0.5 points at the pick, -0.2 at the last look (-0.6 to +0.1). Shortlists as
  if bet 1-1 and 7-7. The held sides went 5-2, the rest 2-5: one night.
- **Halftime score filter, up 6+, the agreed re-test (66 new lines):** 45-21, +24.8% (+3.5% to +46.8% by team-game; -4% to +48% by night). After
  the bar was set 18-9, +19.6% (27). With the build sample 60-38, +12% (-6% to +32%). Every graded line since Nov 25, with Dec 10-19, which
  earlier pools left out: 103-60, +16.4% (163; +2% to +30%). Not one night or one team. Up 6-14: 31-10 new, 67-32 in all. Up 15+: 14-11 and 36-28,
  about even. The coded stake is $0 on all 66. **Proposed, not changed:** BLOCK to WARN for up 6-14 only.
- **Score filter, down 6+:** 18-23, -20% (41); every graded line 53-47, -2% (100). Not the trap the Dec 28 review called it; the BLOCK stays.
- **Playbook overs at $0:** 4-2; since the minutes blend 33-33, -5.79u (66 of 100).
- **Live model:** 0.2371 against DK's 0.2432 (360), its best night. Pooled 3,922 lines: best weight 0.21 (0.02-0.39), 0.10 scores the same. Threes
  run 1.08x the projection (1.01-1.16; 1,044): `LIVE_CAL` 0.93 looks too low, but the refit's gain still touches zero. Watch list.
- **Mistake #85 (coded, 2 tests):** a live pick got a pregame "Questionable" WARN about a teammate already on the floor.
- **`halftime watch`, first live use:** 4 rows, 9 of 9 games, about 30 minutes to spare. A wait in front of it uses up its 2 hours: the plan's note says so.
- **News-speed test, day 3** (first with the 11:47 AM start): 15 items, 6 before the old start, all matching the official report. T1 4-5, -9.5% (9);
  T2 35-29, +3.7% (64); close vs price -2.0% on both.
- **Sources:** official Out 0 of 931, ESPN Out 17 of 722, clear disagreements 16 of 19. Rotowire minutes 4.96 against 4.74 (1,115).
- **Nothing loosened:** stakes, caps, weights, bet types and every BLOCK as set on Dec 27.

## Dec 30 variability study (user request; history/analysis/variability-2026-12-30/findings.md)
- 35,295 player-games, three seasons, 9,676 DK lines. Game-to-game swings are mostly counting luck (71% in points, 86% in threes) and minutes.
- **Signals that predict the next game:** starting or not, teammates out, minutes and volume trend, a little recent form. All together they
  cut 1-5% of the error left after his own average. Opponent is near zero. Home and past games against the team are zero.
- **None beat DK** (52 tests, 0 under the bar; combined -2.3% on 736 walk-forward). Cleared the line 5 of 5: over 49.8% v 53.0% priced, -11.7% (285).
- **Floors and ceilings work** (`sportsedge/ranges.py`, information only): floors said 86%, hit 85% (4,750).
- **Live points spread is too narrow** (0.05, measured 0.13): 65%+ sure on points said 73%, hit 50% (725). Fixed Dec 31 with the new projection (user OK).
- Watch: rebounds overs -12.6% v unders -0.5% (2,588, every line); threes overs from the study projection (about 90, one of 16 slices).

## Dec 31: the new NBA projection (user OK Dec 30; history/analysis/projection-2026-12-31/findings.md)
- 8,633 DK lines, 32 nights: squared error down 3.0% points, 3.4% rebounds, 2.2% assists, 2.2% threes; log loss down in all four. DK still better.
- Points: sure (65%+) on 221 lines instead of 638, and those still hit only 43-44%. Best weight against DK: 0.
- **Watch, not a change:** rebounds and threes are now close to DK (best weight 0.35 and 0.40, picked in-sample).
- **Watch, not a change:** overs on a hot run plus an injury boost hit 56.4% on 195 lines, against 48.6% on 109 in the Dec 14 study.
- Lesson: build "tonight" and the training history with the same function and test that they agree. It caught a small look-ahead.

## Learning coach review 2026-12-31 (Wed Dec 30: 6 NBA; full write-up: history/reviews/2026-12-31.md)
- **Fun-mode bet 4 won:** Queta U11.5 pts (11), $126 at +103, bank $632.83 (9-9). Fair closed at 51.0% against 49.3% paid (+1.7 points; +0.8 at the
  pick); DK went from +103 to -107. The four bets average +1.2 at the pick and +0.8 at the close; the rule on 113 saved sides, -0.2.
- **Mistake #88 (coded, 3 tests):** three DK names never matched the box score (Bub Carrington, Herbert Jones, Ronald Holland), so nothing checked or
  could grade them. Carrington was third on the shortlist. Such a name is now a WAIT, and pricing prints it.
- **Mistake #87 (coded, 2 tests):** the finished fun-mode bet stayed open until the user asked.
- **Overs on teams up 6-14, first night of the $0 caution:** 2-1. New lines 33-11, +40.0% (44 of 100; +17% to +64% by team-game). Down 6+ 19-25 (44).
- **Playbook overs at $0:** 1-1; since the minutes blend 34-34, -5.88u (68 of 100). Duren O10.5 (#86) had 12 in 16 minutes: the limit was real, the over won.
- **Live model:** 0.2497 against DK's 0.2412 (226). Pooled 4,148 lines: best weight 0.20 (0.00-0.37). Threes 1.09x the projection (1,106).
- **Rotowire minutes averaged with the last 10** miss by 4.56, against 4.78 and 4.94 alone (1,167), but add nothing to the new projection: log loss
  -0.0001 (-0.0024 to +0.0020), 2,228 lines, 15 nights. Lesson: a better minutes number isn't a better projection when the projection already has the reason.
- **News-speed test, day 4:** T1 4-6, -18.6% (10); T2 47-45, -2.9% (92); close vs price -1.1% and -1.6%.
- **Sources:** official Out 0 of 980, ESPN Out 17 of 759, clear disagreements 18 of 21 to the official report.
- **Nothing loosened, no proposals.** The new projection prices its first boards today.

## Learning coach review 2027-01-01 (Thu Dec 31: 9 NBA; full write-up: history/reviews/2027-01-01.md)
- **Fun-mode bet 5 won:** Flemings O3.5 reb (5), $158 at +118, bank $819.27 (10-9). The other books said 46.7% against 45.9% paid at the pick, 44.8% at
  2:30 PM (-1.0 points). The five bets average +1.1 at the pick and +0.4 at the last look; the rule on 121 saved sides, -0.2.
- **New projection, day 1 (382 of 2,000 lines):** log loss 0.690 new, 0.715 old, 0.683 DK; better than the old one in all four stats and 7 of 9 games. Too early.
- **Overs on teams up 6-14:** 1-2. New lines 34-13, +35.2% (47 of 100; +13% to +58% by team-game). Up 15+ 16-12, +1% (28). Down 6+ 19-27, -25% (46).
- **Playbook overs at $0:** 2-2; since the minutes blend 36-36, -6.06u (72 of 100).
- **Live model:** 0.2537 against DK's 0.2422 (361), a poor night. Pooled 4,509 lines: best weight 0.18 (0.00-0.35). A threes refit clears zero for the
  first time (-0.0034, -0.0066 to -0.0003; 1,199 of 1,500 lines), still behind DK. Wait.
- **Mistake #90 (coded, 11 tests):** the minutes-limit BLOCK skipped II and III names (Trey Murphy III), and the official-report check missed DK's three
  spellings. Lesson: a name fix has to reach every lookup, so one list now feeds both keys.
- **News-speed test, day 5:** T1 4-10, -41.8% (14); T2 61-66, -9.1% (127); close vs price -0.3% and -1.9%.
- **Sources:** official Out 0 of 1,046, ESPN Out 18 of 816, Questionable 57 of 107, ESPN Day-To-Day 62 of 132. Rotowire minutes 4.93 against 4.75 (1,267).
- **Nothing loosened, no proposals.**
