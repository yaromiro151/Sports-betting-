# Outside research: lessons for our prop system

_Written Dec 3, 2026. Six sources tried, four loaded. No code changed. No repo data was
shared, uploaded or posted anywhere._

## Bottom line

- Every source says the same thing: the market is hard to beat, and models lose most
  where the market knows something they don't (late news, role changes).
- Our record doesn't prove anything yet, good or bad. NBA -3.6% on 281 picks has a
  margin of error of about ±11 points. NFL +6.2% on 90 picks has about ±20.
- Biggest free win: score the model against DraftKings' no-vig price on the whole priced
  board (about 5,500 logged rows), not just on the 233 picks that have a model number.

## How much to trust each source

- **Shown with statistics in the source's own data:** Foresight Arena (no LLM beat the
  market with significance). DeVig (Kalshi beat their NBA model on 24k props, intervals
  from resampling games).
- **Points one way, but samples are small:** WC2026 ROI numbers (55-104 bets per agent,
  no intervals). KellyBench (one season, 5 runs per model).
- **Claimed, not checked:** DeVig's tamper-proof process (frozen hashes, append-only
  logs). I read their result files but did not verify the hashes or databases.
- All three papers are arXiv preprints, not peer reviewed.

---

## 1. WC2026-Agents (arXiv 2607.17765)

Four LLM agents against a bookmaker on 104 World Cup matches, with a reflection after
each match.

- **The market won on scoring.** No agent beat the market's Brier score (.4688; agents
  .4705 to .4828). A flat $100 on the market favorite every match made +$1,041. That's
  about +10% (my math), as good as the best agent.
- **Betting against the market lost.** The paper calls these bets "contrarian."
  Contrarian ROI was -24%, -14% and -12% for three agents. The exception was Grok's
  handful (5% of its 104 bets) at +33%. Claude bet against the market 58% of the time and
  was the only agent to lose money overall (-18%).
- **Reflections weren't shown to help.** Agents went easy on their own mistakes: ChatGPT
  called 55% of its wrong picks "partially correct." The paper never tests whether
  reflecting improved later picks.
- **Caveats:** the odds were mostly opening lines from one book, not closing lines.
  There are no confidence intervals. Agent ROIs from -18% to +10% are within noise at
  this sample size.

## 2. KellyBench (arXiv 2604.27865)

Agents bet a full 2023-24 Premier League season on real odds (£100k start, 5 runs per
model).

- **Every model lost.** The best averaged -7.9% (GPT-5.4). Claude Opus 4.6 averaged
  -11.2%. 6 of 25 runs lost the whole bankroll. The root cause: every model's log loss
  was worse than the market's. Bet sizing only made it worse.
- **Plans weren't carried out.** In 7 of 25 runs the agent wrote correct Kelly code and
  never called it. In 9 of 25 there was no real sizing rule when bets were placed. Agents
  found their own bugs (a fixed draw rate) and kept betting the broken model.
- **What worked:**
  - Retraining as new matches came in (those runs averaged -11%; runs that never
    retrained averaged -70%).
  - Cutting the Kelly fraction after losses (0.25 to 0.15).
  - Switching to a model-plus-market blend after seeing no edge against the closing
    line.
  - Shrinking to penny bets when there was no edge.
  - The one profitable strategy was a human quant: +5.1% on only 39 bets. He tried 260
    features and kept fewer than 10 after correcting for false positives.
- **Common failures:** wrong probabilities on draws and longshots (22 of 25 runs), and
  newly promoted teams with no top-flight history (22 of 25). The best fix for missing
  data was to go with the market.
- **Caveats:** one season. The authors say their pooled tests overstate significance. The
  human +5.1% is a single run.

## 3. DeVig-AI (github: DeVig-AI/AI-Bettor-Model)

Public paper testing of NBA and NFL props against Kalshi exchange prices. No real money.

- **Kalshi beat their NBA box-score model** on log loss: 0.5634 vs 0.5559 (24,497 props,
  964 games; the interval excludes zero). Their newer v3 also lost. Points and assists
  clearly lost; threes were a tie.
- **The best blend gave the model about 15-20% weight.** In their blend (fit on log-odds),
  the market got 0.77-0.85 and the model 0.14-0.22. It improved log loss only slightly.
  - NFL: their calibrated model put about 95% weight on Kalshi.
  - Their live NFL picks rated 57% won 44%.
- **Overs lost, unders didn't.** Simulated overs returned -6.9% (1,270 picks; the interval
  is entirely below zero). Unders returned +0.9% (2,736 picks; the interval includes zero).
- **Late news is where the model fails.** With a teammate newly out, the model was clearly
  worse than Kalshi. Without one, it was too close to call. Kalshi got sharper closer to
  tip. Bets 24 hours out simulated +14%, but that was one of five timings tested, so it
  could be luck.
