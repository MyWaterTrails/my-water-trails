"""Look only: one rule for choosing weather stations, tried on any area. The only thing given by hand is the area itself (boxes). The station list comes from NWS's
own lists for places in the area and from NOAA's list of coastal stations; whether a station may speak for wind on the water comes from a year of readings.
Usage: python3 tests/stations_rule.py"""
import collections, concurrent.futures as cf, csv, datetime as dt, io, json, re, statistics as st, sys, time
from stations_near import get, nm
from stations_compare import H, A, NOW, coops
AREAS = {'Covered today': [(40.45, 41.05, -74.3, -72.9), (41.0, 41.1, -73.65, -73.425), (41.0, 41.55, -74.05, -73.8), (40.96, 41.18, -72.15, -71.75)],
         'New Jersey shore, Long Branch to Cape May': [(38.9, 40.4, -74.95, -73.95)], 'Eastern Connecticut and Rhode Island line': [(41.2, 41.5, -72.9, -71.8)], 'Chesapeake, Annapolis to Norfolk': [(36.8, 39.1, -76.6, -75.9)]}
LIMIT, YARD, WINDY, LOW, HOURS = 15, 20, 12, 5, 100  # nautical miles; nautical miles; knots; knots; fewest windy hours for a verdict
inside = lambda bs, la, lo: any(s <= la <= n and w <= lo <= e for s, n, w, e in bs)
def grid(bs, step=.2):
    for s, n, w, e in bs:
        la = s
        while la <= n + 1e-9:
            lo = w
            while lo <= e + 1e-9: yield round(la, 3), round(lo, 3); lo += step
            la += step
def places(q):
    try: return get(get(f'https://api.weather.gov/points/{q[0]},{q[1]}')['properties']['observationStations'] + '?limit=500').get('features', [])
    except Exception: return []
def asos(s):
    u = f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={s[1:]}&data=sknt&data=tmpf&data=vsby&year1={A.year}&month1={A.month}&day1={A.day}&year2={NOW.year}&month2={NOW.month}&day2={NOW.day}&tz=Etc/UTC&format=onlycomma&latlon=no&missing=empty&trace=empty&report_type=3'; out = {}
    try:
        for r in csv.DictReader(io.StringIO(get(u, {'Accept': '*/*'}, raw=True, tries=5)[0])):
            k = H(dt.datetime.fromisoformat(r['valid']) + dt.timedelta(minutes=30)); d = {a: float(r[b]) for a, b in (('w', 'sknt'), ('t', 'tmpf'), ('v', 'vsby')) if r.get(b)}
            if d: out.setdefault(k, {}).update(d)
    except Exception as e: print('no year for', s, str(e)[:60])
    return out
