import pickle, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ucl_ht import model_probs, imp, dec
S=os.path.dirname(os.path.abspath(__file__))
out=pickle.load(open(os.environ.get("UCL_OUT",f"{S}/ucl_ht_out.pkl"),"rb"))
W=0.30
STALE_GAP=0.04  # flag Pinnacle when it is >4 pts from the books' median (reference is the median either way)
for gid,o in out.items():
    G=o['G']; mp=model_probs(o); books={}
    for b in o['odds'].get('bookmakers',[]):
        for m in b['markets']:
            for x in m['outcomes']:
                nm=x['name']; side='home' if nm==G['home'] else 'away' if nm==G['away'] else 'draw' if nm=='Draw' else nm
                key=m['key'].replace('alternate_totals','totals')
                books.setdefault(b['key'],{})[(key,side,x.get('point'))]=x['price']
    print(f"\n### {G['home']} {o['score']['home']}-{o['score']['away']} {G['away']}  ({o['clock']} {o['state']})  2H rates {o['rate']['home']:.2f}/{o['rate']['away']:.2f}  1H shots {o['stats']['home']['totalShots']:.0f}({o['stats']['home']['shotsOnTarget']:.0f})-{o['stats']['away']['totalShots']:.0f}({o['stats']['away']['shotsOnTarget']:.0f})")
    rows=[]; flags=set()
    for (mk,side,L),p in mp.items():
        mkey='totals' if mk=='total' else mk
        def fair(bk):
            B=books.get(bk,{})
            if mkey in ('totals','totals_h2'):
                a,b=B.get((mkey,'Over',L)),B.get((mkey,'Under',L))
                if a is None or b is None: return None
                return imp(a)/(imp(a)+imp(b)) if side=='Over' else None
            trio=[B.get((mkey,s,None)) for s in ('home','draw','away')]
            if None in trio: return None
            t=sum(imp(v) for v in trio); return imp(B[(mkey,side,None)])/t
        pin=fair('pinnacle'); dk=books.get('draftkings',{})
        # Stale/broken-feed guard (Dec 8: Pinnacle showed Bayern -153 while 1-3 down at HT).
        # Dec 9: at halftime Pinnacle sat 4-10 pts above every other book on overs/draws in all six games
        # checked (likely a lagging live feed), so live comparisons use the median of all non-DK books
        # (Pinnacle is one vote) whenever 3+ books price the line; Pinnacle alone only when it's that or nothing.
        others=[f for f in (fair(bk) for bk in books if bk!='draftkings') if f is not None]
        med=float(np.median(others)) if len(others)>=3 else None
        if med is not None:
            if pin is not None and abs(pin-med)>STALE_GAP: flags.add(f"{mk}: pinnacle {pin:.2f} vs books {med:.2f}")
            pin=med
        for sd,pp in ([(side,p)] if mkey not in ('totals','totals_h2') else [('Over',p),('Under',1-p)]):
            price=dk.get((mkey,sd,L))
            mkt=pin if pin is not None else None
            if mkt is not None and mkey in ('totals','totals_h2') and sd=='Under': mkt=1-pin
            if price is None: continue
            ref=mkt if mkt is not None else imp(price)/1.045
            ps=W*pp+(1-W)*ref; edge=ps-imp(price)
            rows.append((f"{mk} {sd} {L if L else ''}".strip(),price,round(pp,3),None if mkt is None else round(mkt,3),round(ps,3),round(edge,3)))
    for f in sorted(flags): print("  STALE?", f)
    for r in sorted(rows,key=lambda r:-r[-1]): print("  %-22s DK %+5d  model %.3f  pinnacle %s  shrunk %.3f  edge %+.3f"%r)
