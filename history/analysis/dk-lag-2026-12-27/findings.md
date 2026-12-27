# Betting DraftKings when it lags the sharper books: no edge found (Dec 27; user OK)

Data: 109 saved odds snapshots, Dec 3-27, 37,928 pregame prop rows (28,849 with a result). TDs left out. Rules were set
before any result was read (top of `dk_lag.py`): one $1 bet per player, stat and day, at the first snapshot where DK's
price beats the fair price by the threshold. Intervals resample whole games.

| Test | Bets | Hit | Break-even | Return | 95% range |
|---|---|---|---|---|---|
| **Main: Pinnacle fair price, 1%+ edge** | 330 | 47.6% | 50.0% | **-5.5%** | -15.5% to +5.8% |
| - NBA | 217 | 51.2% | 50.3% | +2.2% | -10.5% to +15.7% |
| - NFL | 113 | 40.7% | 49.5% | -20.2% | -36.4% to -1.7% |
| Pinnacle, 0%+ | 973 | 48.4% | 50.7% | -4.9% | -10.8% to +1.3% |
| Pinnacle, 2%+ | 77 | 45.5% | 49.1% | -8.6% | -29.7% to +12.0% |
| 3+ other US books, 0%+ | 532 | 49.1% | 47.3% | +4.2% | -5.0% to +13.4% |
| 3+ other US books, 1%+ | 98 | 48.0% | 45.2% | +7.6% | -16.8% to +35.0% |
| Every prop, better side (Pinnacle), no filter | 5,243 | 49.8% | 52.3% | -5.3% | -7.9% to -2.7% |

1. The main test returned -5.5%, the same as betting the better side of every prop (-5.3%).
2. The bets didn't beat DK's closing number. Where a later snapshot exists (204 bets), DK's last no-vig price was 1.6
   points worse than the price paid. No filter: 2.6 points worse. The filter recovers about 1 point of DK's margin, not
   all of it.
3. The 3+ books version is positive but unproven: every range includes a loss, it is one of eight versions tried, and
   its line value is negative too (-1.4 points at 0%+, 353 bets; -1.0 at 1%+, 67 bets).
4. What this can't rule out: a small edge. 330 bets gives a range of about 10 points either way. Snapshots are taken a
   few times a day, so a lag that lasts only minutes isn't in this data.

Decision: not a bet. No rule or stake changes. The snapshots are saved anyway, so re-run the script when the 3+ books
1%+ group reaches 300 bets (98 now).
