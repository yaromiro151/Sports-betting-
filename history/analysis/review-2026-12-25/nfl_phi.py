"""Dec 25 review: HOU @ PHI (Thu Dec 24, TNF, ESPN 401873140), the weather-home game (--wx PHI: rain all game).
Fetches (no API key):
- the ESPN summary: quarter scores, DK spread / total, weather line, the full offensive box saved to
  nfl_box_phi_dec24.csv, and pass attempts / rushes by quarter from the drive chart
- NWS observations at Philadelphia International (KPHL, about 3 miles from the stadium), 00:30-05:00Z Dec 25
  (kickoff 01:15Z): saved to phl_obs_2026-12-24.csv
Checks the ESPN box against nflverse week 16 (nflprops.load(2026)), then grades every HOU @ PHI prop on both boards
(data/nfl_priced_2026-12-24.csv at 11:47, data/nfl_priced_2026-12-24-pretip.csv) against the box: over hit rate by
stat group vs the DK no-vig price and the model, and how far the model and DK lines were from the result.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-25/nfl_phi.py"""
import collections
import re
import numpy as np
import pandas as pd
import requests
from sportsedge.sources import espn
from sportsedge import props, nflprops
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-25"
GID = "401873140"
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
rows = []
for st in ("KPHL",):
    try:
        r = requests.get(f"https://api.weather.gov/stations/{st}/observations",
                         params={"start": "2026-12-25T00:30:00Z", "end": "2026-12-25T05:00:00Z"},
                         headers={"User-Agent": "sportsedge-research (generic client)", "Accept": "application/geo+json"},
                         timeout=60)
        for f in r.json().get("features", []):
            p = f["properties"]
            kmh = (p.get("windSpeed") or {}).get("value")
            gust = (p.get("windGust") or {}).get("value")
            rows.append(dict(station=st, ts=p["timestamp"][:16], text=p.get("textDescription"),
                             temp_f=None if (p.get("temperature") or {}).get("value") is None
                             else round(p["temperature"]["value"] * 9 / 5 + 32),
                             wind_mph=None if kmh is None else round(kmh / 1.609),
                             gust_mph=None if gust is None else round(gust / 1.609),
                             precip_1h_mm=(p.get("precipitationLastHour") or {}).get("value")))
    except Exception as e:      # noqa: BLE001 - a weather miss shouldn't stop the box
        print("weather fetch failed", st, e)
if rows:
    obs = pd.DataFrame(rows).sort_values(["station", "ts"])
    obs.to_csv(f"{A}/phl_obs_2026-12-24.csv", index=False)
    print(obs.to_string(index=False))

d = espn.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary", params={"event": GID})
comp = d["header"]["competitions"][0]
print("\nscore:", [(c["team"]["abbreviation"], [x.get("displayValue") for x in c.get("linescores", [])], c.get("score"))
                   for c in comp["competitors"]])
for p in d.get("pickcenter", [])[:1]:
    print("DK:", p.get("details"), "total", p.get("overUnder"))
gi = d.get("gameInfo", {})
print("gameInfo weather:", gi.get("weather"), "venue:", (gi.get("venue") or {}).get("fullName"))
box = {}
for side in d["boxscore"]["players"]:
    team = side["team"]["abbreviation"]
    for cat in side["statistics"]:
        keys = cat.get("keys", [])
        for a in cat.get("athletes", []):
            v = dict(zip(keys, a.get("stats", [])))
            nm = a["athlete"]["displayName"]
            r = box.setdefault(nm, dict(player=nm, team=team, attempts=0, completions=0, pass_yds=0, pass_tds=0, ints=0,
                                        carries=0, rush_yds=0, targets=0, rec=0, rec_yds=0, tds=0))
            f = lambda k: float(str(v.get(k, 0)).replace("--", "0") or 0)
            if cat["name"] == "passing":
                ca = str(v.get("completions/passingAttempts", "0/0")).split("/")
                r["completions"], r["attempts"] = float(ca[0]), float(ca[1])
                r["pass_yds"], r["pass_tds"], r["ints"] = f("passingYards"), f("passingTouchdowns"), f("interceptions")
            elif cat["name"] == "rushing":
                r["carries"], r["rush_yds"] = f("rushingAttempts"), f("rushingYards")
                r["tds"] += f("rushingTouchdowns")
            elif cat["name"] == "receiving":
                r["rec"], r["rec_yds"], r["targets"] = f("receptions"), f("receivingYards"), f("receivingTargets")
                r["tds"] += f("receivingTouchdowns")
B = pd.DataFrame(box.values())
B.to_csv(f"{A}/nfl_box_phi_dec24.csv", index=False)
print("\n", B[(B.attempts > 0) | (B.carries > 0) | (B.targets > 0)].to_string(index=False))
for t in d["boxscore"]["teams"]:
    st = {s["name"]: s.get("displayValue") for s in t.get("statistics", [])}
    cnt = collections.Counter()
    for dr in d.get("drives", {}).get("previous", []):
        if dr.get("team", {}).get("abbreviation") != t["team"]["abbreviation"]:
            continue
        for pl in dr.get("plays", []):
            q, txt, typ = pl.get("period", {}).get("number"), pl.get("text", ""), pl.get("type", {}).get("text", "")
            if "sacked" in txt:
                cnt[(q, "sack")] += 1
            elif re.search(r"pass (incomplete|short|deep)|INTERCEPTED|pass to", txt):
                cnt[(q, "att")] += 1
            elif "Rush" in typ:
                cnt[(q, "rush")] += 1
    print(t["team"]["abbreviation"], st.get("completionAttempts"), "net pass yds", st.get("netPassingYards"),
          "rush att", st.get("rushingAttempts"), "rush yds", st.get("rushingYards"), "fumbles lost",
          st.get("fumblesLost"), "by quarter:", sorted(cnt.items()))

