"""Look only: how well does one station's wind (and air temperature) speak for another place? NOAA's stations on the water are the yardstick, and every other station is
compared with them hour by hour: a year of hourly airport reports (Iowa State's archive of NWS reports) and a year of NOAA's hourly readings; then a week of the
stations that only the NWS service carries. Usage: python3 tests/stations_compare.py"""
import collections, concurrent.futures as cf, csv, datetime as dt, io, json, math, statistics as st, sys, time
from stations_near import get, nm
NOW = dt.datetime.now(dt.timezone.utc); A = NOW - dt.timedelta(days=364); H = lambda t: t.replace(minute=0, second=0, microsecond=0, tzinfo=None)
WATER = {'8530973': ('Robbins Reef', 40.6584, -74.0647), '8516945': ('Kings Point', 40.8103, -73.7649), '8531680': ('Sandy Hook', 40.4669, -74.0094), '8519532': ('Mariners Harbor', 40.6383, -74.16), '8510560': ('Montauk NOAA', 41.0483, -71.9594), '8467150': ('Bridgeport NOAA', 41.1758, -73.184), '8465705': ('New Haven NOAA', 41.2833, -72.9083), '8518750': ('The Battery', 40.7006, -74.0142)}
LAND = {'NYC': ('Central Park', 40.7833, -73.9667), 'LGA': ('LaGuardia', 40.7792, -73.88), 'JFK': ('JFK', 40.6386, -73.7622), 'EWR': ('Newark', 40.6825, -74.1694), 'TEB': ('Teterboro', 40.85, -74.061), 'JRB': ('Downtown Manhattan heliport', 40.7012, -74.009), 'HPN': ('White Plains', 41.067, -73.7076), 'FRG': ('Farmingdale', 40.7288, -73.4134), 'ISP': ('Islip', 40.7952, -73.1002), 'HWV': ('Shirley', 40.8218, -72.869), 'MTP': ('Montauk Airport', 41.0765, -71.9208), 'BDR': ('Bridgeport Airport', 41.1583, -73.1289), 'HVN': ('New Haven Airport', 41.2639, -72.8872), 'SWF': ('Newburgh Stewart', 41.504, -74.105), 'POU': ('Poughkeepsie', 41.6266, -73.8842), 'MGJ': ('Montgomery', 41.5092, -74.2649), 'BID': ('Block Island', 41.1681, -71.5778), 'JPX': ('East Hampton', 40.9596, -72.2518), 'FOK': ('Westhampton', 40.8437, -72.6318)}
def coops(i):
    out = {}
    for pr, k in (('wind', 'w'), ('air_temperature', 't')):
        try:
            for r in get(f'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product={pr}&station={i}&begin_date={A:%Y%m%d}&end_date={NOW:%Y%m%d}&interval=h&units=english&time_zone=gmt&format=json&application=MyWaterTrails').get('data', []):
                v = (r.get('s') or r.get('v') or '').strip()
                if v: out.setdefault(H(dt.datetime.fromisoformat(r['t'])), {}).update({k: float(v), **({'g': float(r['g'])} if (r.get('g') or '').strip() else {})})
        except Exception as e: print(i, pr, e)
    return out
def iem(s):
    u = f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={s}&data=sknt&data=gust&data=tmpf&year1={A.year}&month1={A.month}&day1={A.day}&year2={NOW.year}&month2={NOW.month}&day2={NOW.day}&tz=Etc/UTC&format=onlycomma&latlon=no&missing=empty&trace=empty&report_type=3'
    out = {}
    try:
        for r in csv.DictReader(io.StringIO(get(u, {'Accept': '*/*'}, raw=True, tries=5)[0])):
            t = dt.datetime.fromisoformat(r['valid']); k = H(t + dt.timedelta(minutes=30)); d = {}  # a report at 8:51 speaks for 9:00
            if r['sknt']: d['w'] = float(r['sknt'])
            if r['tmpf']: d['t'] = float(r['tmpf'])
            if d: out.setdefault(k, {}).update(d)
    except Exception as e: print(s, e)
    return out
def score(T, C, k='w', lo=None):
    ks = [x for x in T if x in C and k in T[x] and k in C[x] and 11 <= x.hour <= 23]  # daylight hours, when people paddle
    if len(ks) < 40: return None
    d = [C[x][k] - T[x][k] for x in ks]; o = dict(n=len(ks), truth=round(st.mean(T[x][k] for x in ks), 1), here=round(st.mean(C[x][k] for x in ks), 1), miss=round(st.mean(map(abs, d)), 1))
    if k == 'w':
        big = [x for x in ks if T[x]['w'] >= 12]; o.update(hours12=len(big), low5=round(100 * sum(C[x]['w'] <= T[x]['w'] - 5 for x in big) / len(big)) if big else None, calm=round(100 * sum(C[x]['w'] < 6 for x in big) / len(big)) if big else None)
    return o
