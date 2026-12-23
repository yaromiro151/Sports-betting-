"""Pre-match line shopping: DraftKings prices vs Pinnacle's no-vig fair price (h2h, totals, btts, alt totals,
draw no bet). EV = fair x decimal - 1. Writes research/soccer/shop_<stamp>.csv."""
import os, sys, json, requests, numpy as np, pandas as pd
from datetime import datetime, timezone
K = os.environ["ODDS_API_KEY"]; kick = sys.argv[1] if len(sys.argv) > 1 else None
imp = lambda a: -a / (-a + 100) if a < 0 else 100 / (a + 100)
dec = lambda a: 1 + (a / 100 if a > 0 else 100 / -a)
ev = requests.get("https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/events", params={"apiKey": K}, timeout=30).json()
ev = [e for e in ev if kick is None or e["commence_time"].startswith(kick)]
rows, cred = [], None
for e in ev:
    r = requests.get(f"https://api.the-odds-api.com/v4/sports/soccer_uefa_champs_league/events/{e['id']}/odds",
                     params={"apiKey": K, "regions": "us,eu", "markets": "h2h,totals,alternate_totals,btts,draw_no_bet",
                             "oddsFormat": "american"}, timeout=30)
    cred = r.headers.get("x-requests-remaining"); d = r.json()
    B = {}
    for b in d.get("bookmakers", []):
        for m in b["markets"]:
            k = m["key"].replace("alternate_totals", "totals")
            for x in m["outcomes"]:
                B.setdefault(b["key"], {}).setdefault((k, x.get("point")), {})[x["name"]] = x["price"]
    pin, dk = B.get("pinnacle", {}), B.get("draftkings", {})
    for key, outs in dk.items():
        p = pin.get(key)
        if not p or set(p) != set(outs):
            continue
        tot = sum(imp(v) for v in p.values())
        for name, price in outs.items():
            fair = imp(p[name]) / tot
            others = [B[bk][key][name] for bk in B if bk not in ("draftkings", "pinnacle") and key in B[bk] and name in B[bk][key]]
            rows.append(dict(game=f"{e['home_team']} v {e['away_team']}", market=key[0], line=key[1], pick=name,
                             dk=price, pin=p[name], fair=round(fair, 3), ev=round(fair * dec(price) - 1, 3),
                             best_other=max(others, key=dec) if others else None, n_books=len(others) + 2))
df = pd.DataFrame(rows).sort_values("ev", ascending=False)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M")
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"shop_{stamp}.csv"), index=False)
pd.set_option("display.width", 200)
print(df.head(25).to_string(index=False)); print("credits", cred)
