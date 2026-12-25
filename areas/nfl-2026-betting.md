# NFL 2026-27 betting memory (Yaron, DraftKings)

Kept current after every NFL card. Read this file first before building a card.
Created Dec 13, 2026: the file the card prompt names (`/areas/nfl-2026-betting.md`) didn't exist, so it
lives here in the repo and is pushed with the rest of the history. Pick-level records stay in
`history/prop_picks.csv` (graded by `tracker.grade`); this file holds the cards, grades, running total
and the numbered rules bank.

## Units and running total

- 1u = 2% of the Challenge balance (about $9 on $444.30). Pregame unders and parlays cap at 1% ($5).
- Stakes are quarter-Kelly on the shrunk probability (0.3 model / 0.7 DK no-vig), bar +1.5%.

| Through | Placed bets | Units (flat 1u a bet) | All logged model picks |
|---|---|---|---|
| Dec 10 (TNF) | 2-4 | -2.18u | 62-52, -0.57u |
| Dec 13 (1pm window) | 2-4 (no Dec 13 placements confirmed) | -2.18u | 70-54, +4.42u |

Placed means Yaron confirmed the bet. Model picks include every logged lean (Nov 25 - Dec 10).

## Graded cards

### Dec 3 TNF, KC @ LA (model picks, none placed): 4-9, -6.28u
Unders on Mahomes (att, cmp, rush yds) all lost; Stafford TDs and Higbee catches unders won.
Read: the backfield and Mahomes reads leaned on stale history (rule N10). Unders on an elite QB
went 0-3, which is where rule N14 comes from.

### Dec 6 Sunday card: 2-4 placed, -2.18u

| Bet | Price | Result | Expected? | Read right? |
|---|---|---|---|---|
| Purdy U30.5 att | -120 | L | coin flip | no: no QB downgrade, SF threw |
| Penix U1.5 pass TDs | -110 | W | yes | yes |
| Olave O5.5 rec | -105 | L | coin flip | partly: volume there, catches not |
| Milton U18.5 cmp | -110 | W | yes | yes: backup QB |
| Nix U1.5 pass TDs | -126 | L | unexpected | no: established starter |
| Allen U1.5 pass TDs | -139 | L | unexpected | no: elite QB |

Lesson: QB unders on established starters went 0-3 (Purdy, Nix, Allen); the backup-QB under (Milton) won (N14).

### Dec 7 MNF, DAL @ SEA: Yaron's own SGP D401 lost. No card bets.

### Dec 10 TNF, MIN @ NE (final MIN 10, NE 9): no bets placed

| Read / pick | Result | Expected? | Read right? |
|---|---|---|---|
| Jefferson O7.5 rec (+109), logged, not placed | L, 7 catches on 14 targets | close miss | yes: volume was there (14 targets), Cousins 2 INT |
| DeVito U28.5 att (lean, rule-blocked) | would have lost, 33 att | unexpected | no: NE threw more than his 3 starts |
| DeVito U18.5 cmp (lean) | would have won, 16 cmp | yes | yes |
| DeVito U176.5 yds (lean) | would have won, 163 yds | yes | yes |
| Stevenson 17-18 carries read | wrong, 13 for 34 | unexpected | no: a tight, low game didn't mean more carries |
| Game model: no edge on total 39.5 | finished 19 | unexpected | no: two downgraded QBs (DeVito, Cousins) |

Lesson: with a backup QB on both sides the game model has no idea; the total went 20 points under (N17).

## Rules bank (numbered; apply every card)

N1. Volume only: starting QBs (25+ att), RBs with 12+ carries, receivers with 6+ targets. No backups or gadget players.
N2. Wind (tightened Dec 13): outdoors at **12+ mph**, no passing, receiving-yards or reception overs. Rushing overs and
    passing unders are fine. nflverse 2012-26 outdoor games: 11-14 mph totals finished 1.3 under the close (59.0% under,
    n=305); 14-17 mph 2.3 under (54.4%, n=182); 17+ mph 0.9 under (57.1%, n=112). Domes and closed roofs don't count.
