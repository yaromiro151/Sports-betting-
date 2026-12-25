"""Dec 25 review: does the rebuilt NBA box cache (data/nba_box_2027.csv, re-fetched from ESPN on Dec 25 after the
container move) match what the committed history used? Compares, value by value:
- game and row counts by date (Dec 20-23) and final games with no box rows
- every graded NBA pick's final in history/prop_picks.csv, and the Challenge ledger's NBA finals
- the finals in history/analysis/review-2026-12-24/blocked_alltime_nba.csv (every gate side Dec 6-23)
- every halftime_graded.csv (live calibration lines, slates Dec 15-23) and halftime_minutes.csv (Dec 20-21 minutes)
- the gap-overs shadow's graded actuals
A difference means ESPN changed a stat after the morning grade read it (a stat correction), or a parse change.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-25/cache_check.py"""
import glob
import re
import unicodedata
import pandas as pd
from sportsedge import props, store

b = props.load_boxscores(2027)
b["d"] = b.game_date.astype(str).str[:10]


def k(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"[^a-z]", "", s)


b["k"] = b.player.map(k)
bx = b.drop_duplicates(["d", "k"]).set_index(["d", "k"]).sort_index()


def val(d, kk, st):
    if (d, kk) not in bx.index:
        return None
    r = bx.loc[(d, kk)]
    return float(sum(float(r[s]) for s in st.split("+")))


g = store.load_games("nba")
gf = g[(g.season == 2027) & (g.status == "final")]
print(f"box: {len(b)} rows, {b.game_id.nunique()} games, {b.d.min()} to {b.d.max()}; final 2027 games {len(gf)}, "
      f"with no box rows {len(set(gf.game_id) - set(b.game_id))}")
for d in ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"]:
    s = b[b.d == d]
    print(f"  {d}: {s.game_id.nunique()} games, {len(s)} rows ({int((s['min'] <= 0).sum())} at 0 minutes)")

p = pd.read_csv("history/prop_picks.csv")
p = p[(p.sport == "nba") & p.result.isin(["W", "L"])].copy()
p["box"] = [val(d, k(n), s) for d, n, s in zip(p.date, p.player, p.stat)]
x = p[p.box.notna() & ((p.box - p.final).abs() > 0.01)]
print(f"\ngraded NBA picks: {len(p)}, no box match {int(p.box.isna().sum())}, final differs {len(x)}")
c = pd.read_csv("history/challenge_bets.csv")
c = c[c.sport == "nba"].copy()
c["box"] = [val(d, k(n), s) for d, n, s in zip(c.date, c.player, c.stat)]
print("Challenge NBA rows (ledger final vs box):", list(zip(c.id, c.player, c.stat, c.line, c.final, c.box, c.status)))

ba = pd.read_csv("history/analysis/review-2026-12-24/blocked_alltime_nba.csv")
ba = ba[ba.final.notna()].copy()
ba["box"] = [val(d, kk, s) for d, kk, s in zip(ba.date, ba.k, ba.stat)]
print(f"gate sides Dec 6-23 (blocked_alltime_nba.csv): {len(ba)}, no box {int(ba.box.isna().sum())}, "
      f"final differs {int(((ba.box - ba.final).abs() > 0.01).sum())}")

print("\nhalftime calibration lines (final at grading vs box now):")
tot = 0
for f in sorted(glob.glob("history/analysis/review-2026-12-*/halftime_graded.csv")):
    h = pd.read_csv(f)
    rv = f.split("review-")[1][:10]
    d = (pd.Timestamp(rv) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    h["nv"] = [val(d, k(n), s) for n, s in zip(h.player, h.stat)]
    dd = h[h.nv.notna() & h.final.notna() & ((h.nv - h.final).abs() > 0.01)]
    tot += len(h)
    flips = [(r.player, r.stat, r.line, r.final, r.nv) for r in dd.itertuples() if (r.final > r.line) != (r.nv > r.line)]
    print(f"  slate {d}: {len(h)} lines, no box {int(h.nv.isna().sum())}, changed {len(dd)} "
          f"{[(r.player, r.stat, r.final, r.nv) for r in dd.itertuples()]}; over/under result flips {flips}")
print(f"  total {tot} lines")
for f, d in [("history/analysis/review-2026-12-21/halftime_minutes.csv", "2026-12-20"),
             ("history/analysis/review-2026-12-22/halftime_minutes.csv", "2026-12-21")]:
    h = pd.read_csv(f)
    h["nm"] = [val(d, k(n), "min") for n in h.player]
    print(f"  {f.split('/')[2]} minutes {d}: {len(h)} players, differ {int(((h.nm - h.final_min).abs() > 0.01).sum())}")
gp = pd.read_csv("history/shadow_gap_overs.csv")
gp = gp[gp.actual.notna()].copy()
gp["nv"] = [val(d, k(n), s) for d, n, s in zip(gp.date, gp.player, gp.stat)]
dd = gp[gp.nv.notna() & ((gp.nv - gp.actual).abs() > 0.01)]
print(f"\ngap-overs shadow: {len(gp)} graded, changed {len(dd)} "
      f"{[(r.date, r.player, r.stat, r.line, r.actual, r.nv, r.result) for r in dd.itertuples()]}")
