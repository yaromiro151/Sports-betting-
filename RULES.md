# Prop rules bank

The working rules for NBA prop cards. Every rule here was earned by a graded result, and the
season doc (NBA Props Card) holds the full write-ups. Bet logs live in `history/dk_bets.csv`.
Update this file whenever a night's grading confirms, breaks or adds a rule.

_Last updated: Nov 25, 2026 (after grading Nov 24: 19 NBA bets, $749 staked, $2,994.70 paid, +$2,245.70)._

## Core rules (each confirmed again on Nov 24)

1. **Center/star rebounds are the backbone**, set one rung below the average. Nov 24: 5 of 7
   (Franz 6+ and 8+, Carter 9+, Ausar 8+, Dybantsa 7+ hit). Both misses broke a rule: Reed 8+ was
   above his 6.8 average, and Jokic 12+ was on a favorite that lost by 19.
2. **No wing or guard rebounds.** 0 of 3 (Suggs, Black, Gordon 5+).
3. **Threes only from high-volume shooters** (7+ attempts a game) at rungs they clear most nights.
   Low-volume threes: 0 of 3 (Hauser twice, Jenkins). Even high-volume shooters miss on stretched
   rungs (Bane 5+, Murray 4+).
4. **Assists only from the primary handler.** (Exception that worked: a role player's trend-ticket
   assists at his floor, like Queta 2+ and Braun 3+, both hit.) Secondary handlers and bigs went 1 of 4 (Pritchard,
   Kyshawn George, Black missed). Gafford 4+ and 5+ assists missed too.
5. **No steals or blocks, ever.** 0 of 4 on Nov 24 (Murray 2+ steals twice, George 2+ and 3+,
   Jokic 1+ block).
6. **Back a healthy star's points against a bad defense.** Tatum 25+/26+, Davis 20+ and George
   18+ hit. The misses were all Denver stars in an upset (rule 9).
7. No leg on more than 2 tickets; 4–6 legs a ticket.
8. Questionable stars are swaps, not legs. Check the injury report again within 30 minutes of
   tip (Cade was scratched at 6:36pm for a 7pm game).

## New / adapted rules (from Nov 24)

9. **Underdog-upset check (new).** When the game model makes the underdog 4+ points closer than
   the DK spread, don't stack the favorite's star overs. Nov 24: the model had DEN -3.7 against
   DK's -8.5 and flagged Dallas ML at +251. Dallas won 120-101, and Denver star overs went 0 of 8.
10. **Live role-player ticket (adapted).** Role-player points stay off pregame cards. They're
    allowed **live**, once the game script is clear, at low rungs (at or under the player's recent
    floor), for the team in control. Nov 24, Dallas role players live: 13 of 17, including both
    winning tickets ($1,350 and $960). The rungs above their recent form (Martin 15+ and 18+)
    missed, while 12+ and lower hit.
11. **Unders are singles, not parlay legs (adapted).** An overpriced over is a reason to skip the
    over, not to put the under in a parlay. Unders went 4 of 10 as legs (Trae, Queta, Pritchard,
    Carter and Flagg unders lost).
12. **Tough-matchup assists drop a rung.** Franz 7+ assists missed against Detroit, the #3
    assist defense, but Franz 6+ assists (one rung lower) hit on the same night. Against a top-5
   assist defense, use one rung lower or skip it.

## Model notes
- Prop model: `sportsedge/props.py` (negative binomial on verified ESPN box scores). The rules
  above are applied in `apply_rules` where they can be checked automatically.
- Game model: `python -m sportsedge card` gives the spread view that rule 9 uses.

## NFL rules (started Nov 25, 2026; ungraded until Week 12 settles)

1. **Volume only:** starting QBs (25+ attempts), RBs with 12+ carries, receivers with 6+ targets.
   No backups or gadget players, even with big model edges (those are thin samples).
2. **Wind:** outdoors at 20+ mph, no passing, receiving-yards or reception overs. Rushing overs
   and passing unders are fine. Check the forecast on game day; domes and closed roofs don't count.
3. **Upset check (NFL version):** when the game model makes the underdog 4+ points closer than the
   spread, skip the **favorite's rushing** overs (a trailing favorite throws more and runs less).
4. **A main-line edge of 15% or more means missing news** (role change, injury, weather), not a bet.
5. **Anytime TDs and unders are singles**, never parlay legs. Unders only when the hit rates agree.
6. **Questionable QBs put their whole passing game on the swap list** (e.g. Darnold, Week 12).
7. Re-check inactives 90 minutes before kickoff (NFL inactives come out then).

### NFL lesson, Nov 26 (PHI 39, DAL 38 after trailing 21-3)
8. **A big lead by a bad defense is not safe.** Dallas (29th in points allowed) led 21-3 and lost.
   Live player props still went 11-4 (Javonte carries/yards, Lamb, Saquon unders), but the projected
   final was badly wrong. When the leading team has a bottom-5 defense, add the **trailing team's
   WR1 over** live (DeVonta Smith went 11-200-2) instead of assuming the trailing offense is dead,
   and don't fade the leading QB's yards: the shootout keeps him throwing.
9. **Live NFL: carries and attempts are steadier than yards.** Bet volume first (Javonte 21+/22+
   carries hit easily), yards second.

## Nov 25 NBA grading (pregame card 1-4, fair bets 1-5, live overs 16-29, live unders 6-14)
13. **Rule 10 confirmed hard: live bench players on the team in control, low numbers.** Spencer
    10+ and 1+ three, Sheppard 6+, Melton 6+ ast, Monk 3+ ast, Cissoko 8+, Camara 7+, Ty Jerome 7+
    ast, Wells 18+: about 9 of 10.
14. **No live points unders on starters.** 3 of 10 (Brandon Miller scored 35 against U25.5, Herro
    28 against U18.5, Bam 17 against U12.5). Scorers who start cold usually catch up; the live
    model leaned too hard on the cold start.
15. **Live star points overs off a hot start are a coin flip** (about 4 of 9: Harden, Sabonis,
    McDaniels hit; Durant, Lendeborg, Podziemski, Keegan Murray, Scoot missed). Small stakes only.
16. **Pregame threes overs on main lines missed** (Brunson 3+, Harden 3+). Use them only on the
    "rung below" ladder price, not the main line.

## Nov 27 NBA grading (pregame card 0-5, Knicks extras 2-2, unders 3-1, live overs 15-26, live non-points unders 4-9)
17. **No forced cards.** Friday's card was built mostly on role-change stories and near-fair prices
    (only one model edge) and went 0-5. When the board has fewer than 3 rules-approved edges, cut
    the card to 2-3 legs or play singles only.
18. **Live "needs 1-2 with time left" legs are the most reliable live bet** (Klay 6+ ast, Barlow 8+,
    Camara x2, Clingan, Turner, Brooks, Avdija, Queta, Zubac all hit). Live bench overs that need
    4+ points went poorly on Friday (Conwell, Shead, Hauser, Goodwin, Bassey missed).

## Nov 28 NBA grading (card: 3 voids from late scratches, 0-4 on the rest with two misses by 1; unders 2-2; live overs 17-28, live non-points unders 8-12)
19. **Re-check every card leg 30 minutes before tip.** AD, Diabate and Giddey were all late scratches
    on Saturday. DraftKings voids those legs, but the card loses its best pieces.