def main():
    coast = {x['id']: dict(name=x['name'], at=(float(x['lat']), float(x['lng'])), water=True) for x in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=met')['stations']}
    tides = [(x['name'], float(x['lat']), float(x['lng'])) for x in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=tidepredictions')['stations']]
    temps = [(x['name'], float(x['lat']), float(x['lng'])) for x in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=watertemp')['stations']]
    buoys = []
    try:
        names = {m['id'].upper(): m for m in (dict(re.findall(r'(\w+)="([^"]*)"', x)) for x in re.findall(r'<station ([^>]*)/?>', get('https://www.ndbc.noaa.gov/activestations.xml', raw=True)[0]))}
        L = get('https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt', raw=True)[0].splitlines(); K = L[0].lstrip('#').split()
        for l in L[2:]:
            r = dict(zip(K, l.split()))
            if r['WVHT'] != 'MM': buoys.append((names.get(r['STN'].upper(), {}).get('name', r['STN']), float(r['LAT']), float(r['LON'])))
    except Exception as e: print('buoys', e)
    years = {}
    for area, bs in AREAS.items():
        T = time.time(); pts = list(grid(bs)); S = {}
        with cf.ThreadPoolExecutor(6) as ex:
            for fs in ex.map(places, pts):
                for x in fs:
                    lo, la = x['geometry']['coordinates'][:2]; S[x['properties']['stationIdentifier']] = dict(name=x['properties']['name'], at=(la, lo), water=False)
        near = lambda at, d: min(nm(at, q) for q in pts) <= d
        S = {k: v for k, v in S.items() if near(v['at'], LIMIT)}; C = {k: v for k, v in coast.items() if near(v['at'], LIMIT + YARD)}
        for k in list(C):
            if k not in years: years[k] = coops(k)
        for k in S:
            if k not in years: years[k] = asos(k); time.sleep(.5)
        water = {k: v for k, v in C.items() if sum('w' in h for h in years[k].values()) > 1000}; S.update({k: v for k, v in C.items() if near(v['at'], LIMIT)})
        print(f'\n## {area}: {len(pts)} points asked, {len(S)} stations listed, {len(water)} on the water with a year of wind')
        for k, v in S.items():
            Y = years[k]; v['n'] = sum('w' in h for h in Y.values()); v['tn'] = sum('t' in h for h in Y.values()); v['vn'] = sum('v' in h for h in Y.values()); big = low = 0; used = []
            for c, w in water.items():
                if c != k and nm(v['at'], w['at']) <= YARD:
                    ks = [h for h, x in years[c].items() if x.get('w', 0) >= WINDY and 'w' in Y.get(h, {})]; l = sum(Y[h]['w'] <= years[c][h]['w'] - LOW for h in ks); big += len(ks); low += l
                    if ks: used.append(f'{w["name"]} {round(100 * l / len(ks))}%')
            v['share'] = round(100 * low / big) if big >= HOURS else None; v['verdict'] = 'no wind' if v['n'] < 500 else 'not tested' if v['share'] is None else 'speaks' if v['share'] < 50 else 'left out'
            print(f'  {"water" if v["water"] else "land "} {k:8} {v["name"][:48]:48} wind hours {v["n"]:5} low in {v["share"]}% of {big}: {v["verdict"]:10} temp {v["tn"]:5} vis {v["vn"]:5} | {"; ".join(used)}')
        P = [(n, la, lo) for n, la, lo in tides if inside(bs, la, lo)]; pick = collections.Counter(); d0 = []; none = []; temp = collections.Counter(); far = []
        for n, la, lo in P:
            o = sorted((nm((la, lo), v['at']), k) for k, v in S.items() if v['verdict'] in ('speaks', 'not tested')); o = [x for x in o if x[0] <= LIMIT]
            if o: pick[S[o[0][1]]['name'] + (' (water)' if S[o[0][1]]['water'] else '') + (' [not tested]' if S[o[0][1]]['verdict'] == 'not tested' else '')] += 1; d0.append(o[0][0])
            else: none.append(n)
            a = [x for x in sorted((nm((la, lo), v['at']), k) for k, v in S.items() if v['tn'] > 500) if x[0] <= LIMIT]
            if a: temp[S[a[0][1]]['name']] += 1
        print(f'  PLACES: {len(P)} tide stations as sample places; wind for {len(d0)}, median {st.median(d0) if d0 else 0:.1f} nmi; none for {len(none)}: {none[:12]}\n  wind from: {dict(pick.most_common())}\n  air temperature for {sum(temp.values())}: {dict(temp.most_common(12))}')
        wt = [min((nm((la, lo), t[1:]) for t in temps), default=99) for n, la, lo in P]; print(f'  water temperature sensor within 6 nmi in a straight line: {sum(x <= 6 for x in wt)} of {len(P)}; wave buoys reporting within 30 nmi of the area:', [b[0] for b in buoys if near(b[1:], 30)], f'| took {time.time() - T:.0f} s')
    print('\n## fog: when one airport sees 1 mile or less, how often does another, this far away, see 3 miles or less?'); D = collections.defaultdict(lambda: [0, 0]); at = {}
    for k in years:
        if any('v' in h for h in years[k].values()): at[k] = None
    for k in at:
        try: g = get(f'https://api.weather.gov/stations/{k}')['geometry']['coordinates']; at[k] = (g[1], g[0])
        except Exception: pass
    at = {k: v for k, v in at.items() if v}
    for a in at:
        fog = [h for h, x in years[a].items() if x.get('v', 99) <= 1]
        for b in at:
            if a != b and nm(at[a], at[b]) <= 30:
                q = [years[b][h]['v'] <= 3 for h in fog if 'v' in years[b].get(h, {})]; c = D[int(nm(at[a], at[b]) // 5) * 5]; c[0] += sum(q); c[1] += len(q)
    for k in sorted(D): print(f'  {k} to {k + 5} nmi: {100 * D[k][0] / max(1, D[k][1]):.0f}% of {D[k][1]} hours')
    return 0
if __name__ == '__main__': sys.exit(main())
