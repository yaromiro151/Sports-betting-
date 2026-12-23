"""Dec 22 review: NE @ KC (Mon Dec 21, MNF, ESPN 401873139), the weather-home game (--wx KC, 20 mph wind all game).
Fetches (no API key):
- the ESPN summary: quarter scores, DK spread / total, the full offensive box (attempts, completions, yards, TDs, INT,
  rushing, receiving) saved to nfl_box_kc_dec21.csv, and pass attempts / rushes by quarter from the drive chart
- NWS observations at Kansas City Downtown (KMKC, about 9 miles from Arrowhead) and KC International (KMCI),
  00:30-05:00Z Dec 22 (kickoff 01:15Z): saved to kc_obs_2026-12-21.csv
Then grades every NE @ KC prop on the 11:47 board (data/nfl_priced_2026-12-21.csv) against the box: passing and
receiving lines vs the DK no-vig price, over hit rate by stat group. NWS keeps about a week of observations.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-22/nfl_kc.py"""
import collections
import re
import numpy as np
import pandas as pd
import requests
from sportsedge.sources import espn
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-22"
GID = "401873139"
rows = []
for st in ("KMKC", "KMCI"):
    try:
        r = requests.get(f"https://api.weather.gov/stations/{st}/observations",
                         params={"start": "2026-12-22T00:30:00Z", "end": "2026-12-22T05:00:00Z"},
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
    obs.to_csv(f"{A}/kc_obs_2026-12-21.csv", index=False)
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
B.to_csv(f"{A}/nfl_box_kc_dec21.csv", index=False)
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
          "rush att", st.get("rushingAttempts"), "by quarter:", sorted(cnt.items()))

# the board's NE @ KC props, graded
M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
     "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
     "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
B["k"] = B.player.map(key)
bx = B.drop_duplicates("k").set_index("k")
out = []
for tag, f in [("11:47", "data/nfl_priced_2026-12-21.csv")]:
    b = pd.read_csv(f)
    b = b[b.game.str.contains("KC")]
    for r in b.itertuples():
        k = key(r.player)
        if r.stat not in M:
            continue
        fin = float(bx.loc[k][M[r.stat]]) if k in bx.index else np.nan
        dk = (implied_prob(r.over) / (implied_prob(r.over) + implied_prob(r.under))
              if pd.notna(r.over) and pd.notna(r.under) else (implied_prob(r.over) if pd.notna(r.over) else np.nan))
        out.append(dict(board=tag, player=r.player, stat=r.stat, line=r.line, over=r.over, under=r.under,
                        model_over=getattr(r, "model_over", np.nan), dk_over=dk, final=fin))
G = pd.DataFrame(out)
G = G[G.final.notna()]
G["over_won"] = np.where(G.final == G.line, np.nan, (G.final > G.line).astype(float))
G.to_csv(f"{A}/nfl_kc_graded.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
grp = {"pass_att": "QB volume / yards", "pass_cmp": "QB volume / yards", "pass_yds": "QB volume / yards",
       "rec": "receiving", "rec_yds": "receiving", "rush_att": "rushing", "rush_yds": "rushing",
       "pass_tds": "TD / INT", "pass_int": "TD / INT", "anytime_td": "TD / INT"}
G["grp"] = G.stat.map(grp)
two = G[G.under.notna() & G.over_won.notna()]
print("\ntwo-sided props (no TDs) by group: over hit vs DK no-vig, model")
for gname, x in two.groupby("grp"):
    print(f"  {gname}: n {len(x)}, overs hit {int(x.over_won.sum())} of {len(x)} ({x.over_won.mean():.3f}), "
          f"DK said {x.dk_over.mean():.3f}, model said {x.model_over.mean():.3f}")
pr = two[two.grp.isin(["QB volume / yards", "receiving"])]
print(f"  passing + receiving: overs {int(pr.over_won.sum())} of {len(pr)}, DK {pr.dk_over.mean():.3f}, model {pr.model_over.mean():.3f}")
print(G[G.stat.isin(["pass_att", "pass_cmp", "pass_yds", "pass_tds", "pass_int", "rush_att", "rush_yds"])]
      .drop_duplicates(["player", "stat"]).to_string(index=False))
