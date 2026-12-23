# What the market knew: our model vs the line (NBA pregame boards Nov 25 - Dec 13)

Prompted Dec 14 by Quickley (model 8.9 assists, every book at 6.5). 4,678 graded props on 17 slates
(priced boards joined to box scores; DNPs dropped). Script: gap_study.py.

1. The market is calibrated; our model is not. Where the market said 55.5% the over hit 55.4%. Where our model
   was 20%+ above the line it said 62.5%; the over hit 54.1% and the market had 53.4%. Every such over at DK's
   price: -4.7% (n=1105).
2. Recent form adds almost nothing once the season average and the line are known. Least squares,
   actual ~ season + last 5 + line: the last-5 weight is 0.04 (pts), 0.09 (ast), 0.09 (reb); season 0.25/0.33/0.22.
   Hot streaks are mostly noise, and the books treat them that way.
3. The worst spot is an injury boost on top of a hot run (usage factor 1.05+ and last 5 at 1.25x the season):
   hit 48.6%, model 65.3%, market 51.3%, -11.7% (n=109). The hot run already happened without the missing
   teammate, so adding the usage boost counts the same absence twice. Quickley and Barnes on Dec 14 were this case.
4. Where the model may still add something: assists overs with a 20%+ gap hit 58% (market 53%, +2% at DK,
   n=288); rebounds overs with a 20%+ gap and no boost/hot run hit 61% (+8%, n=75). Too few to bet on yet.
   Points overs with a 20%+ gap are the model's worst (-17% clean, n=65).
5. Least squares, actual ~ model mu + line: points 0.21 mu / 0.75 line, assists 0.32 / 0.61, rebounds 0.27 / 0.71.
   The line carries most of the information, which matches the weekly learn's best-fit model weight (0.10).