N3. Upset check: when the game model makes the dog 4+ points closer than the spread, skip the favorite's rushing overs.
N4. A main-line edge of 15%+ means missing news (role, injury, weather), not a bet. Preflight blocks 20%+ raw edges.
N5. Anytime TDs and unders are singles, never parlay legs. ATDs are satellites only, never a parlay core.
N6. A questionable QB puts his whole passing game on the swap list.
N7. Re-check inactives 90 minutes before kickoff (11:30am ET for 1pm, 2:55pm ET for 4pm).
N8. A big lead by a bad defense is not safe (PHI 39, DAL 38 after trailing 21-3).
N9. Live NFL: carries, attempts and catches are steadier than yards. Bet volume first.
N10. Backfield role shifts: when a teammate's carries jumped in the last 1-2 games, or the player is back from
     missed weeks, weight the last 2 games' role and take no rushing over the market disagrees with.
N11. QB change = new history: skip a team's passing and receiving props until the new QB has 2+ starts.
N12. Price SGPs with `staking.parlay_script` (margin N(spread, 12.3)); every leg must survive the most likely script.
     Max 2 player-prop SGPs a card, max 3 legs, a price gate, and name the weakest leg and the script that kills it.
N13. Never pair a favorite's pass-yards over with the underdog's lead-back rush over (opposite scripts).
N14. (Dec 13) Unders only with a concrete QB downgrade (backup, rookie with few starts, injured starter) or an elite
     defense. Dec 3 + Dec 6: QB unders on established starters 1-6 (Mahomes x3, Purdy, Nix, Allen lost; Stafford
     won). On backups: Milton won; DeVito's completions and yards leans would have won, his attempts lean lost.
N15. (Dec 13) Sides and totals are the profit center; props second. Buy the hook off 3 and 7 when betting a side there.
N16. (Dec 13) Big favorites: nflverse 2012-26 favorites of 13.5+ covered 44.2% (n=154). A lean to the dog, not a bet
     on its own; it needs a second reason (wind, QB downgrade on the favorite).
N17. (Dec 13) When either QB is a backup with 0-2 starts, the game model has no rating for that offense: give it no weight
     and use the market plus the QB change. Two downgraded QBs lean the total under (Dec 10: 19 vs 39.5).
N18. (Dec 13) Usage props first: carries, receptions, QB designed runs, pass volume for the trailing QB. Efficiency
     (yards per carry, TD rate, one-game defensive samples) regresses; volume is sticky.
N20. (Dec 14) Rain: nflverse 2012-25 outdoor games with recorded rain finished 2.1 under the closing total (60.9% under,
     n=173); rain plus 10+ mph wind 3.9 under (69.4%, n=64); about 2 fewer completions per team (comp% 58.8 -> 55.7).
     Recorded rain, not forecast: rain forecast days ahead is partly in the close (N19), so treat a forecast as a lean
     toward totals and backup-QB completion unders, not as a measured edge. history/analysis/rain-2026-12-14/.

## Cards

<!-- New cards are appended below, newest last. -->

### Dec 13, Week 14 Sunday card (built 10am ET)

| Bet | Price | Units | Tag |
|---|---|---|---|
| Joe Milton (PHI) U17.5 completions | +103 | 0.5u ($4) | SMALL BET (auditor KEEP; backup QB, Hurts on IR) |

