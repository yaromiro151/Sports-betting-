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

## 3:00 ET matches — halftime run (20:52Z)

| Match | HT | 1H shots (on target) | Model 2H goals | Result % H/D/A |
|---|---|---|---|---|
| AEK v Galatasaray | 1-1 | 5(2)-14(3) | 1.84 | 25/32/43 |
| Roma v Sporting | 0-0 | 5(1)-8(2) | 2.03 | 46/30/24 |
| Aston Villa v PSG | 1-0 | 11(4)-6(0) | 2.21 | 55/24/21 |
| Barcelona v Man City | 1-0 | 10(4)-2(2) | 2.01 | 71/19/10 |
| Bayern v Slavia | 1-3 | 11(4)-4(3) | 2.80 | 30/23/47 |
| Napoli v Club Brugge | 1-1 | 6(2)-10(4) | 2.04 | 39/30/31 |
| Man Utd v RB Leipzig | 1-0 | 3(3)-14(3) | 2.20 | 48/26/26 |

No red cards in the 1st half.

**Bets: none.** The biggest DK probability gaps after the 0.30 shrink were all under 2 points (best: AEK–Gala Over 4.5 +251, +1.8 pts; Gala ML +185, +1.1 pts; Sporting +450, +1.4 pts). That's within the noise of an untested model, and the 2nd half kicks off before the auditor could clear anything.

**Data issue found: stale Pinnacle feed.** For Bayern 1-3 Slavia, Pinnacle (via the Odds API, last_update 20:52:08Z) still showed Bayern -153 / Slavia +486 and O5.5 47%, which are 1-2-era prices. The raw comparison showed fake edges of +19 pts (U5.5 +298) and +14 pts (Bayern ML +180). Fix: `ucl_cmp.py` now replaces Pinnacle with the other books' median no-vig whenever they disagree by more than 10 pts (`STALE_GAP`), and prints a `STALE?` line.

**Live 2nd-half scorer odds** (median implied ** 1.12, 3 US books; no live assist markets posted):
- AEK–Gala: Barış Alper Yılmaz 19%, Yunus Akgün 15%, Marin 10%, Majer 10%
- Roma–Sporting: Luis Suárez 22% (Roma players not priced)
- Villa–PSG: Dembélé 34%, N. Jackson 24%, Mayulu 22%, Akliouche 20%, Manzambi 18%
- Barça–City: Haaland 34%, Raphinha 32%, Gordon 21%, Adeyemi 16%, Olmo 15%
- Bayern–Slavia: Olise 43%, L. Díaz 39%, Karl 30%, Bischof 19%
- Napoli–Brugge: McTominay 21%, De Bruyne 19%, Lang 16%, Politano 15%
- Man Utd–Leipzig: Mbeumo 22%, Nusa 22%, Gruda 20%, Cunha 18%, Baumgartner 18%

**Early games graded (2nd half):** Viking–Feyenoord had 2 goals vs model 2.07 (Stensness 5%, Valente unpriced). Villarreal–Sabah had 3 goals vs model 2.39 (Solvet unpriced, Gueye 22% hit, Mikautadze unpriced). 1 of my 11 listed 2nd-half scorers scored; 4 of the 5 goals came from players I didn't list.
