# How much do players vary, and can the next game be predicted? (user, Dec 30, 2026)

35,295 player-games over three seasons (18+ minutes a game, 8+ earlier games) and 9,676 DK lines on 32 nights (Nov 25 - Dec 29).
Rules were fixed first in PLAN.md. Fitted on 2024-25 and 2025-26, judged on 2026-27. Items marked (after) were not in the plan.

## 1. Why they vary
| Stat | Average | Typical swing | Plain counting luck (approx.) | Minutes |
|---|---|---|---|---|
| Points | 13.8 | 6.5 | 71% | 28% |
| Rebounds | 4.9 | 2.6 | 74% | 21% |
| Assists | 3.2 | 2.0 | 80% | 14% |
| Threes | 1.6 | 1.4 | 86% | 11% |

The two columns are measured separately, so they needn't add to 100%. Steals, blocks and turnovers are 90%+ luck.

## 2. What predicts the next game (error cut on 2026-27, on top of his own average)
| Signal | Points | Rebounds | Assists | Threes |
|---|---|---|---|---|
| Starting or not | 2.7%* | 2.4%* | 2.5%* | 1.2%* |
| Teammates out | 2.2%* | 0.7%* | 1.6%* | 0.4%* |
| Recent form | 0.9%* | 0.3% | 0.3% | 0.3% |
| Volume and minutes trend | 0.5% | 1.1%* | 0.8%* | 0.2% |
| Opponent, overall | 0.3% | 0.3% | 0.2% | 0.0% |
| Opponent, by position | 0.3% | 0.4%* | -0.1% | -0.1% |
| Home, past games v this team, spread and total | nothing | nothing | nothing | nothing |
| **Everything together** | **4.9%*** | **3.6%*** | **3.7%*** | **1.4%*** |

\* range by night stays above zero.
- Moved into the lineup: 1.26x his average in points (258 games). Moved to the bench: 0.88x (158). Much more scoring out than usual: 1.12x (1,273).
- Hot: last 3 at 1.3x+ his average (1.51x on average) -> next game 1.15x, with minutes at 1.09x. Cold: 0.55x -> 0.92x, minutes 0.92x.
- A big game (1.4x his average in points): 40% of the time in the tenth the signals like most, 13% in the tenth they like least.
- Being swingy is a real trait in points and threes (next miss 1.10x and 1.17x for the swingiest third, 0.85x for the steadiest), not in
  rebounds or assists.

## 3. Does any of it beat DK? No
- 52 tests: 2 under p 0.05 (2.6 expected by chance), 0 under the 0.001 bar.
- Planned combined model, second half of the nights, 3%+ edge: -3.7% on 1,556 bets (-9.9% to +2.4%). The study projection against the
  line: +7.4% on 486 (-3.3% to +18.1%). **Fails the bar.**
- (after) Starting the test earlier, on more nights: -2.3% on 736 (-11.8% to +7.1%). Late news isn't the reason for the +7.4%: without the
  two late signals it's +6.8% in the planned half, -1.9% walk-forward.
- (after) Tenth the signals like most: players came in at 1.19x their average, but DK's lines were already at 1.14x. Overs -5.5%.
- (after) **Cleared tonight's line in 5 of his last 5: the over hit 49.8%, DK priced 53.0%, -11.7% (285).** 0 of 5: 44.2% v 45.9%.
- (after) By stat, every line: rebounds overs -12.6%, unders -0.5% (2,588). Assists unders -8.8% (2,143). Points and threes about -4% to
  -8% either way. Watch item only.
- (after) Threes overs from the projection +28% to +37% on about 90 (one of 16 slices). Watch item only.

## 4. What does work: floors and ceilings
`sportsedge/ranges.py`: centered on DK's line and no-vig price, with the measured swing. Dec 13-29: floors said 86%, hit 85% (4,750);
ceilings said 15%, hit 14% (5,311).
- (after) The lowest of his last 5 is reached again 85% of the time overall. Where it sits above the tool's floor, only 69% (2,042).

## 5. A flaw in the live model
- (after) The live points model assumes too little swing (`DISPERSION["pts"]` 0.05, measured 0.13). When it was 65%+ sure on points it said
  73% and hit 50% (725 lines). Rebounds 70% -> 55%, assists 71% -> 59%, threes 71% -> 62%.
- (after) The study projection without the two late signals has 2-4% less squared error than the live one in all four stats. It's still
  behind DK's price (log loss, points: live 0.742, study 0.717, DK 0.692).
- **Proposed, not changed (needs the user's OK):** replace the live pregame NBA projection and spread with the study's.

## Limits
One season of DK lines (32 nights). Prices are the last ones saved, a median 2.2 hours before the tip. Who sits and who starts are taken as known.
The spread is missing for 2024-25. NBA only.

Files: pull_box.py (box scores, to a scratch folder), features.py, study_ab.py, study_c.py, study_de.py, study_news.py, study_ranges.py,
study_live_model.py, study_last5.py.