- Dropped in audit: CHI@MIA U39.5 and MIA +16.5 (sim EV was quoted raw, not through `staking.single`; the 18 mph
  wind was already in a total that fell 46.5 to 39.5; DK's +16.5 was the worst number, others had +17; MISTAKES #38),
  Mendoza U18.5 completions (no QB downgrade: starter since week 10; LAC pass D 30th in completion %; Bowers back).
- Blocked in preflight: Cook O20.5 carries (raw edge 22%), Herbert O4.5 rush att (low volume), Godwin O2.5 rec (questionable).
- Under the bar: Mayfield O29.5 att (+0.8%), Walker O18.5 carries (+0.1%), Love O35.5 att (-1.4%).
- SGPs: none qualified (every candidate had a blocked or sub-bar leg).
- Sides and totals: DK within half a point of Pinnacle on every game; no edge at DK.

N19. (Dec 13) Game lines go through `staking.single` at DK's price like props, and DK's number must be at least as good
     as the best other book. Weather forecast days ahead is already in the line: don't add a wind delta to a total that
     has already dropped for it, and use the forecast-wind effect, not recorded wind (17+ mph is -0.85, about 1.3 SE).
- 11:33am ET inactives check: Hurts IR and Goedert out (confirmed on the final report); Milton starts. Milton U17.5
  completions now +102 (attempts line 29.5 -> 30.5). Kept at $4; take +100 or better. McCord starts for MIA; Swift on
  track to be inactive; Miami wind still 16-18 mph E (no bet there). Daniel Jones is on ATL's roster (Dalton's backup),
  not IND's.
- Card page: https://claude.ai/artifact/UcKoj8sywYZTPFwLE7oUko

### Dec 13 grades, 1pm window (none confirmed placed yet)

| Pick | Price | Final | Result | Read right? |
|---|---|---|---|---|
| Milton U17.5 completions (card bet) | +103 | 10 | W | Yes: backup QB, IND led 27-0, PHI ran |
| Bryce Young O249.5 pass yds (Challenge, $9) | -112 | 312 | W +$8.04 | Yes: Rattler-led NO gave up yards (52-35) |
| HT: Bijan U11.5 carries | -110 | 8 | W | Yes: ATL trailed, threw |
| HT: Waddle O52.5 rec yds | -115 | 57 | W | Yes |
| HT: Stroud O25.5 completions | -105 | 32 | W | Yes: OT helped |
| HT: Saquon O58.5 rush yds | -115 | 43 | L | No: PHI shut out 27-0, run game died with Milton |
| HT: Chase Brown O4.5 catches | +100 | 4 | L | Near miss |
| HT: Hubbard O29.5 carries | -105 | 31 | W | Yes: CAR led all half 2 |
| HT: Otton O5.5 catches | -135 | 9 | W | Yes |
| HT: St. Brown O8.5 catches | -160 | 10 | W | Yes |
| HT: Caleb Williams O15.5 rush yds | -110 | 20 | W | Yes |

- Halftime overrides ("no blocks", user Dec 13) went 7-2, +3.96u flat. Card + halftime model picks 8-2, +4.99u.
- Lesson (N20 candidate, needs more games): a halftime rush-yards over for a trailing team's back (Saquon, down 17)
  lost; the volume picks that matched the score (leader's carries, trailer's catches) went 7-1.
- Challenge balance after Young: $452.34.
- 4pm: 7 bold pregame alt-line overs logged (Bowers 80+, Evans 70+, CMC 50+ rec, Deebo 20+ rush, Darnold 15+ rush,
  Skattebo 40+ rush, Charbonnet 90+), and 5 halftime overrides (CMC O69.5 rush yds, Deebo O4.5 rec, Bech O19.5 rec yds,
  Likely O63.5 rec yds, Darnold O1.5 rush yds). Grade in the Dec 14 review.

