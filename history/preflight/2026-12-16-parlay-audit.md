# Pick-auditor, Dec 16: the user's four +400 to +750 parlays

Audited 12:41Z (7:41 AM ET), before the 10:23 review and the 11:47 run. Inputs: `data/priced_2026-12-16.csv` (DK, 12:30Z),
`history/consensus/nba_2026-12-16T1230.csv`, ESPN injuries via `props.load_injuries()` (read 12:35Z), box scores
through Dec 15. Gate records: `history/preflight/2026-12-16-extra-mkt_legs1216.csv` (legs as singles, all WARN) and
`history/preflight/2026-12-16-extra-parlays1216_legs.csv` (legs with their tickets, all BLOCK).
Tips: LAC @ CHA and PHX @ DET 7:10 PM ET; NY @ NO and MIA @ MEM 8:10 PM ET.

## Verdict

| Leg | Team | DK | Verdict | Reason |
|---|---|---|---|---|
| Garland U6.5 ast | LAC | +104 | **DROP** | Under leg (rule 11). -1.7% at DK (-2.1% from his role since Ingram arrived). Over 6.5 in 8 of his last 10 and 7 of 8 with Ingram. Pinnacle's 0.504 is its own 6.5 line (exact match, not converted), but it stands alone: 5 books 0.462, DK no-vig 0.459. |
| Brooks U1.5 3pm | PHX | +141 | **DROP** | Under leg (rule 11). -0.3% at DK, the closest to the bar. 2+ threes in 7 of his last 10. Since Murray arrived he plays 31-36 min with 5-6 attempts a game, and tonight Gillespie (32 min, 11 3PA last game) is out for the first time. The model's lean is DET's three-point defense (0.86x), which the market already prices. |
| Hart U1.5 3pm | NY | -119 | **DROP** | Under leg (rule 11). -1.4% at DK. The best facts of the five: the hit rates agree (under in 7 of his last 10, 57% for the season), his minutes are down since Anunoby returned (32, 27), and there's no fresh NY absence over 20 min. But Pinnacle posts no line, the 5 books give only +0.9%, and NO is 22nd against threes. |
| Klay U3.5 3pm | MIA | -150 | **DROP** | Under leg (rule 11). -3.0% at DK. No edge at any anchor: Pinnacle's 0.601 equals the 0.600 break-even, and the 5 books' 0.578 is -3.6%. His last 5 (2.8 makes on a steady 8.4 attempts, against a 3.6 season) is a mild cold run, and a cold run is no reason for an under (checklist 11). |
| Goodwin U1.5 3pm | PHX | -114 | **DROP** | Under leg (rule 11). -1.5% at DK, and about -2.1% when re-priced at his season attempts (4.5 a game; the last 5 had 3.4 on the same 21 minutes). He's a bench guard whose minutes should rise with Gillespie out, which works against an under. |