# the ESPN box against nflverse week 16
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
     "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
     "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
B["k"] = B.player.map(key)
w = nflprops.load(2026)
w = w[(w.week == 16) & w.team.isin(["HOU", "PHI"]) & w.opp.isin(["HOU", "PHI"])].copy()
w["k"] = w.player.map(key)
cols = ["attempts", "completions", "pass_yds", "pass_tds", "ints", "carries", "rush_yds", "targets", "rec", "rec_yds",
        "tds"]
j = B.merge(w[["k"] + cols], on="k", how="outer", suffixes=("_espn", "_nflverse"))
diffs = []
for c in cols:
    bad = j[(j[f"{c}_espn"].fillna(0) - j[f"{c}_nflverse"].fillna(0)).abs() > 0.01]
    for r in bad.itertuples():
        diffs.append((r.k, c, getattr(r, f"{c}_espn"), getattr(r, f"{c}_nflverse")))
print(f"\nESPN box vs nflverse week 16: {len(B)} ESPN players, {len(w)} nflverse rows; stat differences: {len(diffs)}")
for x in diffs:
    print("  ", x)

# the board's HOU @ PHI props, graded
bx = B.drop_duplicates("k").set_index("k")
out = []
for tag, f in [("11:47", "data/nfl_priced_2026-12-24.csv"), ("pre-tip", "data/nfl_priced_2026-12-24-pretip.csv")]:
    b = pd.read_csv(f)
    for r in b.itertuples():
        k = key(r.player)
        if r.stat not in M:
            continue
        fin = float(bx.loc[k][M[r.stat]]) if k in bx.index else np.nan
        dk = (implied_prob(r.over) / (implied_prob(r.over) + implied_prob(r.under))
              if pd.notna(r.over) and pd.notna(r.under) else (implied_prob(r.over) if pd.notna(r.over) else np.nan))
        out.append(dict(board=tag, player=r.player, team=r.team, stat=r.stat, line=r.line, over=r.over, under=r.under,
                        mu=r.mu, season=r.season, model_over=r.model_over, dk_over=dk, final=fin, note=r.note))
G = pd.DataFrame(out)
print("\nboard props with no box line (did not play or no touch):",
      sorted(set(G[G.final.isna()].player)))
G = G[G.final.notna()]
G["over_won"] = np.where(G.final == G.line, np.nan, (G.final > G.line).astype(float))
G.to_csv(f"{A}/nfl_phi_graded.csv", index=False)
grp = {"pass_att": "QB volume / yards", "pass_cmp": "QB volume / yards", "pass_yds": "QB volume / yards",
       "rec": "receiving", "rec_yds": "receiving", "rush_att": "rushing", "rush_yds": "rushing",
       "pass_tds": "TD / INT", "pass_int": "TD / INT", "anytime_td": "TD / INT"}
G["grp"] = G.stat.map(grp)
for tag in ("11:47", "pre-tip"):
    two = G[(G.board == tag) & G.under.notna() & G.over_won.notna()]
    print(f"\n{tag} board, two-sided props (no TDs) by group: over hit vs DK no-vig, model")
    for gname, x in two.groupby("grp"):
        print(f"  {gname}: n {len(x)}, overs hit {int(x.over_won.sum())} of {len(x)} ({x.over_won.mean():.3f}), "
              f"DK said {x.dk_over.mean():.3f}, model said {x.model_over.mean():.3f}")
    pr = two[two.grp.isin(["QB volume / yards", "receiving"])]
    print(f"  passing + receiving: overs {int(pr.over_won.sum())} of {len(pr)}, DK {pr.dk_over.mean():.3f}, "
          f"model {pr.model_over.mean():.3f}")
    for team in ("HOU", "PHI"):
        y = pr[pr.team == team]
        print(f"    {team}: overs {int(y.over_won.sum())} of {len(y)}, DK {y.dk_over.mean():.3f}, model {y.model_over.mean():.3f}")
    td = G[(G.board == tag) & (G.stat == "anytime_td")]
    print(f"  anytime TDs: {int((td.final > 0).sum())} of {len(td)} scored: "
          f"{list(zip(td[td.final > 0].player, td[td.final > 0].over))}")
q = G[(G.board == "pre-tip") & G.stat.isin(["pass_att", "pass_cmp", "pass_yds", "pass_tds", "pass_int", "rush_att",
                                            "rush_yds"])]
print("\npre-tip QB and rushing lines: line, model mean, final")
print(q[["player", "stat", "line", "over", "under", "mu", "season", "model_over", "dk_over", "final"]].to_string(index=False))
r = G[(G.board == "pre-tip") & G.stat.isin(["rec_yds", "rec"]) & G.under.notna()]
print("\npre-tip receiving lines: line, model mean, final")
print(r[["player", "team", "stat", "line", "mu", "season", "model_over", "dk_over", "final", "note"]].to_string(index=False))