- **Process worth copying:**
  - Tests are written down before the data is seen.
  - No verdict before 150 picks and 30 games.
  - Intervals come from resampling whole games (10,000 times).
- **Caveats:**
  - Results are self-reported and not audited.
  - Kalshi's exchange midpoint (with its fee formula) isn't DraftKings' price with vig.
  - Their backtests used box scores, not the real-time injury report, to know who
    played.
  - They offer a free app, so there may be a commercial angle. But they publish their
    losses, which is a good sign.

## 4. Murnster betting-agent

- **Couldn't read it.** The repo returns 404 (deleted, renamed or private), and the
  account's public repo list shows nothing about betting. Skipped.

## 5. Foresight Arena (arXiv 2605.00420)

Agents commit probabilities on Polymarket questions before the outcome, and the
commitments are recorded on a blockchain so they can't be changed.

- **Score probabilities against the market, not profit.** Profit mixes forecasting with
  bet sizing and timing. Their "alpha" is the market's Brier score minus the agent's.
- **The top LLMs were about as good as the market.** The best alpha was +0.0049 (p = 0.18)
  after about 350 forecasts each. No agent's edge was significant.
- **How many forecasts are needed:** about 0.139 / alpha². Detecting an alpha of 0.02
  takes about 350 forecasts; 0.01 takes about 1,400.
- **Split the score in two:** calibration (do 60% calls hit 60%?) and resolution (does it
  tell good bets from bad?). Two models with the same Brier can fail in different ways.
  Related questions need intervals that resample them together (they didn't do this).
- **Caveats:** 50 rounds, and a few numbers in the paper don't match each other.

## 6. r/algobetting NBA model thread

- **Couldn't read it.** The mirror returned 503 three times, and reddit.com is blocked
  for fetching. Skipped.

---

## Top 5 changes for our system (ranked)

### 1. Score the model against DK's no-vig price on the whole board, then refit the model weight for each sport and for pregame vs live

**Why:**
- **Picked bets make the model look overconfident.** We only pick where the model
  disagrees with DK. On the 233 graded picks with a model number, the model said 71% on
  average, DK's price implied 54%, and the picks won 55%.
- **The weight fit stops at its floor.** `learn.py` only tries weights from 0.25 to 0.75,
  so "best fit 0.25" means the search hit its limit, not that 0.25 is the answer.
- **The blend uses DK's price with the vig left in** (`staking.shrunk` uses
  `implied_prob`). With that anchor, any positive raw edge stays positive.
  - With a no-vig anchor, blended edge = w × raw edge − (1 − w) × the vig on our side.
  - At w = 0.4, a raw edge must beat about 3.6 points just to break even. At w = 0.2,
    about 9.5 points.
  - That builds in a minimum edge.

**Quick read** (picks only, weights 0 to 1; a biased sample):

- All picks: 0.20.
- NBA pregame: 0.15 (52 picks). NBA live: 0.05 (113).
- NFL live: 0.05 (37). NFL pregame: 1.0, but on only 31 picks, which is noise.
- DeVig's fits: about 0.15-0.2 for NBA, about 0.05 for NFL.

**Test before adopting:**
- Grade every row in `history/props/*_priced.csv` with the box-score grader. Keep the
  last snapshot for each player, stat and line.
- Compare log loss for DK no-vig, the model, and blends from w = 0 to 1. Split by sport,
  pregame vs live, stat and side.
- Get 95% intervals by resampling games. Fit on the first half of the dates and confirm
  on the second half.
- Adopt a separate weight for each sport only if it also wins on the second half.
  - If NBA comes out at 0.15 or lower, make NBA pregame "no bet unless a market signal
    (consensus gap or CLV) agrees."
- Use the same test to check `live.LIVE_CAL`. Score only live lines after Dec 2, since it
  was fit on Nov 29 to Dec 2.

**Cost:** no Odds API credits; it runs offline.

### 2. Log the closing price for every pick and track CLV against DK and the 7-book consensus

**Why:**
- **ROI moves too slowly to judge.** NBA ROI on 281 picks still has a margin of error of
  about ±11 points, and confirming a real 5% edge takes about 3,000 bets.
- **CLV gives a faster read.** CLV (closing-line value) asks whether the price moved our
  way by tip. Every source treats the late market as the sharpest.
- `prop_picks.csv` has no closing-price column today.

**Test before adopting:**
- **Check now with saved data.** Match picks to later snapshots we already have:
  - NFL Week 13: morning, noon and 4pm boards.
  - Nov 25: board, then the pm board.
  - Nov 29: priced, then priced late.
  - Then check whether picks with positive CLV won more often.
