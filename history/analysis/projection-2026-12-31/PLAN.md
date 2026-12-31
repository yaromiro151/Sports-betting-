# Replacing the live NBA pregame projection (user OK, Dec 30: "Yes to replace current nba projections")

Written before any result was seen.

- **What:** `props.price_board` stops using 0.6 season + 0.4 last 5, times opponent, 0.96 on a back-to-back, times the usage layer. It uses
  the Dec 30 study's projection instead: season average with last season as a prior, then small weights (ridge) on recent form,
  minutes and shot trends, shooting luck, the opponent, rest, teammates out, and starting or not. Spread: measured, not 0.05.
- **Left out from the study's list:** things worth nothing there (home/road splits by opponent, past games v this team, streaks,
  volatility, game line) and the by-position opponent factor (needs positions the live box doesn't have; 0.4% on rebounds).
- **One code path:** `sportsedge/projection.py` builds the features for training and for tonight.
- **Fit** on 2024-25 and 2025-26 only. **Judge** on 2026-27, on DK lines (Nov 25 - Dec 29), replayed day by day with the box as it was
  that morning, expected starters (not the real ones), and the absences known before tip.
- **Pass:** less squared error than the live projection in all four stats, and a lower log loss at DK's line in all four.
  If it fails, nothing is switched and the user is told.
- **Not touched:** model weight 0.10, stakes, bet-type switches, BLOCKs, the halftime model (its spread stays `props.DISPERSION`).