### Dec 13 SNF, BUF @ GB deep dive (user asked for "the deepest analysis"): no pregame bets
- Page: https://claude.ai/artifact/VajxYSzsDQayq5Pj5PnHGZ
- Market: BUF -2.5 everywhere (opened GB -1.5), total 51.5 (opened 49.5); model BUF by 3.4, total 49. Lambeau 28-33F,
  about 6 mph, dry. Rousseau OUT (BUF's top edge rusher); Jacobs active; GB OL Banks/Rhyan/Monk questionable.
- Profile: BUF lowest pass rate (48%), #1 in carries; GB highest pass rate (62%), 3.1 ypc; GB pass D 3rd in YPA allowed.
- Script split (similar lines, scaled to market 58% BUF): BUF 8+ 28%, BUF 1-7 30%, GB 1-7 22%, GB 8+ 20%.
- Audit dropped all four: Allen U225.5 (edge only from his last 3; season base -0.5%), Cook O20.5 carries (GB's
  30.3 carries faced is a 2-game script blip; 27.5 through week 10; corrected +1-3%), SGP1 (under leg in a parlay
  breaks N5; Cook leg blocked), SGP2 (fair +315 via `parlay_script`, not the +239 from my hand sim; legs conflict).
- N20. (Dec 13) A defense's carries or attempts faced over its last 2 games is script, not identity: check the
  season number before using it (Cook carries). Price SGPs with `staking.parlay_script`, never a hand sim, and keep
  unders out of them (N5).

### Dec 13 4pm grades (none confirmed placed)
- Bold pregame alt-line overs (user: "be bold", blocks overridden): 1-6, -$12.87. Only Skattebo 40+ rush (45) won;
  Evans 18, Deebo 2 rush, Darnold 0 rush, Charbonnet 65, CMC 37 rec, Bowers 55. Read: hit-rate floors at plus money
  were mostly priced right by DK; 4-of-5 recent games is not an edge by itself (same lesson as the NBA floors list).
- 4pm halftime overrides: 2-5, -$11.79 (Deebo 6 rec W, Bech 54 W; CMC 69 vs 69.5, Likely 66 vs 70.5, K. Allen 29,
  Corum 18, Darnold 0). SEA and SF won comfortably, so the leaders ran the clock and the trailing teams' catches
  never came.

### Dec 13 SNF result: BUF 40, GB 37 (Bills came back from 23-7)
- Yaron's own live SGP D404 (Kincaid 40+, Cook 20+ rec, Jacobs 10+ rec, DJ Moore 80+, Shakir 60+ rec yds; +4100,
  $120): **cashed out for $1,016.71 (+$896.71)**. Right call: Kincaid finished with 38, so the ticket would have lost.
- Our halftime re-check (GB 23-13): Shakir O59.5 (68) W, DJ Moore O80.5 (98) W, Kincaid O37.5 (38) W; Kaleb Johnson
  O2.5 rush had no carries (void in our log). Jacobs O77.5, dropped at the half, finished 76.
- Read: the trailing-team receiving script at the half was right; Allen went 28/34, 256, 4 TD. The pregame "no bet"
  held: Cook got only 14 carries (96 yds), Allen 256 pass yds (the under we dropped would have lost).
- Correction (Dec 14 review): Kaleb Johnson O2.5 rush yds was a loss, not a void. He played 2 offensive snaps (nflverse
  snap counts), and DK settles that as action. SNF halftime: 3-1. Dec 13 halftime overrides: 12-8. NFL live model
  calibration and the override record: history/reviews/2026-12-14.md.

### Dec 19 (Sat, week 15): SEA 25 @ PHI 17, CHI 28 @ BUF 34. No card, no Challenge bet (grades: history/reviews/2026-12-20.md)
| Dropped candidate | Price | Final | Would have | Read right? |
|---|---|---|---|---|
| Milton U29.5 att (Challenge) | -119 | 24 | W | Drop right (N4: 25% raw edge; 11:47 market BLOCK). The under came in only because Milton was hurt at 7:15 of the 4th with PHI down 22-17; McKee threw the last 6 (PHI 30) |
| Allen U255.5 pass yds (Challenge) | -111 | 296 (17/28, 4 TD) | L | Drop right (N14: established elite QB; CHI missing 2 DBs; total 56.5, finished 62) |

- Every NFL BLOCK/WARN side in the two Dec 19 preflight files, graded as if bet: 22-36 (-10.37u); anytime TDs 2-11.
- **NFL pregame model vs DK, every saved board Nov 29 - Dec 19 (2,025 two-sided props):** Brier 0.2844 against
  0.2466, best blend weight 0.00, every stat worse than DK. The model's 10%+ under leans won 49.5% (-7.9%, 501), its
  QB-stat under leans 48.6% (-8.3%, 107). This backs N4 and N14. Fitting NFL's own weight is a proposal (review
  Dec 20 #5); nothing changed yet. `history/analysis/review-2026-12-20/nfl_calibration.py`.