| Ticket | Legs | DK | Verdict | EV: coded p / 5 books / Pinnacle |
|---|---|---|---|---|
| A | Garland + Brooks + Klay | +719 | **DROP** | -9.0% / -7.0% / +7.4% |
| B | Garland + Brooks | +392 | **DROP** | -4.2% / -3.5% / +7.3% (also under the user's +400 floor) |
| C | Brooks + Hart + Klay | +639 | **DROP** | -8.2% / -0.4% / +5.4% (Hart at the 5 books: Pinnacle has no line) |
| D | Garland + Hart + Goodwin | +605 | **DROP** | -8.7% / -5.9% / +4.8% |

`staking.parlay` gives $0 on all four. "Coded p" is the product of the `staking.single` probabilities (0.473, 0.412,
0.529, 0.570, 0.518), with legs treated as independent. The legs are in four different games, except Brooks and
Goodwin (both PHX), who share no ticket.

## Why (the three that matter)

1. **These are all-under tickets, and unders are singles, not parlay legs (RULES core rule 11; NFL N5).** The user has
   never changed the rule. Only the user can override it, and these BLOCKs are by rule, not information. The gate
   didn't catch it because preflight didn't know a pick was a parlay leg. It does now (MISTAKES #63, below).
2. **No leg clears the 1.5% bar at DK's own price** (`staking.single`: -0.3% to -3.0%), so none is a single either.
   The quoted "+4.7% to +7.5% EV" comes from using Pinnacle alone as the fair price. That's the mistake #19 pattern:
   checklist 12 makes Pinnacle the market check, not a second anchor for the edge. Against the 5 US books every ticket
   is negative. Back-test on 12 saved slates (`history/analysis/audit-2026-12-16/pinnacle_gap_backtest.py`): DK sides
   that Pinnacle priced as +EV went 54-49 (+1.8% ROI on 103, SE about 10 points, so no signal). Threes unders among
   them went 4 of 10, and threes unders the 3+ book consensus priced as +EV went 0 of 5.
3. **Rule 7: no leg on more than 2 tickets.** Garland is on A, B and D, and Brooks on A, B and C. DK makes Brooks 2+
   threes 61%, and one make past the line sinks three of the four tickets.

## Replacements

None pass. On the 12:30Z board, no over is rule-ok, market-ok, of an enabled type (points and threes overs are off in
`learned.json`) and over the 1.5% bar. The four cleanest overs, run through preflight
(`2026-12-16-extra-overs1216.csv`):

- Carter O7.5 reb: WARN, -1.8%
- Tatum O7.5 ast: WAIT on Pritchard, -2.2%
- Harden O6.5 ast: WARN, returning Mobley, -4.9%
- Fears O4.5 ast: WARN, NO trades, -5.0%

The earlier 50-side candidate run (`-extra-cands1216.csv`) had 45 BLOCKs and 5 sub-bar WARN/WAIT unders. Under rule
17, a board with fewer than 3 rules-approved edges means singles or nothing. Today it has none, so there is no
rules-legal parlay at these prices. The 11:47 run re-prices everything. If a leg clears the bar then, it goes out as a
single (pregame under cap 1%, $5), not as a parlay leg.

## If the user overrides anyway

The BLOCK to name is rule 11 (unders as parlay legs), plus rule 7 if more than one ticket is played. If the user still
wants one:

- **C only (Brooks + Hart + Klay, +639), $5 maximum, and $5 total across all tickets.** It drops Garland (the hit
  rates run against him) and Goodwin (his role grows tonight). It's still -8% at our numbers. A and D carry both weak
  legs, and B is under +400.
- Any stake is the user's override: the coded stake is $0.
- Pre-tip, before 7:10 PM: confirm Gillespie and Kennard out and Booker active (PHX), Jovic (MIA, questionable, 14
  min; not a hold trigger) and the NY rotation. Leave a DK snapshot within 60 minutes of the 7:10 and 8:10 tips. Apply
  the Dec 7 trial rule: drop a leg whose line has moved 1+ point against it since the morning.

## Checklist notes

- **Teams (item 2):** taken from the preflight `team` column. The ticket file had "Garland (CHA)" and "Klay (DAL?)".
  They are LAC and MIA.
- **Absences (items 4, 9):** every absence is old except Gillespie's:
  - PHX: Kennard last played Dec 6, Peat averages 4 min.
  - NY: McBride and Clarkson have both missed 2+ games; Diawara is fresh but plays 8-12 min.
  - LAC: Niederhauser last played Nov 27.
  - DET: Cade last played Nov 22, Duren Oct 23. DET has held opponents to 10.2 threes on 30 attempts over its last
    6, so the defense factor stands without them.
- **Trades (item 10):** Dejounte Murray has played 3 games for PHX, all off the bench for 18-20 min. Brooks's minutes
  went up, not down, since he arrived.
- **Contradictions (item 6):** none. No Dec 16 picks, Challenge bet or DK bets were logged at audit time.

## New mistake

**#63:** the four tickets reached the audit as all-under parlays, with two legs on three tickets each and EV quoted
against Pinnacle alone. Cost: none (dropped at the audit). Root cause: preflight had no idea a pick was a parlay leg.
Mistake #45 had proposed a fix for NFL SGPs, but it was never coded.

**Now coded:** a `ticket` column in the `--csv` file marks parlay legs.
- `preflight.parlay_leg_checks` BLOCKs under and anytime-TD legs and WARNs a leg that sits on 3+ tickets.
- Tests: `tests/test_preflight.py::test_parlay_under_leg_blocks_mistake63` and `::test_parlay_leg_on_three_tickets_warns_rule7`.
- 193 tests pass.

Checklist 21 now asks for the ticket column, and for ticket EV quoted at the `staking.single` numbers.