## Track record check, Nov 29 (auto-graded, 130 picks: `python -m sportsedge record`)
- **NFL props: 13-9, +2.8 units (+13%).** Keep going.
- **NBA: 50-58, -15.6 units (-14%).** The leaks are clear:
  - **Pregame NBA points overs: 19 of 48, -26%.** Stop betting pregame points overs unless the
    edge holds after the usage layer AND the hit rates agree (last 10 at 60%+).
  - **Threes overs: 3 of 12, -48%.** No threes overs pregame.
  - **Rebounds (59%, +8%) and assists (57%, +3%) are the only NBA props making money.** Build NBA
    cards from rebounds and assists first.
  - Live overs are about break-even (+3%); live unders are losing (-16%). Live unders only when
    the player needs to stay at what he has (e.g. 0 threes, a center under on boards).
- **Staking:** stakes now come from `sportsedge/staking.py` (quarter-Kelly on a probability shrunk
  halfway to the market, capped at 2% of bankroll for singles and 1% for parlays).
- **Usage layer:** `sportsedge/usage.py` boosts teammates when a regular is out (60% of the
  theoretical share, capped at +25%, blended with games-without evidence).

## Nov 29 lessons (learning review, 270 graded bets)

- **NBA rebound overs are OFF** (50 bets, -10%; live reb overs went 17 of 41 today). Rebounds only when the player needs 1 more with 8+ minutes left.
  - **Updated Dec 6 (user decision): live rebound overs needing 2+ are back ON** when the calibrated live
    probability clears the 10% live edge. Calibrated snapshots show 2+-needed sides at 33-23 (+8.3 units, 56 sides),
    but that is in-sample and logged bets were 25-23. Trial: re-judge at 30 logged bets; switch off if under 50%.
    Pregame rebound overs are still OFF.
- **NBA live assists are the best live bet** (18 of 28 today, +4.8 units). Primary handlers and bench guards in a close game first.
- **NFL live: catches beat yards.** Live catch overs 5 of 7; live yardage overs 6 of 14. Bet volume (catches, carries, attempts), not yards.
- **Pregame unders went 6 for 6** (Fox x2, Graves, Murray, Geno INT, Brissett TDs). Keep them as singles.
- **Trust DraftKings more:** model weight 0.50 -> 0.40 (best fit on 132 bets with a model probability).
- Grading fix: picks from unfinished games now wait instead of being voided; NFL grades from ESPN box scores when nflverse is a day behind.
- **Missed: Jerry Jeudy, SNF.** He averaged 3 targets and 2 catches, so the model leaned under on his catches, and the low-volume flag blocked his 30+ yds over (+7% edge). He had 4 catches for 66 yds by halftime. The miss: Watson's attempts had climbed to 36, 39, 40, but each receiver was priced only from his own history. To do: lift receiver volume when his QB's recent attempts run well above his season average, and let a positive-edge yards over through the low-volume flag when the QB trend backs it.
- **Late-starter trap (Dec 2):** when a starter is ruled out, the player who replaces him gets a DraftKings line far above his history (Kobe Sanders 9.5 pts with 0 of 10 over; Beringer 8.5 reb with 1 of 10). The model's huge "under edge" there is backward-looking and wrong: the market knows he starts. No unders on a likely replacement starter.
- **Bug fixed (Dec 2):** usage factors need ESPN team names (`usage.NBA_TEAM_NAMES`, "LA Clippers"), not the Odds API names; Clippers injuries were being missed.
- **Hot scorers stop passing (Dec 2, from the user):** Wagler had 15 pts in 11 minutes at the half and finished with 29 pts but only 4 assists; his 5+ ast leg missed by one. The live model now measures each player's scoring "heat" (tonight's points per minute vs his season rate, 8+ minutes and 10+ points). At 1.5x or more, his remaining assist projection is cut (by 1/sqrt(heat), at most 40%), and live output shows `hot`. Wagler's 5+ ast drops from 38% to 24%: no bet at +160. Don't bet a hot scorer's assists; his points and threes are the live side. _(Resized Dec 3 by the learning review: now a flat 10% cut on top of the general live assist calibration; Wagler comes out about 31%, still no bet. See below.)_
- **Big halftime leads (Dec 2):** Garland played only 20 minutes (he left injured; Early Exit protection covered that leg, so this is about blowouts in general, not him). With a 20+ lead from halftime on, starters' remaining minutes are cut 15% before the 4th-quarter garbage-time cut.

## Dec 3 learning review (nights Nov 30 to Dec 2; full write-up: history/reviews/2026-12-02.md)

- **Live model calibration (in code: `live.LIVE_CAL`).** 1,192 live lines from Nov 29, Dec 1 and
  Dec 2 were graded against the final box scores. The model projected remaining **assists 10% too
  high** (actual 0.895 of projected, 220 lines), **threes 7% too high** (0.930) and **rebounds 5%
  too high** (0.947). **Points were right** (0.999). Minutes were right (1.01), so the per-minute
  rates were too high. Every night agreed on assists (0.88, 0.89, 0.91). Remaining output is now
  scaled by assists 0.90, rebounds 0.95, threes 0.93, points 1.00. This is why live assist and
  rebound overs lost while live points overs won.
- **Live minimum edge is now 10% (`live.LIVE_MIN_EDGE`, the default for `sportsedge live`; it was
  5%).**
  - Under the calibrated numbers, logged live overs below 10% edge went 25 of 56 (-8.7 units),
    losing on 4 of 5 nights.
  - At 10% and up they went 31 of 55 (+3.2). That profit came on Nov 29, so live bets stay small.
- **Hot-scorer assists cut resized to a flat 10% (`live.HOT_AST`).** It was up to 40%.
  - Over 3,526 box scores, playmakers scoring at 1.5x+ their pace had 8-12% fewer assists than
    their own rate (all players 3-4%).
  - In live snapshots, the 28 players flagged hot got 64 more assists vs 63.1 projected (no drop).
  - The user's lesson stands: no hot scorer's assists unless the edge survives both cuts.
- **Correction to Nov 29: live assists are break-even, not "the best live bet."** All time 35 of
  66 (-2%); 12 of 29 since Nov 29, and 11 of those 17 losses were by one. The calibration above
  is the fix.
- **The existing pregame rules hold. Follow them for singles too:**
  - Points overs only from stars against below-average defenses, with 60%+ of the last 10.
  - No pregame threes overs.
  - Rebound overs only from centers and stars.
  - In three nights, bets that broke these went 3-8.
    - Lost: Randle, Herro, Jerome, Giddey reb, Kenrich reb, McDaniels pts, Dosunmu, Dunn reb.
    - Won: Tre Jones pts, Hayes reb, McDaniels reb.
    - Points overs that followed the bar went 3-0.