### Dec 20 (Sun, week 15): 12 games. No card, no Challenge bet (grades: history/reviews/2026-12-21.md)
| Dropped candidate | Price | Final | Would have | Read right? |
|---|---|---|---|---|
| Sanders U32.5 att (Challenge, `select` $9) | -119 | 25 (15/25, 2 INT) | W (+$7.56) | Rules followed (N4 26% raw edge, N14), result against. NYG -2.5, 41.5: CLE led 10-0 at the half and 10-7 after three and ran 28 times; NYG won 21-13. The N18 "trailing QB" read was thin for a 2.5-point dog |
| Rudolph U29.5 att | -105 | 43 | L | Drop right: 13-13 after OT, about 10 attempts in OT and over in regulation too |

- The other N14 WARN unders: Daniels U1.5 TD L, Burrow U2.5 TD W, Chase Brown U14.5 att W (13; CAR won 45-20), Sanders
  U0.5 INT L, Geno Smith U19.5 cmp W (18; NYJ won 35-14) and U0.5 INT L, Higbee U3.5 rec W, Klare U0.5 rec L, Mendoza
  U0.5 INT L, Aaron Jones U9.5 att W. With Sanders and Rudolph: 6-6, -0.61u. INT unders 0-3.
- **Rain at GB (--wx flag):** KGRB had light rain until just before the 18:00Z kickoff and again 19:15-19:31Z, 34-37 F,
  wind 5-9 mph. GB 28, MIA 7 (total 45.5, finished 35). Love 21/31, 215 (U31.5 att, U22.5 cmp, U283.5 yds); Willis 9/15,
  110. Two-sided passing and receiving overs hit 10 of 28 against DK's 50%. One game, same direction as N20.
- Every NFL BLOCK side graded as if bet: 64-72 (+16.21u); anytime TDs 7-25 (+11.70u: Love, Prescott, McGowan, Virgil,
  Tracy, Ayomanor, Bryant); without TDs 57-47 (+4.51u).
- **NFL pregame model vs DK, every saved board Nov 29 - Dec 20 (2,491 props):** Brier 0.2808 against 0.2461, best
  weight 0.00 (0.10: 0.2463; 0.20: 0.2472). Dec 20 alone (466) was the model's first good big slate: best weight 0.20,
  QB-stat under leans 13-9. The weekly learn (Dec 21) fits one weight for all bets with a 0.10 floor.
  `history/analysis/review-2026-12-21/nfl_calibration.py`.

### Dec 24 (Thu, week 16): HOU 17 @ PHI 13, rain all game (--wx PHI). No card, no Challenge bet (grades: history/reviews/2026-12-25.md)
- Every staked side BLOCK (12 at 11:47, 15 pre-kick); as if bet the 20 distinct sides went 6-14, +2.07u (Moreau ATD
  +1200 the only reason it's positive; without TDs 5-13, -8.93u).
- **Rain (KPHL: heavy at kickoff, light to moderate all game, gusts 20-25):** QB volume overs 0 of 6 (Stroud 16/28 114,
  McKee 14/26 119), passing and receiving overs 7 of 30 against DK's 47%, rushing overs 6 of 8. Weather homes since
  Dec 6: passing and receiving overs 45.1% (366 props, 10 games) against 54.4% elsewhere, DK about 49.6% in both.
- **QB change (McKee for Milton):** the model priced McKee from his October starts (36.8 att, 208 yds) with no weather;
  DK was closer on every line. QB-change sides at the gate since Dec 6: 12-15; the QB's own lines 0-5.
- **Fresh lead-back absence (Saquon, played Dec 19):** split backfield, Dillon 37 snaps / 14-44, Bigsby 20 snaps / 12-69
  and a TD. The model had both at backup roles (Bigsby 6.2 carries, 99% on his unders: 3-3). The line-vs-season and
  model-far-from-line BLOCKs caught it; the model has no usage shift for a new RB1 absence.
- **NFL pregame model vs DK, 13 slates (2,593 props):** best weight 0.00 (0.10 costs 0.0004); Dec 24 was its worst slate
  (0.3697 against 0.2386). `history/analysis/review-2026-12-25/nfl_calibration.py`.
