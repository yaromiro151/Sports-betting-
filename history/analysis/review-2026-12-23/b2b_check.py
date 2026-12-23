"""Dec 23 review: did the Dec 22 pricing's back-to-back list (20 teams that played Dec 21, none on the Dec 22 slate)
touch any Dec 22 player? price_board only uses b2b_teams as a membership test on each player's own team (the 0.96
projection factor and the 3pm rule), so a list of yesterday's teams is harmless unless a priced player's team is in it.
Re-prices both Dec 22 boards with b2b = the 20 Dec 21 teams and with b2b = {} and compares mu / rule_ok with the
saved boards. Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-23/b2b_check.py"""
import pandas as pd
from sportsedge import props

box = props.load_boxscores(2027)
box["game_date"] = box.game_date.astype(str)
b2b = set(box[box.game_date == "2026-12-21"].team.unique())
slate = set(box[box.game_date == "2026-12-22"].team.unique())
print(f"teams that played Dec 21: {len(b2b)}; Dec 22 slate: {sorted(slate)}; overlap: {sorted(b2b & slate)}")
hist = box[box.game_date < "2026-12-22"].copy()
defense = props.team_defense(hist)
for tag in ["", "-pretip"]:
    saved = pd.read_csv(f"data/priced_2026-12-22{tag}.csv")
    board = pd.read_csv(f"data/props_2026-12-22{tag}.csv")
    uf = {(props._norm(p), s): u for p, s, u in zip(saved.player, saved.stat, saved.usage_raw)}
    keep = {props._norm(p) for p in saved.player}
    board = board[board.player.map(props._norm).isin(keep)]
    a = props.price_board(board, hist, defense, set(), b2b, set(), usage_factors=uf)
    b = props.price_board(board, hist, defense, set(), set(), set(), usage_factors=uf)
    m = saved.merge(a[["player", "stat", "line", "mu", "rule_ok"]], on=["player", "stat", "line"], suffixes=("", "_b2b"))
    m = m.merge(b[["player", "stat", "line", "mu", "rule_ok"]].rename(columns={"mu": "mu_none", "rule_ok": "rule_ok_none"}),
                on=["player", "stat", "line"])
    print(f"\npriced_2026-12-22{tag}.csv: {len(saved)} rows, {len(m)} re-priced; saved teams in the b2b list: "
          f"{int(saved.team.isin(b2b).sum())}")
    print(f"  mu with the 20-team list == mu with an empty list: {(abs(m.mu_b2b - m.mu_none) < 1e-9).all()}; "
          f"rule_ok equal: {(m.rule_ok_b2b == m.rule_ok_none).all()}")
    print(f"  saved mu matches the re-price within 1%: {int((abs(m.mu - m.mu_none) / m.mu_none < 0.01).sum())} of {len(m)}; "
          f"any saved mu at 0.96x the re-price: {int((abs(m.mu / m.mu_none - 0.96) < 0.002).sum())}")