- **NFL backfield role shifts (Dec 3, KC @ LA):** the model liked Kyren Williams and Kenneth Walker rushing overs; the market said no, and the logs show why. Kyren's carries ran 16-16-15-12-12 while Blake Corum's jumped to 17 and then 32 (184 yds), so Corum is now the lead back. Walker returns after missing weeks 10-12, during which Emmett Johnson took 22-23 carries a game, so expect a committee. Rule: when a teammate's carries jumped in the last 1-2 games, or the player is back from missed weeks, weight the last 2 games' role, not the season, and take no rushing over the market disagrees with.
- **When to place unders (Dec 3, CLV lesson):** waiting for the pre-tip check cost value. Between 11:47 and 7:05 the market moved toward 10 of our 15 picks (Sensabaugh under -102 to -126, Tyson +110 to -116, Parkinson 22.5 to 20.5, Giddey ast 10.5 to 9.5, Downs -118 to -133), so most were priced out by tip. Rule: place unders EARLY when no teammate is questionable; wait for the pre-tip check only when a teammate's status is open (Harden for the Mitchell and Tyson unders). Track closing prices to measure it.
- **Star concentration by game state (Dec 3, user's idea, tested):** 342 star-games (18 players averaging 24+), play-by-play halftime score vs. second-half output relative to each star's own average. Trailing 10+ at the half: pts +2%, ast -5%. Trailing 4-9: pts +2%. Within 3: **pts +7%**, ast +3%. Leading 4-9: pts +2%, ast +5%. **Leading 10+: pts -10%** (rest). Verdict: concentration is real mainly in **close** games, not simply when trailing; a big deficit doesn't boost stars much. Watch list (n is small, about 60-80 per bucket): live star points +5% when within 3 at the half; -8% when leading 10+. Data: history/reviews/star_halftime_state.csv. The learning coach re-tests as play-by-play accumulates.

## Dec 4 learning review (night of Dec 3; full write-up: history/reviews/2026-12-03.md)

- **Usage boosts now fade for old absences (in code: `usage.fresh_share`).** A teammate who has
  already missed the team's recent games is in everyone's recent averages, and boosting again double
  counted it.
  - 329 boosted props came in at 0.88 of projection: 0.85 for old absences, 1.02 for new ones.
  - Giddey's 11+ assists on Dec 3 was the example. Powell and Wilson had missed CHI's last 5 games,
    yet the layer gave him +24%. He had 5 assists. Without the boost it was 51% vs DK's 48%, no bet.
- **Rules broken on Dec 3 went 1-5.** These are existing rules; follow them for live and singles too:
  - Holiday live points with `rule10 = False` in a 1-point game, and Holiday live rebounds needing 2.
  - Atwell live catches (a 1-5 target receiver).
  - Mahomes completions and Downs catches unders whose hit rates disagreed (rule 5).
  - Stafford's TD under also broke rule 5 and won.
- **Measure CLV, don't assume it.** Save a DK snapshot at the pre-tip check and near tip, then run
  `python -m sportsedge.review clv <snapshot.csv> <date>`.
  - Correction to the Dec 3 CLV note: Giddey's line falling 10.5 → 9.5 moved *against* our over.
  - From saved prices: 6 picks moved toward us, 2 against, 3 were flat and 4 couldn't be measured.

## Dec 5 learning review (night of Dec 4; full write-up: history/reviews/2026-12-05.md)

- **Waitlist only for a questionable teammate who matters (clarifies the Dec 3 "place unders early"
  rule).** Hold an under for the pre-tip check only when the questionable teammate averages 20+
  minutes over his last 10 games AND played in his team's last game. Otherwise place it early.
  - An absence that's already in the player's recent games is priced in. In the usage review, boosts
    for teammates who had already sat came in at 0.85 of projection (271 props), vs 1.02 for new
    absences (58).
  - Dec 4: all three triggers were non-factors. Martin had missed DAL's last 2 games, Sasser averages
    14 minutes, and Lawal averages 4.6 minutes and hadn't played since Nov 15.
  - Meanwhile 2 of the 3 held unders moved toward us before we could bet them: Gafford -122 → -146,
    and Kyrie's line 22.5 → 21.5.
  - Medium confidence: the principle rests on 329 props; the direct test is 3 picks.
- **Correction (Gafford, Dec 4):** Lawal sitting did not mean more rebounds for Gafford. Lawal wasn't
  on the injury report and barely plays.
  - Gafford's 11 came from 33 minutes (the same as DAL's previous game, vs a 23.4 average) and a
    7-rebound 4th quarter.
  - Watch list: after a 30%+ minutes spike, the model's projection runs 8-12% low (159 player-games).
- **Measurement tools (`sportsedge/review.py`):**
  - `python -m sportsedge.review clv <snapshot> <date> --log` appends to
    `history/reviews/clv_log.csv`. Rows for games already under way at snapshot time (live prices)
    are skipped.
  - `python -m sportsedge.review market data/priced_*.csv` re-runs the market-check test.
  - The injury audit now flags regular teammates who played under half their minutes (`exit_team`,
    `exit_opp`; Dort left after 4 minutes on Dec 4).
