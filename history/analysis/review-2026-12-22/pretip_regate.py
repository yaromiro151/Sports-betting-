"""Dec 22 review (MISTAKES #74): the Dec 21 pre-tip sides re-judged on the board the gate should have read
(data/priced_2026-12-21-pretip.csv), with the box before Dec 21. Injuries and rosters are left out (today's ESPN feed
can't reproduce Dec 21's), so this shows the board checks only: model, raw edge, market check, the 1.5% bar and stake.
Compared with the verdicts the gate gave on the 11:47 board (history/preflight/2026-12-21-extra-pretip1221.csv).
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/pretip_regate.py"""
import re
import pandas as pd
from sportsedge import preflight as PF, props as P, usage as U

f = pd.read_csv("history/preflight/2026-12-21-extra-pretip1221.csv")
nba = f[f.sport == "nba"].reset_index(drop=True)
box = P.load_boxscores(2027)
box = box[box.game_date.astype(str) < "2026-12-21"]
empty_inj = pd.DataFrame(columns=["player", "status", "team_name", "comment"])
out = []
for tag, board in [("11:47 board", "data/priced_2026-12-21.csv"), ("pre-tip board", "data/priced_2026-12-21-pretip.csv")]:
    res = PF.nba_checks(nba.assign(source="extra"), pd.read_csv(board), box, empty_inj, U.NBA_TEAM_NAMES, {}, None)
    for (p, team, msgs), r in zip(res, nba.itertuples()):
        board_msgs = [m for lvl, m in msgs if re.search(r"raw edge|market check|shrunk edge|not on today's priced board|"
                                                        r"isn't on the DK board|model [\d.]+ vs line", m)]
        out.append(dict(board=tag, player=r.player, stat=r.stat, line=r.line,
                        verdict=max((lvl for lvl, _ in msgs), key=PF.RANK.get, default="PASS"),
                        board_checks=" | ".join(m[:70] for m in board_msgs)))
o = pd.DataFrame(out)
w = o.pivot_table(index=["player", "stat", "line"], columns="board", values="verdict", aggfunc="first")
w["gate (as run, with news)"] = nba.set_index(["player", "stat", "line"]).verdict
pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 200)
print(w.to_string())
print()
print(o[o.board == "pre-tip board"][["player", "stat", "line", "board_checks"]].to_string(index=False))
n_off = o[(o.board == "11:47 board") & o.board_checks.str.contains("not on today's priced board")]
print(f"\n'not on today's priced board' on the 11:47 board: {len(n_off)}; on the pre-tip board: "
      f"{int((o[o.board == 'pre-tip board'].board_checks.str.contains('not on today')).sum())}")