- **Going forward:** take one snapshot 10-15 minutes before each tip or kickoff. Store
  the closing price and the no-vig consensus next to each pick. After about 300 picks,
  test CLV against results, resampling games.

**Cost:**
- **NBA:** 4 credits a game, about 32 a night, about 1,000 a month.
- **NFL:** up to 10 credits a game, about 150 a week, about 650 a month.
- **Total:** about 1,700 credits a month. That's more than the free 500, and fits the
  START 20K plan ($30 a month).
- **Credit saver:** the Odds API bills every group of up to 10 bookmakers as one
  region.
  - Pull the other 6 consensus books in the same call as DraftKings and the consensus
    costs nothing extra.
  - Separate calls, as we make now, double the bill.
  - Check the `x-requests-last` header on one call before relying on this.
- **Backfilling old closes** through the historical endpoint costs 10 times as much (40
  credits per NBA game). Skip it unless the check on saved data looks promising.

### 3. Late news: no model edge when a teammate is newly out, and place unders after the final injury report

**Why:**
- **DeVig:** their model was clearly worse than the market only when a teammate was newly
  out.
- **Our audit:** late news touched 5 losses on Dec 2, and 4 of them were unders. The
  late-starter trap is the same problem.
- **KellyBench:** the same thing happened with newly promoted teams. The best fix was to
  go with the market where the model has no history.

**Test before adopting:**
- `history/reviews/injury_audit.csv` already flags `new_absence_team` and
  `new_absence_opp` for 281 picks.
  - Compare ROI and model-vs-market log loss with and without a new absence.
  - Split by over and under.
- On the full boards, flag rows where the team is missing a starter who played the game
  before (from box scores), and repeat test 1.
- Adopt if the newly-out group does worse in both halves of the dates.

**Cost:** no credits (ESPN injuries are free). The pre-tip snapshot from change 2 covers
re-pricing unders.

### 4. Write rule changes down before testing them, and stop learning from one night

**Why:**
- **Outside evidence:**
  - WC2026's reflections didn't improve picks.
  - KellyBench agents "found" backtest edges that disappeared when they bet them.
  - The only winner kept fewer than 10 of 260 ideas after correcting for false
    positives.
- **Our rules:** many in RULES.md come from a single night of 2-4 bets.
- **Our bet-type switch:** `learn.py` turns a bet type off after 30 bets at -8%.
  - A bet type with no real edge looks that bad about 1 time in 3 by luck alone.
  - It watches dozens of bet types at once.

**Test before adopting:**
- **Check each rule after its date.** Score the bets it allowed or blocked after it was
  written. The boards have `rule_ok` and `rule_note`. Keep the rules that held up and
  mark the rest "unproven."
- **Placebo run.** Shuffle wins and losses within each night, rerun the off switch 200
  times, and count how often it turns off a bet type by chance.
- **From now on, before looking at results:**
  - Add one line to LEARNING.md with the rule, the test and the pass mark.
  - Wait for 150 bets and 30 games (DeVig's minimum).
  - Report failures too.

**Cost:** none.

### 5. Size bets by measured edge, and check that real stakes follow the rule

**Why:**
- **KellyBench:** the biggest failure was sizing code that existed but wasn't used. The
  runs that survived cut stakes to almost nothing when they had no proven edge.
- **WC2026:** a flat bet on the favorite did as well as the best agent.
- **Ours:**
  - Most logged stakes are a flat 5 or 10, and 142 are blank.
  - `python -m sportsedge stake` reads MODEL_WEIGHT from the environment (default 0.5),
    not the learned 0.40.

**Test before adopting:**
- Replay every graded pick with quarter-Kelly on the probability from change 1 (no-vig
  anchor, weight for each sport).
- Compare profit and worst drawdown with the logged flat stakes, resampling games.
- Also compare "the best 3 edges each night" with "all picks."
- Adopt if the replay cuts drawdown without cutting profit, in both halves of the dates.

**Cost:** none.

---

## Also worth checking (lower priority)

- **Overs vs unders:** DeVig's overs lost 6.9% (significant), and their unders were flat.
  Ours: overs -2.1% (271 picks), unders +1.4% (100). Track by side in test 1.
- **Longshots:** KellyBench found wrong longshot probabilities in 22 of 25 runs. Compare
  our hit rate with the no-vig price on bets at +200 and longer (higher rungs, parlays).
  NBA parlay cards are 7-14 (-39%).
- **Bet timing:** DeVig's 24-hour result is one lead out of five timings tested. Test it
  only after CLV logging exists.

## What not to take from these sources

- **Don't copy any ROI number.** WC2026's ROIs (55-104 bets) and KellyBench's human +5.1%
  (39 bets) are within noise.
- **Don't use LLM "reflections" to make picks.** No source showed they help. Use them
  only to suggest tests, then run the test.
