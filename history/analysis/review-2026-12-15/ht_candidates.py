"""Every Dec 14 halftime candidate we looked at (logged picks, auditor drops, the Zion check), graded from the final
box at the snapshot's DK price. Drop reasons come from the halftime commits and the coordinator's summary (no
halftime audit table was written that night: MISTAKES #61). Run grade_dec14.py first. Run from the repo root."""
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parent
L = pd.read_csv(OUT / "dec14_graded.csv")
C = [  # player, stat, side, line, what happened, reason
    ("Brandon Miller", "pts", "over", 17.5, "logged $2", "props anyway, auditor KEEP"),
    ("Jabari Smith Jr", "reb", "over", 9.5, "logged $3", "user override (NY @ HOU)"),
    ("Amen Thompson", "reb", "over", 12.5, "logged $4", "user override (NY @ HOU)"),
    ("Ace Bailey", "pts", "over", 11.5, "logged $4", "props anyway, auditor KEEP"),
    ("Yves Missi", "reb", "over", 7.5, "logged $1", "logged 'auditor KEEP' on a BLOCK row (stale, need-3 rung)"),
    ("Nate Ament", "pts", "over", 14.5, "dropped", "re-priced at season/last-10 rate"),
    ("Bam Adebayo", "pts", "over", 28.5, "dropped", "re-priced at season/last-10 rate"),
    ("Klay Thompson", "pts", "over", 14.5, "dropped", "re-priced at season/last-10 rate"),
    ("Landry Shamet", "pts", "over", 18.5, "dropped", "re-priced at season/last-10 rate"),
    ("Anthony Black", "pts", "over", 20.5, "dropped", "re-priced at season/last-10 rate"),
    ("Anthony Black", "3pm", "over", 3.5, "dropped", "re-priced at season/last-10 rate"),
    ("Grayson Allen", "pts", "over", 17.5, "dropped", "not recorded"),
    ("Wendell Carter Jr", "pts", "over", 12.5, "dropped", "not recorded (the user already had his rebounds)"),
    ("Goga Bitadze", "pts", "over", 14.5, "dropped", "role-change and line BLOCKs"),
    ("Kyshawn George", "pts", "over", 6.5, "dropped", "#57 blowout re-price: +5.8%"),
    ("Kris Murray", "reb", "over", 4.5, "dropped", "role-change BLOCK"),
    ("Nic Claxton", "pts", "over", 8.5, "dropped", "not recorded"),
    ("Marcus Smart", "reb", "over", 5.5, "dropped", "not in the anyway set (+124 price filter)"),
    ("Collin Gillespie", "3pm", "over", 5.5, "dropped", "no stake vs DK no-vig"),
    ("Aaron Wiggins", "pts", "over", 20.5, "dropped", "no stake vs DK no-vig"),
    ("Khaman Maluach", "pts", "over", 12.5, "dropped", "no stake vs DK no-vig"),
    ("Bones Hyland", "reb", "over", 7.5, "dropped", "not recorded"),
    ("Derik Queen", "pts", "over", 10.5, "dropped", "playbook, stake under the bar after DK under"),
    ("Saddiq Bey", "pts", "over", 7.5, "dropped", "playbook, stake under the bar after DK under"),
    ("Jeremiah Fears", "pts", "over", 16.5, "dropped", "playbook, stake under the bar after DK under"),
    ("Collin Sexton", "pts", "under", 9.5, "dropped", "live-under playbook BLOCK, stale, Luka out"),
    ("Austin Reaves", "pts", "under", 33.5, "dropped", "live-under playbook BLOCK, under the 10% edge"),
    ("Quentin Grimes", "ast", "under", 3.5, "dropped", "live-under playbook BLOCK, stale, replacement starter"),
    ("Zion Williamson", "reb", "over", 6.5, "not bet", "fair-priced (model 39.6%, DK 40.1%)"),
]
rows = []
for p, s, side, line, what, why in C:
    r = L[(L.player == p) & (L.stat == s) & (L.line == line)].iloc[-1]
    win = r.over_win if side == "over" else r.under_win
    rows.append(dict(snap=r.snap, player=p, stat=s, side=side, line=line, price=r.over if side == "over" else r.under,
                     now=r.now, need=r.need, live_edge=r.edge_over if side == "over" else r.edge_under,
                     edge_season=r.edge_season, team_lead=r.team_lead, final=r.final, result="W" if win else "L",
                     units=round(r.ret_over if side == "over" else r.ret_under, 3), what=what, reason=why))
D = pd.DataFrame(rows)
D.to_csv(OUT / "ht_candidates_dec14.csv", index=False)
print(D.groupby(["what", "reason"], sort=False).apply(lambda g: pd.Series({"rec": f"{(g.result == 'W').sum()}-"
      f"{(g.result == 'L').sum()}", "units": round(g.units.sum(), 2)}), include_groups=False).to_string())
d = D[D.what == "dropped"]
print("all NBA drops:", f"{(d.result == 'W').sum()}-{(d.result == 'L').sum()}", round(d.units.sum(), 2))