def week(sid):
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for back in range(7):
        a, b = NOW - dt.timedelta(days=back + 1), NOW - dt.timedelta(days=back)
        try: fs = get(f'https://api.weather.gov/stations/{sid}/observations?start={a:%Y-%m-%dT%H:%M:%SZ}&end={b:%Y-%m-%dT%H:%M:%SZ}').get('features', [])
        except Exception as e: continue
        for f in fs:
            p = f['properties']; h = H(dt.datetime.fromisoformat(p['timestamp']) + dt.timedelta(minutes=30)); w, t = p['windSpeed']['value'], p['temperature']['value']
            if w is not None: acc[h]['w'].append(w * .539957)
            if t is not None: acc[h]['t'].append(t * 1.8 + 32)
    return {h: {k: st.mean(v) for k, v in d.items()} for h, d in acc.items()}
def main():
    with cf.ThreadPoolExecutor(4) as ex: W = dict(zip(WATER, ex.map(coops, WATER)))
    L = {}
    for s in LAND: L[s] = iem(s); time.sleep(1)
    print('hours kept:', {WATER[k][0]: sum('w' in v for v in d.values()) for k, d in W.items()}, {k: sum('w' in v for v in d.values()) for k, d in L.items()})
    for k, what in (('w', 'WIND, knots, a year, 6 AM to 7 PM'), ('t', 'AIR TEMPERATURE, °F, a year, 6 AM to 7 PM')):
        print('\n##', what, '(truth: mean there; here: mean at the other station; miss: mean difference; low5: of hours with 12 kt or more there, % where the other reads 5 kt or more lower; calm: % where it reads under 6)')
        for t, (name, *at) in WATER.items():
            rows = []
            for c, (cn, *ca) in {**{x: y for x, y in WATER.items() if x != t}, **LAND}.items():
                d = nm(at, ca)
                if d <= 32:
                    o = score(W[t], W.get(c) or L.get(c), k)
                    if o: rows.append((d, 'water' if c in WATER else 'land', cn, o))
            if rows: print('at', name)
            for r in sorted(rows): print(f'   {r[0]:5.1f} nmi {r[1]:5} {r[2]:28}', ' '.join(f'{a}={b}' for a, b in r[3].items()))
    print('\n## LAND AGAINST LAND up the Hudson, wind, a year')
    for a, b in (('SWF', 'HPN'), ('SWF', 'POU'), ('SWF', 'MGJ'), ('POU', 'HPN'), ('HPN', 'LGA'), ('HPN', 'TEB')): print('  ', LAND[a][0], 'by', LAND[b][0], f'{nm(LAND[a][1:], LAND[b][1:]):.1f} nmi', score(L[a], L[b]))
    print('\n## THE PAST WEEK, stations that only the NWS service carries')
    X = {'STDC3': ('Stamford Harbor', 41.03, -73.54), 'KSBN4': ('Keansburg', 40.45, -74.14), 'FIRN6': ('Watch Hill, Fire Island', 40.69, -72.99), 'TS745': ('USMA, West Point', 41.37, -73.97), 'REYN6': ('Reynolds Channel', 40.59, -73.58), 'NJ12': ('Jersey City', 40.71, -74.05), 'KSWF': ('Newburgh Stewart', 41.504, -74.105), 'KHPN': ('White Plains', 41.067, -73.7076), 'KPOU': ('Poughkeepsie', 41.6266, -73.8842), 'KJRB': ('Downtown Manhattan', 40.7012, -74.009)}
    with cf.ThreadPoolExecutor(5) as ex: Q = dict(zip(X, ex.map(week, X)))
    print('hours:', {k: len(v) for k, v in Q.items()})
    for a, b, B in (('STDC3', '8467150', W), ('STDC3', 'KHPN', Q), ('STDC3', '8516945', W), ('KSBN4', '8531680', W), ('KSBN4', '8530973', W), ('TS745', 'KSWF', Q), ('TS745', 'KHPN', Q), ('TS745', 'KPOU', Q), ('NJ12', '8530973', W), ('KJRB', '8530973', W)):
        print('  ', X[a][0], 'against', b, 'wind', score(Q[a], B[b]), 'temp', score(Q[a], B[b], 't'))
    return 0
if __name__ == '__main__': sys.exit(main())
