# New NBA pregame projection: results (Dec 31, 2026)

User OK Dec 30 ("Yes to replace current nba projections"). Plan written first: PLAN.md. Code: `sportsedge/projection.py`.
**It passed the bar set in advance:** less squared error and a lower log loss than the old projection in all four stats.

Final check (`served.py`): 8,633 DK lines, 32 nights (Nov 25 - Dec 30), re-priced by the real `price_board` from each morning's box
score. Weights fitted on 2024-25 and 2025-26 only.

| Stat | Squared error cut (95% range) | Log loss old | new | DK | Best weight v DK, old | new |
|---|---|---|---|---|---|---|
| Points (2,441) | 3.0% (1.4 to 4.3) | 0.7411 | 0.7088 | 0.6921 | 0.00 | 0.00 |
| Rebounds (2,337) | 3.4% (1.8 to 4.9) | 0.6981 | 0.6893 | 0.6864 | 0.20 | 0.35 |
| Assists (1,874) | 2.2% (0.3 to 4.1) | 0.7007 | 0.6933 | 0.6849 | 0.10 | 0.15 |
| Threes (1,981) | 2.2% (0.5 to 4.1) | 0.6864 | 0.6807 | 0.6789 | 0.25 | 0.40 |

- **Still worse than DK in all four stats.** No edge.
- **Points stay unusable.** 65%+ sure: 221 lines (was 638), said 69%, hit 43-44% (was 51% unders, 46% overs). Best weight 0.
- **Rebounds and threes are closest to DK** (best weight 0.35 and 0.40; Dec 14+ the log loss is a hair under DK's in both). The weights
  are picked on the same lines they are scored on, so this is a watch item, not a reason to raise the 0.10.
- **Cold runs** (last 5 at or under 0.7x the season): the next game came in 1.05x the projection for points (old 1.17x), rebounds 1.03x
  (1.13x), assists 1.00x (1.10x), threes 1.03x (1.21x). After hot runs (1.2x+): 0.96, 0.97, 0.94, 0.98.
- **Hot run plus injury boost** (Dec 14 BLOCK, unchanged): 195 lines here, overs hit 56.4% against DK's 49.2%. That is the opposite of the
  Dec 14 study (48.6% on 109). For a review to re-test on new lines; nothing changed.

Limits: before Dec 14 the absences are "who really sat", which nobody knew in full that morning. From Dec 14 they come from the saved
news (last snapshot of the day), and the cut is 0.9-4.5%; for threes and assists that part alone isn't clearly above zero. The study that
picked the signals had already looked at 2026-27, so the check is not fully untouched data.

Found on the way: the first version of the features used full-season league averages, so each training game saw a sliver of the future
(about 0.02%). Fixed before use; `tests/test_projection.py` checks that a game priced as "tonight" equals the same game in training.
