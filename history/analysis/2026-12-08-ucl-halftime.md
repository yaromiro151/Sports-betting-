# Dec 8 — Champions League halftime model (prototype, untested)

Matches at halftime (13:33 ET): Viking FK 2-1 Feyenoord; Villarreal 2-1 Sabah FK.
Code: research/soccer/ucl_ht.py (model) and ucl_cmp.py (vs Pinnacle fair and DK live, 0.30 shrink).

Method (parameters from a research pass with sources: Dixon & Robinson 1998, Clegg et al., Wunderlich & Memmert):
- Pregame Poisson rates fitted to de-vigged 1X2 + total (Viking 1.88/1.60; Villarreal 3.06/1.16, draw+total only).
- 2nd half = 57% of match goals (incl. ~6.4 min added time).
- Home side 1-0 up: leader x0.88, trailer x1.20. Red card: 10 men x0.7, extra man x1.4.
- 1st-half shots as xG (0.10 per shot), Gamma-Poisson with prior strength = E(90): weight <= ~1/3.

Result: 2nd-half goals expected 2.07 (Viking game) and 2.39 (Villarreal). Every DK price was within ~1 pt of
fair or worse after the shrink; best was Feyenoord ML +700 (+0.9%). No bets. Biggest model-market gap:
Villarreal total 5.5 (model 43% over vs Pinnacle 52%) — likely the rough pregame fit (no moneyline available).
Leans not logged (tracker can't grade soccer). Grade by hand: finals vs model numbers above.
