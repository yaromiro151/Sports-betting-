"""Dec 26 review: the three Christmas NFL games (Fri Dec 25), ESPN summaries 401873141 GB @ CHI (18:00Z, the weather
home: --wx CHI, wind 20 mph at kick), 401873142 BUF @ DEN (21:30Z) and 401873143 LAR @ SEA (01:15Z Dec 26).
Fetches (no API key):
- each ESPN summary: quarter scores, DK spread / total, the full offensive box saved to nfl_box_dec25.csv
- NWS observations at Chicago Midway (KMDW) and O'Hare (KORD), 17:00-22:00Z Dec 25: saved to chi_obs_2026-12-25.csv
Then grades every prop on the four boards (data/nfl_priced_2026-12-25.csv at 11:47, -pretip at 19:00Z) against the box:
over hit rate by stat group and game vs the DK no-vig price and the model.
Run from the repo root: PYTHONPATH=. python history/analysis/review-2026-12-26/nfl_box.py"""
import re
import numpy as np
import pandas as pd
import requests
from sportsedge.sources import espn
from sportsedge import props
from sportsedge.pricing import implied_prob

A = "history/analysis/review-2026-12-26"
GIDS = {"401873141": "GB @ CHI", "401873142": "BUF @ DEN", "401873143": "LA @ SEA"}
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
rows = []
for st in ("KMDW", "KORD"):
    try:
        r = requests.get(f"https://api.weather.gov/stations/{st}/observations",
                         params={"start": "2026-12-25T17:00:00Z", "end": "2026-12-25T22:00:00Z"},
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
    obs.to_csv(f"{A}/chi_obs_2026-12-25.csv", index=False)
    print(obs.to_string(index=False))

box = {}
for gid, gname in GIDS.items():
    d = espn.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary", params={"event": gid})
    comp = d["header"]["competitions"][0]
    print(f"\n{gname}:", [(c["team"]["abbreviation"], [x.get("displayValue") for x in c.get("linescores", [])],
                         c.get("score")) for c in comp["competitors"]])
    for p in d.get("pickcenter", [])[:1]:
        print("  DK:", p.get("details"), "total", p.get("overUnder"))
    gi = d.get("gameInfo", {})
    print("  gameInfo weather:", gi.get("weather"), "venue:", (gi.get("venue") or {}).get("fullName"))
    for side in d["boxscore"]["players"]:
        team = side["team"]["abbreviation"]
        for cat in side["statistics"]:
            keys = cat.get("keys", [])
            for a in cat.get("athletes", []):
                v = dict(zip(keys, a.get("stats", [])))
                nm = a["athlete"]["displayName"]
                r = box.setdefault(nm, dict(game=gname, player=nm, team=team, attempts=0, completions=0, pass_yds=0,
                                            pass_tds=0, ints=0, carries=0, rush_yds=0, targets=0, rec=0, rec_yds=0,
                                            tds=0))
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
    for t in d["boxscore"]["teams"]:
        st = {s["name"]: s.get("displayValue") for s in t.get("statistics", [])}
        print("  ", t["team"]["abbreviation"], st.get("completionAttempts"), "net pass yds", st.get("netPassingYards"),
              "rush att", st.get("rushingAttempts"), "rush yds", st.get("rushingYards"), "sacks", st.get("sacksYardsLost"))
B = pd.DataFrame(box.values())
B.to_csv(f"{A}/nfl_box_dec25.csv", index=False)
print("\n", B[(B.attempts > 0) | (B.carries > 0) | (B.targets > 0)].to_string(index=False))

M = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds", "pass_tds": "pass_tds",
     "pass_int": "ints", "rec": "rec", "rec_yds": "rec_yds", "rush_att": "carries", "rush_yds": "rush_yds",
     "anytime_td": "tds"}
key = lambda n: re.sub(r"(iii|ii|jr|sr)$", "", re.sub(r"[^a-z]", "", props._norm(n)))
B["k"] = B.player.map(key)
bx = B.drop_duplicates("k").set_index("k")
out = []
for tag, f in [("11:47", "data/nfl_priced_2026-12-25.csv"), ("pre-tip", "data/nfl_priced_2026-12-25-pretip.csv")]:
    b = pd.read_csv(f)
    for r in b.itertuples():
        k = key(r.player)
        if r.stat not in M:
            continue
        fin = float(bx.loc[k][M[r.stat]]) if k in bx.index else np.nan
        dk = (implied_prob(r.over) / (implied_prob(r.over) + implied_prob(r.under))
              if pd.notna(r.over) and pd.notna(r.under) else (implied_prob(r.over) if pd.notna(r.over) else np.nan))
        out.append(dict(board=tag, game=r.game, player=r.player, team=r.team, stat=r.stat, line=r.line, over=r.over,
                        under=r.under, mu=r.mu, season=r.season, model_over=r.model_over, dk_over=dk, final=fin,
                        note=r.note))
G = pd.DataFrame(out)
print("\nboard props with no box line (did not play or no touch):",
      sorted(set(G[G.final.isna()].player)))
G = G[G.final.notna()]
G["over_won"] = np.where(G.final == G.line, np.nan, (G.final > G.line).astype(float))
grp = {"pass_att": "QB volume / yards", "pass_cmp": "QB volume / yards", "pass_yds": "QB volume / yards",
       "rec": "receiving", "rec_yds": "receiving", "rush_att": "rushing", "rush_yds": "rushing",
       "pass_tds": "TD / INT", "pass_int": "TD / INT", "anytime_td": "TD / INT"}
G["grp"] = G.stat.map(grp)
G.to_csv(f"{A}/nfl_board_graded.csv", index=False)
for tag in ("11:47", "pre-tip"):
    two = G[(G.board == tag) & G.under.notna() & G.over_won.notna()]
    print(f"\n{tag} board, two-sided props (no TDs) by game and group: over hit vs DK no-vig, model")
    for (gm, gname), x in two.groupby(["game", "grp"]):
        print(f"  {gm:10s} {gname}: n {len(x)}, overs hit {int(x.over_won.sum())} of {len(x)} ({x.over_won.mean():.3f}), "
              f"DK said {x.dk_over.mean():.3f}, model said {x.model_over.mean():.3f}")
    for gm, x in two.groupby("game"):
        pr = x[x.grp.isin(["QB volume / yards", "receiving"])]
        print(f"  {gm}: passing + receiving overs {int(pr.over_won.sum())} of {len(pr)}, DK {pr.dk_over.mean():.3f}, "
              f"model {pr.model_over.mean():.3f}")
chi = G[(G.game.str.contains("CHI")) & G.under.notna()]
print("\nGB @ CHI lines (both boards; the pre-tip board may not carry this game): line, model mean, final")
print(chi[["board", "player", "team", "stat", "line", "over", "under", "mu", "season", "model_over", "dk_over", "final"]]
      .to_string(index=False))