- **Market check needs a solid read (Dec 5, user decision).** The check (skip when DraftKings is 3+
  points worse than the market's fair price) may only block a bet when Pinnacle prices the prop or 3+
  other books do. With a thinner market, show the gap as a caution but don't block. Code:
  `consensus.add_market(board, cons)` adds `mkt_o`, `mkt_u`, `mkt_solid`, `mkt_ok_o` and `mkt_ok_u`.
  Why: on Dec 4 Kyrie U22.5→21.5 was dropped on one book's quote (-3.6). At tip, 4 books read -1.8,
  and he scored 16.
- **Process notes (Dec 6 review; no stake change):**
  - **New role = new history.** Price a player who has changed role (a new starter, or a line 1.4x+ his
    season average) from his games in that role, or skip the under. On Dec 5, Kris Murray was priced off
    a 3.8 season average that included 13 bench games; as a starter since Nov 23 he averages 8.0. Pregame
    unders with the line 1.4x+ the season average are 8-10.
  - **Pre-tip waitlist check:** re-price the held under with the news (usage layer), then apply the
    normal market check. Don't drop just because the price moved. Judge this at 20 cases (0 so far).
  - **Save every halftime snapshot**, even on nights with no live bets.
  - **Pick log:** `prop_picks.csv` now has `placed` (False = dropped at the pre-tip check) and
    `logged_at`. Mark drops with `tracker.set_placed(date, player, stat, False)`.

- **QB change = new history (Dec 6).** If a team's most recent starting QB is out, skip every passing and receiving prop on that team (overs and unders) until the new QB has 2+ starts. The old numbers belong to the old QB. DK posting no props for a team's QB is a warning sign. This is now enforced in nflprops.price ("QB change" note).

- **Preflight gate (Dec 6, user request).** No pick reaches the user until `python -m sportsedge.preflight <date> --wx <homes>` and the pick-auditor checklist (MISTAKES.md) have run. BLOCK = drop (only the user can override). WAIT = hold to pre-tip. WARN = one written reason or drop.
  - **Added Dec 7 (learning review, MISTAKES #11-12):** WARN on an NBA under when the player is a new starter
    (started the last game, under half his games before) or when a regular starter on his team has no DK props and
    isn't listed Out. An ESPN "ruled out" comment counts as Out even when the status says Day-To-Day. A run for a
    past date uses only earlier games and writes `<date>-rerun.csv`, so the pre-game record stays. The NFL live
    model marks a team's passing and receiving rows `stale` when tonight's passer isn't its recent main passer.
  - **Added Dec 8 (learning review, MISTAKES #13, #15, #16; all three only tighten):**
    - NFL histories now include zero games: `nflprops.weekly` adds a row of zeros when nflverse snap counts show
      offensive snaps but no stat row. Missed games (no snaps) stay out. If snap counts can't be loaded, preflight
      WARNs on any team game missing from a receiver's or back's history.
    - WARN on an NBA threes under after a cold run on steady attempts: makes over the last 5 at most 0.6x the
      season, attempts at least 0.8x. For cold shooters the model put 2+ threes at 33%; they hit 43% (155
      player-games). A cold run is not a reason for the under.
    - WARN when a rotation player joined the team (last game for another team) or a regular left the roster
      (ESPN rosters, run on the day). Dec 7: Jalen Green's NO debut cut Fears from 35 to 25 minutes.
  - **Added Dec 9 (learning review, MISTAKES #20; both only tighten):**
    - **Live picks are checked live:** `preflight --live <snapshot> --csv <picks>` prices them from the live snapshot
      (live DK price, calibrated live model). BLOCK under the 10% live minimum, on a stale row, or when the live line
      isn't the pick's. The pregame market and rule BLOCKs stay, labelled "pregame", until the user decides on a live
      market read. WARN on a live over when the player is in foul trouble (3+ fouls by the half, 5+ after): starters
      with 3 first-half fouls played 0.92x the live model's second-half minutes, against 1.03x with 0-2 (182 vs 2,248
      player-games, 270 games of play-by-play).
    - The cold-run WARN on threes unders fires at makes over the last 5 of at most **0.7x** the season (was 0.6x),
      attempts still at least 0.8x. Under the attempts model, the 0.6-0.7x band came in 13% above the model (70
      player-games). Dec 8: Tatum (0.61x) missed the old bar and made 7 of 11.
  - **Added Dec 11 (learning review, MISTAKES #28-#30; tighten or clarify only):**
    - Live snapshots carry tonight's `starter`. The foul-trouble WARN says whether the live minutes already include the
      foul cut (a starter with 3+ first-half fouls: 0.89x; 5 fouls: 0.83x) or have none (bench), so nothing is cut twice.
    - The live NFL model reads each player's history in week order. The Dec 10 TNF board had Cody White on LV and
      read Tai Felton's "last 3" as weeks 1, 8 and 9.
    - NFL live picks are checked on the live board (below, Live NFL).
  - **Added Dec 12 (learning review; MISTAKES #32, added by the pick-auditor Dec 11; only tightens):** WARN on an NBA
    rebound under after a cold run: last 5 at most 0.7x the season (season 2+ reb, 10+ games). The model's base
    (0.6 season + 0.4 last 5) carries the cold run forward, and the next game comes in above it. 2026-27: 1.16x (214
    player-games). Out of sample, 2025-26 regular season: 1.10x (1,944), and 1.165x in the same Oct-Dec window (388).
    In those spots the model put the under at the nearest half-rung at 55%; it happened 46% (Oct-Dec, both seasons)
    and 51% (all of 2025-26). A cold run is not a reason for the under, for points, threes or rebounds.
  - **Added Dec 13 (learning review, MISTAKES #39-#40; only tightens):**
    - **No ungated live picks.** A live pick reaches the user only after `preflight --live <snapshot> --csv <picks>` (that
      is the Dec 6 gate). `tracker.log` refuses a live pick with no row in `history/preflight/<date>-live-*.csv`, and the
      morning re-run lists any that slipped through. Each leg of a live parlay is gated at the line bet; an alt line not
      in the snapshot is a BLOCK until the live check is re-run with it. Dec 12: the DEN @ UTAH parlay went out "with a
      manual check only"; the gate BLOCKs both legs.
    - **In-game exits.** `preflight --live` WARNs when ESPN says a player in the game won't return. Dec 12: Jalen Johnson
      (ATL) left 9 minutes in, and the halftime audit said no one had left.
    - **Foul timing under the halftime blend** (WARN text; the model is unchanged until the user decides). League-wide,
      4,443 player-games (Oct 29 - Dec 12): a 3rd foul before 6:00 of the 2nd is already in the blend (1.15x its
      second-half minutes, 80); one in the 2nd's last 6 minutes isn't (0.93x, 212; both halves of the sample agree);
      a 4th isn't (0.84x, 18; 28% fouled out). The Dec 11 average (0.98-0.99x) hid the two cancelling errors.

  - **User decisions on the Dec 14 review proposals:**
    - **1 (BLOCK live NFL yardage overs needing 5 yards or less): declined.** It stays a WARN; say it out loud when a
      pick has it.
    - **2: approved.** Live NFL picks are quoted at the realistic chance (`real_over` in `nfllive.check`, the
      `staking.shrunk` blend), with the raw model beside it, and are judged on the realistic number.
    - **3: approved.** The NFL live pregame-rule BLOCK stays; the user may override it, and every override is recorded.
      Re-judge at 50 overrides.
    - **4: approved.** `placed` means "kept by the audit" in both sports. The user's own bets live in `dk_bets.csv`.
    - **5: approved.** A questionable star with no DK props: hold the replacement starter's under to the pre-tip check
      instead of dropping it at midday (checklist 9). Watch to 15 cases.
  - **Added Dec 14 (learning review, MISTAKES #47-#51; only tightens):**
    - **Overrides are gated and recorded.** A user's "no blocks" or "be bold" waives the verdict, not the gate. Log live
      picks with `tracker.log(rows, live_snapshot=<snapshot csv>)`: it runs the live gate, prints each verdict and adds it
      to `history/preflight/<date>-live-<snapshot>.csv`. `ungated_ok` is only for a pick with no snapshot, and it needs
      the reason as a string. Name to the user any BLOCK that is information (Out or questionable, a stale or QB-change
      row, a role change, a tiny yardage need). Dec 13: all 20 NFL live picks went out with no gate record.
    - **NFL live yardage overs needing 5 yards or less: WARN** (`preflight.nfl_live_checks`). The live model's normal
      curve has no "no more touches" outcome. On the halftime boards (Nov 29 - Dec 13, not stale), these lines hit 24 of
      63 (38%), while the model said 62% and DK's no-vig 46%. Darnold O0.5 and Kaleb Johnson O2.5 rush yds lost on Dec 13.
      Making it a BLOCK is a proposal.
    - **NFL VOIDs are re-checked** after nflverse posts the week (`tracker.grade`). A player on the field for a snap with
      no stat is a loss for an over, the way DK settles it (Kaleb Johnson, 2 snaps).
    - **Pre-tip record:** every kept NBA pick needs a DK snapshot in `history/consensus/` within 60 minutes of its tip.
      `python -m sportsedge.review pretip <date>` lists the ones without (Claxton on Dec 13: 180 minutes).
  - **Added Dec 16 (pick-auditor, MISTAKES #63; only tightens):** parlay legs go through `preflight --csv` with a
    `ticket` column (tickets separated by ";"). An under or anytime-TD leg is a BLOCK (rule 11, N5), and a leg on
    3+ tickets is a WARN (rule 7). The Dec 16 tickets were all unders, and two legs were on 3 tickets each.
- **User decisions, Dec 8 (after the learning review; user said OK to all seven):**
  - #14 QB-change block: unchanged (not yet; revisit at 15 cleared cases). Proposal A: no. Proposal B: no.
  - **Minimum stakes on pregame unders:** `staking.single(..., side="under")` caps a pregame under at 1% of the
    bankroll ($5 on $500). Live unders are not affected. 83 graded unders went 42-41 against 73.5% claimed.
  - **Threes from attempts:** `props.threes_base`: mu = (0.6 season + 0.4 last-5 attempts) x (makes + 0.364 x 60) /
    (attempts + 60), then the usual defense, back-to-back and usage factors. Pregame threes overs stay off.
  - **"Good defense" per 100 possessions (trial):** the star-points rule uses `pts100_rank` (>= 13 = below average).
    When per-100 and per-game disagree, `rule_note` says so; judge at 50 disagreement cases each.
  - **Game script in same-game parlays:** price NFL SGPs with `staking.parlay_script` (margin N(spread, 12.3); RB1
    carries, QB attempts, WR/TE catches and yards scaled by final-margin multipliers from nflverse 2024-26). The
    parlay audit writes the script each leg needs and flags `conflict` when legs need different teams to win big.
- **Late line move on a held under (Dec 7, trial).** At the pre-tip check, drop a waitlisted (held) under if its line has moved 1+ point against us since the morning. Board-wide, those morning unders won 41% against 47% priced (1,229 props, 9 slates). Judge at 20 waitlisted cases. Placed bets are not affected.
- **Live NFL (Dec 7).** Live NFL picks go through `preflight --csv`. Skip rows marked `stale` or `qb_change` (nfllive now flags a backup QB playing tonight).
  - **Updated Dec 11 (learning review, MISTAKES #30; only tightens):** run `preflight --live data/nfl_live_<...>.csv --csv <picks>`.
    The live row is checked (BLOCK when missing, on another line, stale or a QB change), the live DK price and model are
    quoted, and the pregame reads stay, labelled "pregame". A run with `--csv` writes `<date>-extra-<csv>.csv`, never
    the day's pre-game record.
- **Ruled-out comments count as Out (Dec 7).** `props.load_injuries` marks a player Out when a recent ESPN comment says "ruled out / won't play", even if the status still says Day-To-Day.
- **Halftime playbook (Dec 10; the user asked for halftime props built on every past halftime).** 1,505 halftime and
  late-2nd-quarter lines from 7 nights (Nov 25 - Dec 8) graded at DK's live price
  (history/analysis/halftime-2026-12-10/). DK's live price was well calibrated; the live model was overconfident
  (said 75%, 61% happened). Coded in `live.halftime_playbook` / `live.halftime_why`; `preflight --live` BLOCKs
  first-half and halftime picks that miss it (tightens only):
  - overs only: live unders lost in every stat in both months (-9.0%)
  - the player's team within 5 either way. Up 6+: -8 to -10% (rule 10 at halftime: -17%, 105 lines). Down 6+: 0%.
    **Changed Dec 30 (user OK):** up 6-14 is a WARN at a $0 stake; up 15+ and down 6+ stay BLOCKs. See the Dec 30 section.
  - need no more than the projected rest of the game; points, threes, rebounds (no assists: -10.7%)
  - skip points or rebounds needing 3-4, and prices +111 to +150
  - order: bench threes, other bench, starter threes, starter points needing 8+
  - Passing lines: 204, +11.8% (Nov +4.8%, Dec +14.6%), positive in 12 of 17 games. Only 17 games: small stakes.
    The 10% live minimum and `staking.single(live=True)` stay; inside the playbook the model edge did not help
    in November (proposal to the user: a lower bar for playbook bets).
  - **User OK, Dec 10 ("Ok bench player"):** halftime playbook overs skip the pregame rule BLOCK (role player, not a
    star, low-volume threes ...); it shows as a WARN instead (`preflight.HT_PREGAME_RULE_WAIVED`). Only for
    first-half / halftime overs that pass the whole playbook and the pick-auditor. Unchanged: the 10% live minimum,
    the pregame market BLOCK, live stakes from `staking.single(live=True)` ($5 max).
  - **User, Dec 10 at the 7 PM halftimes ("Take the blocks off"):** the pregame market BLOCK is a WARN for halftime
    playbook overs (`preflight.HT_PREGAME_MARKET_WAIVED`). It had been "kept until the user decides" because there
    is no live market read. Other BLOCKs stay (data error / model far off the line, stale or moved live line, the
    10% live minimum), and the pick-auditor still runs on every halftime pick.
- **User OK, Dec 11 (learning review proposals 1 and 2):**
  - **Halftime minutes blend (trial):** from 18 to 26 game minutes played, `live.project` projects the game total as
    0.2 x usual + 0.8 x tonight's pace x 0.975 (bench) or 0.3 x usual + 0.7 x pace x 1.025 (starters); no
    first-half foul cut on top (the blend reads it). Out of sample: minutes error down 15-19% (1,626 player-games);
    playbook 50 lines at +33% vs 76 at +13%. Re-judge at 100 playbook lines. Switch: `live.HT_MINUTES_BLEND`.
  - **No minutes re-count drops on live overs:** the pick-auditor no longer drops a live over on a hand re-count of
    minutes (MISTAKES 31: five such drops all won). News, a role change tonight and unseen foul trouble still count.
  - Proposal 3 (bench foul cut) not needed: the blend absorbs it.

## Dec 13 (user OK on the Dec 13 review's four proposals)
- **NBA pregame unders with a 20%+ raw model edge are blocked** (`preflight.RAW_UNDER_BLOCK`). They went 15-17, -4.1u
  (model 79%, hit 47%, 32 picks); 10-20% went 26-21, +2.5u. 15-20% stays a WARN. NFL keeps the WARN (NBA evidence).
- **Halftime minutes read foul timing** (`live.HT_FOUL_LATE3_CUT` 0.93x for a 3rd foul in the 2nd's last 6 minutes,
  212 player-games; `HT_FOUL_FOUR_CUT` 0.84x for 4 first-half fouls, 18; 5 fouls keep the 0.83x cut). The live box
  sets `foul3_late` from ESPN play-by-play. The early-3rd-foul boost (1.15x, 80) waits for a 2025-26 test.
- **No halftime parlays** (`live.HT_PARLAYS = False`). If the user asks, every leg passes as a single first, $5 cap.
- **"Props anyway" at halftime** = overs that fail only the score filter (team up or down 6+), at the 10% live edge
  (`live.props_anyway`; printed by `sportsedge.halftime` when the playbook is empty). 96 lines, about +10%.
- Kept as is: the #35 replacement-starter check stays a WARN until 10 cases.

## Dec 14 (user OK: what the market knew; history/analysis/market-gap-2026-12-14)
- **No injury boost on a player already running hot:** a 1.05+ usage boost is dropped when the last 5 run 1.1x+ the
  season (`props.BOOST_HOT_MIN`, `BOOST_HOT_RATIO`). Those projections came in at 0.85-0.90 of the projection with the
  boost, 0.98-1.01 without (238 props). Small boosts and boosts on players who aren't hot are unchanged.
- **BLOCK pregame overs with a hot run plus an injury boost** (`preflight.hot_boost_block`: 1.05+ boost, last 5 at
  1.25x+ the season): 48.6% hit, -11.7% at DK, 109 props.
- **Shadow log, no bets:** NBA assists and rebounds overs with the model 20%+ above the line go to
  `history/shadow_gap_overs.csv` (`python -m sportsedge.shadow log <date>` after pricing; `grade` in the morning
  review). History: assists 58% (+2%, 288), clean rebounds 61% (+8%, 75). Judge after 100 more graded rows.
- Context: the market was calibrated (said 55.5%, hit 55.4%); where our model sat 20%+ above the line it said 62.5%
  and hit 54.1% (-4.7%, 1,105 props). Last-5 form adds almost nothing once the season average and line are known.


## Dec 15 (learning review: process checks only; nothing loosened; history/reviews/2026-12-15.md)
- **The Monday weekly learn runs before the day's picks.** `challenge.select` refuses to pick when
  `history/learned.json` is 7+ days old (`challenge.learn_stale`; MISTAKES #60). On Dec 14 the learn ran after the
  Challenge pick. At the new 0.20 weight, Carter O7.5 reb had no edge (0.0% against the 1.5% bar).
- **Live stakes come from the gate's `coded stake:` line**: `staking.single(live=True)` with DK's other side passed
  (`preflight.live_stake_line`; MISTAKES #58). Don't work out a stake by hand.
- **Fresh-absence WARN wording** says whether it is the teammate's first game out or a repeat, and how many of the
  player's games were already without him (`preflight.fresh_absence_note`; MISTAKES #59).
- **Halftime drops:** the Dec 11 rule (live overs are dropped only for news, a role change tonight or unseen foul
  trouble) also covers a hand re-price of tonight's rate (MISTAKES #61, checklist 23). The user decides proposal (a)
  of the Dec 15 review. Tested: on 125 props-anyway lines, the drops it makes did better than the keeps.

## Dec 15 (user OK on the Dec 15 review)
- **(a) declined:** props-anyway picks whose edge comes from a hot first half are not dropped or WARNed. The drops it
  would make hit 64% (+17.4%, 62 lines) vs 57% for the keeps. MISTAKES #61 stands: no hand re-price drops.
- **(b) live unders, fresh absence: BLOCK.** A live under on a team missing a 30+ minute regular who played one of
  the team's last 2 games (listed Out/Doubtful). 78 halftime lines at a 10%+ edge went 32-46, -24.4% (23 team-games).
  Coded in `preflight.nba_checks` (live picks only); tests in `tests/test_user_ok_dec15.py`.
- **(c) halftime stakes:** quote only the coded `staking.single(p, over, other=under, side=..., live=True)` stake that
  live preflight prints (#58). No hand-worked stakes. Re-fit the props-anyway weight at 200 lines.
- **(4) over "raw edge too big" BLOCK vs no-vig:** the 15% over BLOCK is measured against DK's no-vig price (both
  sides), about 2 points tighter. The NBA pregame under BLOCK (20%, vigged) and the under 15% WARN are unchanged.
- **Missi O7.5 reb (Dec 14 live, W)** was the user's override of a gate BLOCK ("get all props"), not an auditor KEEP.

## Dec 15: news shadow signal (user OK, no bets)
- `python -m sportsedge.newsfeed snapshot` logs the official NBA injury report (ak-static.cms.nba.com PDFs,
  every 15 min), Rotowire's expected lineups (play chance 0/50/100) and free projected minutes (2 of the
  day's teams; the rest are paywalled), next to ESPN's status, in history/shadow_news.csv.
- It runs in the 11:47 daily run and at each pre-tip check. The morning review runs
  `python -m sportsedge.newsfeed grade <yesterday>` (history/shadow_news_graded.csv): who played by status
  and source, official-vs-ESPN disagreements and who was right, Rotowire minutes error vs the last-10 average.
- Nothing from it prices a prop or gates a pick until 100+ graded rows show it beats what we use now.
- First snapshot (Dec 15, 4 PM report): Lillard Doubtful on the official report, Out on ESPN and Rotowire;
  Rotowire projected Wemby at 37 minutes.

## Dec 16 (learning review: process checks only; nothing loosened; history/reviews/2026-12-16.md)
- **A disabled pregame bet type is BLOCKed on both sides** (MISTAKES #64). `preflight.disabled_under` BLOCKs a pregame
  NBA under whose (stat, side) `history/learned.json` disables, as `disabled_over` does for overs (#52). It covers
  singles, Challenge picks and parlay legs alike. Today that means pregame points unders (off since the Dec 14 learn:
  45 bets, -12%). Live unders keep the live rules. Points overs keep the 60%-of-last-10 rule (#41); the user decides
  whether that exception stays (review proposal 1).
- **Live gate records add up:** a second `preflight --live` run on the same snapshot appends to
  `<date>-live-<snapshot>.csv`, keeping the latest row per pick (`preflight.save_record`), as `tracker.gate_live` already
  did. On Dec 15 the second run had replaced the first, including Castle O29.5's halftime row.

## Dec 17 (learning review: process checks only; nothing loosened; history/reviews/2026-12-17.md)
- **A sim or hand price states its minutes** (MISTAKES #67). Picks priced outside the board go to preflight with a
  `proj_min` column. Preflight WARNs when those minutes lean 4+ minutes and 15%+ toward the pick from the player's
  last-10 average (`preflight.minutes_assumption`). A blowout script adds no minutes for rotation bench players: they
  played 0.99x their last 10 in 15+ point games (458 player-games this season), and starters 0.97x at 15-19, 0.90x at
  20+ (897). Checklist 25 also asks a sim to weight a questionable player by his chance to play.
- **The news shadow is graded at the last snapshot before each tip** (`newsfeed.grade(..., tips=...)`, and the CLI reads
  the tip times from ESPN). On Dec 16 the day's last snapshot came after 12 of the 13 tips. Rotowire's abbreviated
  names ("V. Wembanyama") are now matched to the box. Nothing from the shadow prices or gates a pick (unchanged).
- Unchanged: stakes, the 5% / 20% caps and the live 1% cap, the model weight (0.20), the bet-type switches, the market
  check, LIVE_MIN_EDGE, the playbook, props anyway, the fresh-absence BLOCK, the minutes blend, the wind rule and the
  injury re-check.

## Dec 18 (learning review: process checks only; nothing loosened; history/reviews/2026-12-18.md)
- **The live gate prints each NBA pick's rest** (MISTAKES #68). `preflight.rest_checks` adds `PASS: rest: <team> last
  played <day> <@/vs opp> (<n> days ...)`, or `... is on the 2nd night of a back-to-back`, read from the box. It is a
  fact for the audit note, never a verdict. A team's schedule is quoted from that line, not from memory (checklist 8).
- **Gap-overs shadow judged at 105 graded** (the Dec 14 rule said judge after 100): not a bet. 47-58 (44.8%) against a
  56.9% break-even, -21.1%; every stat and clean bucket lost (-15.8% to -30.8%). Nothing changes, because it never was
  a bet type. Whether the daily `shadow log` stops is the user's call (review proposal 1).
- Unchanged: stakes, the 5% / 20% caps and the live 1% cap, the model weight (0.20), the bet-type switches, the market
  check, LIVE_MIN_EDGE, the playbook, props anyway, the fresh-absence BLOCK, the minutes blend, the wind rule and the
  injury re-check.

## Dec 19 (learning review: process checks only; nothing loosened; history/reviews/2026-12-19.md)
- **Late line move on a held pick, coded** (MISTAKES #69). `preflight.line_move_checks` compares each unplaced, logged
  NBA pregame pick with DK's line on the current board. An under whose line rose 1+ since it was logged is BLOCKed: this
  is the Dec 7 trial rule, which now runs in code instead of by hand. Every other 1+ move is a WARN.
  - Out of sample (DK snapshots Dec 7-18, 11 slates): after a 1+ rise, the morning under won 40.5% (95% 35-46%)
    against 46.5% priced (289 props). At the new line it won 52.2% against 53.2%.
  - The Dec 7 table's other row didn't hold up. After a 1+ fall, the under at the new line won 47.1% against 45.8%
    (308), about fair; Dec 7 had 37%. So a fall means re-price at DK's line, not drop.
  - Held cases so far: 4 (Spencer on Dec 8; Bitadze, Rollins and da Silva on Dec 18), 0-4 at the logged line. The rule
    stays a trial until 20 held cases or the user decides (review proposal 4).
- **Every non-PASS row says what an override would override** (MISTAKES #70). `preflight.override_kind` adds
  `PASS: if overridden: INFORMATION BLOCK, not caution (...)` or `... caution only ...`, with news WARNs listed apart.
  It never changes a verdict. Checklist 22 quotes this line instead of hand labels.
- **A WAIT is a hold, not a block** (MISTAKES #69, checklists 9 and 22). "No blocks" waives verdicts, not the waitlist.
  An override with an open WAIT is held until the news, re-checked within 30 minutes of its own tip, and dropped if the
  news goes against it.
- **Halftime coverage** (MISTAKES #71). `python -m sportsedge.halftime plan <date>` lists the tip waves with every team
  in each, and whether a watcher started at the first tip still covers that wave's half (a watcher lasts 2 hours; on
  Dec 18 the 8:10 PM wave's half came at about 9:20 PM). Run one watcher per wave. The morning grading runs
  `python -m sportsedge.halftime gaps <yesterday>`: LAC @ MIA (Dec 18) and ATL @ DEN (Dec 17) had no snapshot.
- Unchanged: stakes, the 5% / 20% caps and the live 1% cap, the model weight (0.20), the bet-type switches, the market
  check, LIVE_MIN_EDGE, the playbook, props anyway, the fresh-absence BLOCK, the minutes blend, the wind rule and the
  injury re-check.

## Dec 21 (learning review: process checks only; nothing loosened; history/reviews/2026-12-21.md)
- **One watcher per plan row, with a coded trigger** (MISTAKES #73). On Dec 20 one watcher covered WSH @ BKN (20:10Z)
  and HOU @ TOR (20:40Z) because the plan said `first_tip_watcher_covers` True for both. That column only says a
  first-tip watcher is still running at that row's half; a watcher fires once. It fired at HOU @ TOR's half, with WSH @
  BKN in the 3rd, and WSH @ BKN has no halftime snapshot.
  - `python -m sportsedge.halftime due <teams>` is the watcher's trigger: exit 0 from the last 4 minutes of the 2nd
    quarter through halftime, or once a listed game is past the half. It says so when two waves share one watcher.
  - `python -m sportsedge.halftime <teams> --tag <tag>` now prints "NO HALFTIME SNAPSHOT: <game>" for a listed game that
    is already past the half, instead of leaving it out silently.
  - `plan` prints "One watcher per row" under the table.
- Unchanged: stakes, the 5% / 20% caps and the live 1% cap, the model weight (0.20, until today's weekly learn), the
  bet-type switches, the market check, LIVE_MIN_EDGE, the playbook, props anyway, the fresh-absence BLOCK, the minutes
  blend, the late-line-move BLOCK, the wind rule and the injury re-check.

## Dec 22 (learning review: process checks only; nothing loosened; history/reviews/2026-12-22.md)
- **The pre-tip gate reads the pre-tip board** (MISTAKES #74). On Dec 20 and 21 the re-priced board was saved as
  `data/priced_<date>-pretip.csv` and preflight kept reading the 11:47 `priced_<date>.csv`. `preflight.board_path` now
  takes the `-pretip` board when it exists (NBA and NFL). `--board` / `--nfl-board` override it, and every gate row
  records the board it was judged on ("board read: ..."). The late-line-move BLOCK (#69) depends on this.
- **Halftime trigger waits for its row** (follow-up to MISTAKES #73). `python -m sportsedge.halftime due <teams>` exits 0
  once every listed game is in the last 4 minutes of the 2nd quarter or at halftime, or as soon as one reaches halftime
  or the 3rd. On Dec 21 it fired on the first game of each row, with the same-tip games 0.4-1.3 game minutes short of
  the window. It called them "a separate wave", wrongly. That warning now needs a game more than 3 game minutes short
  of its window when the row fires (`halftime.WAVE_GAP_MIN`). One watcher per row stays.
- **Noted, not changed:** at the learned weight 0.10, an NBA side at -110 needs about a 26% raw edge for a $1 stake,
  above the raw-edge BLOCKs (15% overs, 20% NBA unders). So NBA pregame picks and most halftime stakes are effectively
  paused until the weight moves. The raw-edge BLOCKs stay (review proposal 7).
- Unchanged: stakes, the 5% / 20% caps and the live 1% cap, the model weight (0.10), the bet-type switches, the market
  check, LIVE_MIN_EDGE, the playbook, props anyway, the fresh-absence BLOCK, the minutes blend, the late-line-move
  BLOCK, the wind rule and the injury re-check.

## Dec 27 (user OK on review decisions 1-9; history/reviews/2026-12-26.md)
- **1. The gap-overs shadow is closed.** 286 graded, 50.0% against a 57.2% break-even, -12.5%. `shadow log` prints
  "closed" and adds nothing; the file and `report` stay.
- **2. The official NBA injury report is a second source, WARN only.** `preflight.official_notes` compares the day's last
  saved report (`newsfeed snapshot`) with ESPN, for the player and for teammates averaging 20+ minutes. Where they
  clearly disagreed it was right 15 of 18 times (corrected Dec 28; the 51 of 55 first quoted counted players ESPN had already
  cleared, MISTAKES #79). It never BLOCKs and isn't used in pricing. Run `newsfeed snapshot`
  before every gate run; preflight says so when no report is saved for the day.
- **3. Rotowire minutes stay out of the model:** they miss by 4.96 minutes against 4.70 for last-10 (786).
- **4. Late line moves.** (a) The held-under BLOCK stays. (b) A held over whose DK line fell 1+ is now a BLOCK too (such
  morning overs won 37.6% against 46.0% priced, 484 props).
- **5. Pregame NFL props use a model weight of 0.00** (`model_weight_nfl` in history/learned.json; 2,756 props, 14 slates).
  At 0.00 the price is DK's own no-vig number, so no pregame NFL prop gets a coded stake. Live NFL stays at the shared
  weight. Pass `sport="nfl"` to `staking.single` / `staking.parlay`. The weekly learn keeps the setting.
- **6. A fresh absence BLOCKs an NBA pregame under** (was a WARN; 14-18 where it decided, low confidence). Live is unchanged.
- **7. The NBA model weight stays at 0.10.**
- **8. Open items: no change.** #41 (points-overs exception), #35 (replacement-starter WARN: 44-38 as a bet, so no BLOCK),
  #42 (Challenge unders at the 1% cap) and the early-3rd-foul test each need their own decision.
- **9. The halftime score filter for teams up 6+ stays a BLOCK,** as the review advised (39 lines, 27-12, the interval
  touches zero). Re-test at 60 lines.

## Dec 27 (user OK): the Challenge Account is in fun mode
- $443.34 to $1,500 by Feb 27, 2027, or lose it all, in the user's words. One NBA prop a day at 25% of the balance, picked
  by price, not by the model (`sportsedge/funmode.py`, CHALLENGE.md). No edge is claimed. No top-ups.
- Applies to the Challenge Account only. It waives the 2%-5% stake, the 20% day cap, the drawdown brake, the 1.5% bar and
  the caution-only BLOCKs there. News and role BLOCKs and WAITs still drop a pick, and the auditor still runs.
- Fun-mode bets are left out of the weekly learn. Every other pick keeps its stakes and rules.

## Dec 27 (user OK): the news-speed test, paper only
- The user bets only on DraftKings, so other books aren't for shopping. They show whether DK is late.
- `sportsedge/newslag.py` watches ESPN's injury list and the official report from about 2.5 hours before the first tip.
  When a 20+ minute player is ruled out or cleared, it saves all 8 books' props for that game at once, +3 and +10 minutes
  and 5 minutes before the tip. At most 240 credits a day.
- T1 (main): DK 2+ points better than the other books' fair price right after the news. T2: a teammate's over that DK
  hasn't moved after a fresh absence. Rules were fixed before any data. Judge T1 at 150 paper bets or Jan 17, 2027.
- No bets and no alerts from it. It continues past the test only if both the return and the closing price are positive.
- `consensus` now gets all 8 books in one call (4 credits a game, was 8) and saves every book's price in history/books/.

## Dec 28 (review of Dec 27; no user decision needed, nothing loosened)
- **A cleared teammate is a WARN on a pregame over** (`preflight.cleared_teammate`, MISTAKES #80): a 20+ minute regular sat
  the last game and neither ESPN nor the official report has him out or questionable now. The questionable-teammate WAIT
  (#37, #78) is unchanged; this takes over when he leaves the list.
- Unchanged: stakes, caps, weights, bet types, every BLOCK and WAIT, fun mode.
- **Fun-mode bets count as placed unless the user says otherwise** (user, Dec 28; CHALLENGE.md). No more "did you place it?"

## Dec 29 (review of Dec 28; process check only, nothing loosened)
- **Halftime watchers run from the repo:** `python -m sportsedge.halftime watch <teams> --tag <tag>`, one per row of
  `halftime plan`, started at that row's `start_from` or later (MISTAKES #84). It takes its wait from the tip time and
  refuses a start that would end before the half.
- **The news-speed test starts at 11:47 AM ET** (user OK, Dec 29), not about 2.5 hours before the first tip. The later
  start missed Naz Reid (1:00 PM ET, Dec 27) and Kuminga (3:00 PM ET, Dec 28). Still paper only, with the same T1 and T2
  rules, 240-credit daily cap and verdict date. News from before Dec 29 comes from the shorter window, so note that split
  in the verdict.
- Unchanged: stakes, caps, weights, bet types, every BLOCK and WAIT, fun mode.

## Dec 30 (review of Dec 29; process check only, nothing loosened)
- **A live pick no longer gets a pregame injury-report WARN about someone already on the floor** (`preflight.on_court`, MISTAKES #85).
  Pregame checks are unchanged.
- **Start a halftime watcher at its `start_from`, with no wait in front:** the wait counts against the same 2 hours.
- Unchanged by the review: stakes, caps, weights, bet types, every BLOCK and WAIT, fun mode.

## Dec 30 (user OK, "Yes stop blocking half time over"): halftime overs on teams up 6-14 are a WARN, not a BLOCK
- **What changed:** an NBA halftime over that passes everything else in the playbook, on a team up 6-14, is shown under "With a
  caution" and gets a WARN at the gate (`live.lead_caution`, `ht_caution` on the board). Evidence: 31-10 on new lines Dec 20-29,
  67-32 on every graded line (history/reviews/2026-12-30.md, section 8). The lead split was picked after seeing results.
- **The stake is always $0** on these lines, whatever the staking code says. No weight change.
- The Dec 10 waivers (pregame role rule and pregame market check as WARNs) cover them too. Without that most would still be blocked.
- **Still BLOCKs:** teams up 15+ (36-28, +4%), teams down 6+ (53-47, -2%), all halftime unders, assists overs, a stale row, a moved
  line, the 10% live minimum, news and WAITs. Still no halftime parlays, and the pick-auditor still runs.
- **Kept apart in the record:** they aren't playbook overs (`ht_ok` is unchanged), so the playbook's 100-line check stays clean.
  `live.props_anyway` still lists them for grading. Look again at 100 new lines up 6-14 (41 through Dec 29).

**Dec 30, minutes limits (MISTAKES #86; a tightening, no user OK needed).** Preflight reads each picked NBA player's note on his ESPN page. A stated minutes limit from the last 36 hours BLOCKs an over (pregame, fun mode and halftime). It is information, not caution: name it when the user says "no blocks". "Monitored" minutes, and any limit on an under, are a WARN.

## Dec 31 (user OK Dec 30, "Yes to replace current nba projections"): new NBA pregame projection
- **What changed:** `props.price_board` projects with `sportsedge/projection.py` instead of 0.6 season + 0.4 last 5 x opponent x
  back-to-back x usage. Base = his average with last season as a prior; small fitted weights for recent form, minutes and shot trends,
  shooting luck, opponent, rest, teammates out, starting or not. The spread is measured (`k` on the board), not the old 0.05-0.18.
- **Why:** 2-3% less squared error and a lower log loss in all four stats on 8,633 DK lines (history/analysis/projection-2026-12-31).
  DK's price is still better in all four: **no edge is claimed**, and a high model % on points means nothing (65%+ sure hit 43-44%).
- **Board columns:** `mu` = new, `mu_old` = the old formula (comparison only). `usage` = the part from teammates out. `usage_raw` = the old
  usage layer, now only for the hot-run-plus-boost BLOCK. Don't add an injury boost by hand: absences are already in `mu`.
- **Checks:** every BLOCK, WARN and WAIT stays. The cold-run and hot-run WARNs re-price on the new numbers.
- **Unchanged:** model weight 0.10, stakes, caps, bet-type switches, fun mode, NFL, and the halftime model (still `props.DISPERSION`).
- **Check again** after 2,000 new lines: `mu` v `mu_old` in the morning review. If the new one is worse, tell the user.
- The weekly weight refit still mixes picks graded with the old projection. Don't raise the weight on the new one's account without the user.
- Next season: re-run `fit.py` there for `history/projection/last_season_<season>.csv` before opening night.

## Dec 31 (review of Dec 30; process checks only, nothing loosened)
- **A player we can't find in the box scores is a WAIT** (MISTAKES #88): his news, role and team can't be checked, so fun mode drops him. DK's
  "Carlton Carrington", "Herb Jones" and "Ron Holland" now match (`props.NICKNAMES`). Pricing a board prints any new name it can't match.
- **A finished fun-mode bet is graded the same night** (MISTAKES #87): `funmode final <day>`, and `funmode status` and every halftime snapshot say so when
  one is still open.
- **Rotowire minutes stay out of the model** (Dec 27, decision 3), averaged with the last 10 too: no gain on 2,228 lines (history/reviews/2026-12-31.md, section 5).
- Unchanged: stakes, caps, weights, bet types, every BLOCK and WAIT, fun mode's rules.

## Jan 1 (review of Dec 31; process checks only, nothing loosened)
- **Names (MISTAKES #90):** the minutes-limit BLOCK now works for players with II or III in their name, and the official-report check reads DraftKings'
  spellings. When `newsfeed snapshot` prints NAME CHECK, add the name to `newsfeed.SPELLINGS` and run it again before the gate.
- **Run `newsfeed snapshot` again before the evening tips** (free, no credits), so halftime checks don't read the afternoon's report.
- **Fun mode looks at DraftKings twice (MISTAKES #91):** a side is logged only if its price is still good at a second look.
- Unchanged: stakes, caps, weights, bet types, every BLOCK and WAIT, fun mode's rules.

## Jan 1 (user OK, "Yes" to one pregame pick at 15% plus up to two halftime overs at 5% each): fun mode spreads its bets
- **What changed, from Jan 2, Challenge Account only:** the pregame pick is 15% of the balance (was 25%). Up to two halftime overs a day
  at 5% each, one per game, only on teams up 6-14 (`live.lead_caution`). Details and steps: CHALLENGE.md, "Halftime bets".
- **The evidence:** 37-15, +32% (+12% to +55%) on new lines Dec 20 - Jan 1, at about 54% needed. Since they were first shown on Dec 30: 6-5,
  +1%. The lead split was picked after seeing results, so no edge is claimed.
- **Splitting the pregame money over two pregame picks was not done:** those have no edge, so it only lowers the chance of $1,500 (22% v 31%).
- **Review after 30 graded halftime bets:** losing money = they stop (coded).
- **Unchanged:** the model's own stake on these lines is still $0, the 100-line check goes on, and so do every BLOCK and WAIT, the model weight, the
  regular picks' stakes and the bets in history/dk_bets.csv.
