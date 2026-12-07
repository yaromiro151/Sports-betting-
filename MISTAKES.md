# Mistakes log

These are process mistakes: picks that went out on bad information or a bad read. They are not ordinary losses.
A loss on a good read belongs in the learning coach's review, not here.

Every entry ends with **the check that now stops it**:
- **auto:** `sportsedge/preflight.py` blocks or flags it, and a test proves it.
- **manual:** the pick-auditor works through it by hand from the checklist at the bottom.

When a new mistake is found, add it here the same day. Then turn it into an auto check if possible.

| # | Date | What happened | Cost | Root cause | Check |
|---|------|---------------|------|------------|-------|
| 1 | Dec 4 | Said "Lawal out → more Gafford boards". Lawal hadn't played since Nov 15. | Bad reasoning on a placed pick | Treated a long absence as fresh news | **auto:** fresh-absence check (teammate must have played one of the team's last 2 games) · **manual:** check the teammate's last game date before citing it |
| 2 | Dec 4 | Dropped Kyrie pts on one book's quote. It would have won. | Missed winner | Read a thin market as a sharp one | **auto:** `consensus.add_market` blocks only on Pinnacle or 3+ books (Dec 5 rule) |
| 3 | Dec 5 | Kris Murray under used his old bench-role history after his role changed. | Loss | Old numbers no longer described him | **auto:** preflight role check (last-3 minutes vs season ±25%) and line-vs-season check (>35% off = BLOCK) |
| 4 | Dec 6 | Chris Olave O5.5 catches went out (Challenge $9, user single, parlay leg). Every game in his history was with Tyler Shough, who was inactive; Spencer Rattler started. The user caught it. | Edge was ~0, not the 11% claimed | No check for a QB change; DK had no Saints QB props, a missed warning sign | **auto:** `nflprops.price` "QB change" note plus preflight BLOCK on the team's passing and receiving props |
| 5 | Dec 6 | Called Joe Milton ARI's QB (he plays for PHI) and told the user McBride "conflicted" with the Milton under. | Wrong advice: a leg dropped for a reason that wasn't real | Team taken from memory, not data | **auto:** preflight prints each player's team from data and BLOCKs if it isn't in the game · **manual:** every team claim in a message comes from the preflight `team` column |
| 6 | Dec 6 | Cam Ward and Daniels completion overs were leans the night before. Both games were in thunderstorms, and the market had already cut the lines. | Nearly bet | The model doesn't price weather | **auto:** `--wx` blocks passing/receiving overs and rushing unders, and a model-vs-line gap >35% = BLOCK · **manual:** NWS hourly forecast for every outdoor game |
| 7 | Dec 6 | Justin Jefferson U84.5 rec yds was the Challenge's top candidate. The model said 44 yds, a data error. | Nearly bet (caught by hand) | No sanity check of model vs line | **auto:** model-vs-line gap >35% = BLOCK |
| 8 | Dec 6 | Brice Sensabaugh U15.5 pts went out. His minutes had jumped from 20 to 29 over the last 3 games, and the 15.5 line said the same thing. | Dropped after preflight | New-role rule applied by eye, not by code | **auto:** preflight role check and line-vs-season check |
| 9 | Dec 2 | Game sim "found" parlays by stacking trivially linked legs (same player's pts + threes, moneyline + margin). | No bet; wasted analysis | Treated built-in correlation as an edge | **manual:** no parlay leg may be a restatement of another leg |
| 10 | Dec 6 | The QB-change check from #4 missed Pittsburgh. Mason Rudolph threw 15 passes in relief last week, so a "last passer" check counted him as the starter, but the receivers' numbers were built with Aaron Rodgers. Caught before any bet. | None (caught while building the SNF analysis) | The check looked at who threw last, not whose history it is | **auto:** `nflprops.qb_changes`: main passer = most attempts over the last 3 games; flag if he's out OR today's board prices a different QB |
| 11 | Dec 6 | At SNF halftime the NFL live model priced Rudolph (backup, starting) and PIT's receivers from season rates: relief snaps for him, Rodgers' starts for them. It showed 100% on Rudolph's yards over and 0% on an interception. PIT overs at a 10%+ edge went 3-6; his yards over lost (286 vs 289.5) and he threw an INT. | None: no live bet (PIT was already blocked for rain and the QB change) | The QB-change fix (#10) was pregame only; `nfllive` never asked who is throwing tonight | **auto:** `nfllive.qb_change_live`: tonight's leading passer vs the main passer of the team's last 3 games; mismatch marks that team's passing and receiving rows `qb_change` + `stale` with a note (tests/test_nfllive_qb_change.py) · **manual:** live NFL picks also go through `preflight --csv` |
| 12 | Dec 6 | Collin Gillespie U3.5 assists. Jalen Green (PHX starter, 27 min) had no DK props and had missed PHX's last game, which Gillespie started in his place. The line went 3.5 → 4.5 before tip; Gillespie started again, played 32 minutes, had 8 assists. | Loss (stake 7) | An under on a likely replacement starter (Dec 2 rule). Preflight's role check uses minutes (25 vs 25: no change), and the waitlist only counts a teammate who played the last game. "Missing DK props = red flag" was manual and only written for NFL | **auto:** preflight WARN "new starter" (started the last game, under half his games before) and WARN "a regular starter has no DK props and isn't listed Out" (tests/test_preflight_dec7.py). The Dec 6 re-run flags Gillespie with both |

## Manual checklist (the pick-auditor runs this every time, after preflight)
1. **Who throws it / who handles it today?** Confirm today's starting QB (NFL) or primary ball handler (NBA) is the same as in the player's history. Read ESPN injury comments for "will start". A missing DK prop for a team's QB or star is a red flag, in the NBA too (mistake 12: Jalen Green). ESPN can show "Day-To-Day" for a player whose comment says "ruled out": the comment wins.
2. **Team and game:** take every player's team from the preflight `team` column. Never from memory.
3. **Line vs history:** if the line is far from his average, find out why before betting (role, injury, weather, news).
4. **Absences:** only fresh ones count (the teammate played one of the last 2 games). A season-long absence is already in the numbers.
5. **Weather:** NWS hourly forecast (api.weather.gov) for every outdoor NFL game. Rain or 20+ mph wind means no passing/receiving overs and no rushing unders.
6. **Contradictions:** the Challenge, the user's picks and the parlays must not bet against each other. Check that a "conflict" is real before dropping a leg (mistake 5).
7. **Stacks:** several unders on one player or one passing game count as one bet.
8. **Every claim has a source:** each fact in the message to the user (team, role, injury, weather) must come from data looked at today.
9. **Waitlist:** a questionable teammate (20+ min, played the last game) means hold the under. At pre-tip, re-price with the news, then run the market check.
