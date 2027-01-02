# Challenge Account playbook ("Grow it")

A separate $500 bankroll, started Nov 29, 2026. The user places exactly these bets on DraftKings
at the stakes shown. It is kept apart from every other pick: ledger `history/challenge_bets.csv`,
code `sportsedge/challenge.py`, dashboard https://claude.ai/artifact/79ftw532kd7bqfmADK2Nhu
(its store: `data/challenge/bets/<id>` and `data/challenge/days/<date>`).

## Fun mode (user OK Dec 27, 2026): $1,500 by Feb 27, 2027, or lose it all
The user's words: "make that part of the challenge account ... I want to see if we can get to 1500$ in the next two
months or lose it all". It started at $443.34. It replaces step 5 and the Rules section below; the rest of the routine stays.
- **One pregame NBA prop a day, 15% of the balance** (25% through Jan 1; user OK Jan 1). Never more than the goal still needs. No
  top-ups, no drawdown brake.
- **Up to two halftime overs a day, 5% of the balance each, one per game** (user, Jan 1: "let's start adding overs that you tracked
  ... And add half times as well", then "Yes" to these sizes). From Jan 2. See "Halftime bets" below.
- **The pick:** the side where DK's price is best against the other books' fair price (`sportsedge/funmode.py`). No edge
  is claimed. No qualifying side, no bet.
- **Still checked:** preflight and the pick-auditor. A news or role problem (INFORMATION BLOCK or WAIT) drops the pick;
  caution-only BLOCKs about the model don't apply.
- **Steps:** grade, then `consensus nba`, `newsfeed snapshot`, `funmode shortlist <day>`, `preflight <day> --csv
  history/fun/<day>.csv`, `funmode select <day>` (it looks at DK again first: a price or line that has moved past the lowest
  price to accept drops the side, MISTAKES #91), auditor, dashboard, message with the lowest price to accept. If the auditor
  holds or drops the side, take its row off the ledger and run `funmode select <day> "<player>"` for the next one.
- **Grade it when the game ends** (Dec 30: the user had to ask why a won bet wasn't in the account yet). `funmode select`
  prints a `send_later` time, tip + 2h20. Then run `funmode final <day>` in the background: it waits for the final and grades.
  Update the dashboard bet and day rows, commit, and tell the user the result and balance.
- **Stops** at $1,500, below $10, or after Feb 27.
- **Count every fun-mode bet as placed** at the ledger price unless the user says otherwise (user, Dec 28). Don't ask
  whether they placed it. Durant (Dec 27) was not placed on DK (they were out of town) and counts by their choice, so the
  balance here is a tracked number, not their DraftKings balance. Never add these bets to history/dk_bets.csv unasked.
- **Honest odds** (simulated from $614.27, pregame picks losing 2% a bet): reach $1,500 / end under $50 by Feb 27 is 18% / 11% if the
  halftime overs lose 5%, 33% / 3% if they earn 12%, 47% / 1% if they keep earning 25%. One pregame bet at 25% was 31% / 35%.

### Halftime bets (user OK Jan 1)
- **Which overs:** only `live.lead_caution` lines: a team up 6-14 that fails nothing else in the playbook. Up 15+, down 6+, close games,
  unders, assists and parlays are never bet here.
- **Why these:** 37-15, +32% on new lines Dec 20 - Jan 1. Since they were first shown (Dec 30): 6-5, +1%. Expect far less than +32%.
- **Steps, one background job per game:** `halftime half <AWY>,<HOM> --tag <tag>_ht` (waits for the actual half, lets DK repost, then
  snapshots). If it lists a caution line: pick-auditor at once, write `history/preflight/<day>-ht-<tag>-audit.csv`, then
  `funmode halftime <day> <tag> <audit.csv>`. It looks at DK again and logs only a KEEP whose live edge is still 10%+ and whose 3rd
  quarter hasn't started.
- **Message at once:** the pick, stake, price and lowest price to take. The user has about 10 minutes. The bet counts as placed at the
  ledger price.
- **Then:** dashboard bet row, commit, `send_later` in 65 minutes for `funmode final <day> "<AWY @ HOM>"`. Report its result with the balance.
  The day row goes in once every bet of the day is graded.
- **First come, first bet:** the first two that qualify. Later lines that night are tracked at $0, as before.
- **Review after 30 graded halftime bets:** if they have lost money they stop (coded: `funmode.halftime_record`). Tell the user either way.

## Daily routine (about 11:50am ET)
1. `git checkout claude/sports-prediction-setup-lbls46 && git pull`; ODDS_API_KEY comes from the
   environment (never write it to a file).
2. `python -m sportsedge update --leagues nba,nfl`.
3. Grade: `challenge.grade()` (yesterday's pending bets from box scores; a DNP is a void).
4. Price today's boards:
   - NBA: `oddsapi.props()` -> `props.price_board(board, box, defense, out, b2b, upset_favs,
     usage.league_factors(...))` (b2b = teams that played yesterday; upset favorites =
     `card.upset_favorites(card.build("nba", 1)[0])`, rule 9; it raises rather than return an empty set
     by accident, MISTAKES #22).
   - NFL (game days): `oddsapi_nfl.props(ids)` for today's games -> `nflprops.price(..., windy_homes)`
     with ESPN weather (wind 20+ mph outdoors) and the upset check, upset favorites =
     `card.upset_favorites(card.build("nfl", 1)[0])` (override where a QB change explains the gap; write
     the override down in the day's notes).
4b. Shadow log (Dec 14, no bets): `python -m sportsedge.shadow log <today>` after the NBA board is priced;
   `python -m sportsedge.shadow grade` in the morning review.
5. `challenge.select(today, nba_priced, nfl_priced, windy_homes)`. It applies the rules below and logs the bets.
   Other American sports (NHL, college) have no model yet: no bets there until one is built and
   backtested.
6. Write the dashboard: `challenge.dashboard_docs()` gives every bet and day document. Read the
   collections first (ArtifactData list) and pass each existing doc's `version` as `if_version`
   in one batch.
7. Commit and push `history/`. Push-notify the user: "Challenge: N bets today, $X at risk:
   <pick price stake> ...".
   `data/` is ignored on purpose. Force-add a board or snapshot by name (`git add -f data/priced_<date>.csv`),
   never the folder (`git add -f data/`, MISTAKES #33), and read `git status --short` before committing.
   `tests/test_repo_hygiene.py` fails when anything else under `data/` is tracked.

## Weekly learning review (Mondays)
`python -m sportsedge learn` grades everything, then `sportsedge/learn.py` turns bet types on/off
(30+ bets of evidence), refits how much to trust the model vs DraftKings (40+ bets), and applies the
drawdown brake (stakes halve below 85% of peak, quarter below 70%). Changes go to LEARNING.md and
history/learned.json, which `challenge.select` reads automatically.
**Run it before the day's picks (step 4).** On Dec 14 it ran after the Challenge pick, which used last week's model
weight (MISTAKES #60). `challenge.select` now refuses to pick when learned.json is 7+ days old.

## Rules
- Bet types with a winning track record only: NFL props (catches, receiving/rushing/passing yards,
  carries, QB attempts/completions) and NBA rebounds/assists overs; NFL unders only when hit rates
  agree. No NBA points or threes overs, no anytime TDs, no long-shot parlays.
- NBA overs need: rules-approved, edge 4%+ after the usage layer, hit 60%+ of the last 10.
- NFL overs need: rules-approved, edge 4-15%, hit 60%+ this season.
- Edge after shrinking the model halfway to DraftKings' price must be at least 1.5%.
- Stake = quarter-Kelly on that shrunk probability, clipped to 2%-5% of the current bankroll.
- Max 6 bets a day; max 20% of the bankroll at risk on a day; one bet per player and one per game;
  at most 3 unders a day; no rushing unders in wind/rain games (pass `windy_homes` to `select`).
- Re-check injuries 30 minutes before tip/kickoff; a scratched player's bet is void.
- Review after 2 weeks: if return on stakes is below -10% over 40+ bets, cut stakes to 1-2% and
  tighten the edge minimums.
