# Variability study: rules fixed before looking at any result (Dec 30, 2026)

Question (user, Dec 30): model how much individual players vary from game to game in every prop, and find any signal that
reliably predicts a hot game, a line beaten or an under.

**Data.** NBA box scores 2024-25, 2025-26, 2026-27 (ESPN). DK lines and no-vig prices saved Nov 25 - Dec 29, 2026.
Stats: pts, reb, ast, 3pm, stl, blk, tov, pts+reb+ast. DK lines are saved for the first four only.
Player-games: 8+ earlier games this season, 18+ minutes a game, and he played. Everything used is known before the tip
(who sits and who starts are taken as known at the tip).

**A. How much do they vary, and why.** Per stat: typical swing, how much is minutes, how much is plain counting luck, how
much is explained by anything known before the game. Is a player's own volatility a lasting trait (this half against that
half, last season against this one)?

**B. Can the next game be predicted.** Fit on 2024-25 and 2025-26, test on 2026-27 only. Start from his own average, add one
signal group at a time: recent form, streak, shooting luck, volume and minutes trend, opponent (overall and by position),
rest, home, game line (spread, total), teammates out, starting or not, past games against this opponent, own volatility.
A signal "works" if it cuts the test-season error, with a range by game date that stays above zero.

**C. Does any of it beat DK.** Over/under result against DK's no-vig price, one row per player, stat and day (last saved
price before the tip). Same signals, split into fifths using cut points from the two earlier seasons. 13 signals x 4 stats
= 52 tests, so a single p-value has to be under 0.001 to count (0.05/52). Then one combined model: fit on the first half of the nights,
bet the second half at DK's real prices when the edge is 3+ points. It counts only if the return's 95% range (by game) is
above zero.

**D. A usable tool.** Floors and ceilings per player and stat (the 10%, 25%, 75% and 90% marks). Judge it by whether the real results land
where it says on 2026-27. It describes the range; it gets no stake unless C passes.
