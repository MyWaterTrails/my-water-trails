"""Look only, no app: NOAA's predicted highs and lows on Dec 30 at the tide station the app used and at the one on the place's own water; and how far a sine between Slack
and Max is from NOAA's own speeds at its main current stations."""
import datetime as dt, json, math, sys, urllib.parse, urllib.request, concurrent.futures as cf
API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'; T = json.load(open('tests/fixtures/tide-stations.json')) if len(sys.argv) < 2 else []
def get(**q):
    for _ in range(3):
        try: return json.load(urllib.request.urlopen(API + urllib.parse.urlencode({'units': 'english', 'time_zone': 'lst_ldt', 'format': 'json', **q}), timeout=30))
        except Exception as e: err = str(e)
    return {'error': err}
ids = {s['name']: s['id'] for s in T}
def tide(n):
    i = next((v for k, v in ids.items() if n in k), n); j = get(product='predictions', station=i, begin_date='20261230', range='26', datum='MLLW', interval='hilo'); return i, ' '.join(f"{p['t'][8:]} {p['type']} {float(p['v']):.1f}" for p in j.get('predictions', [])) or str(j)[:150]
for place, a, b in [('Shoelace Park', 'Riverdale', 'Hunts Point'), ('Bayswater Park', 'East Rockaway Inlet', 'Motts Basin'), ('Rock Dock', 'Hell Gate', 'Randalls Island'), ('Plank Road', 'Williamsburg Bridge', 'Newtown Creek'), ('Gerritsen Creek', 'Mill Basin', 'Plumb Beach'),
        ('Swindler Cove', 'Dyckman', 'Spuyten Duyvil'), ('Montauk, ocean side', 'Fort Pond Bay', 'Shinnecock Inlet'), ('Montauk, ocean side', 'Fort Pond Bay', '8512354')]: print(f'{place}: the app had {a}', *tide(a), '| own water', b, *tide(b))
c = get(product='x') and json.load(urllib.request.urlopen('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=currentpredictions', timeout=60))['stations']
S = [s for s in c if s['type'] == 'H' and 40.4 < s['lat'] < 41.1 and -74.3 < s['lng'] < -73.6]; t = lambda x: dt.datetime.fromisoformat(x).timestamp()
def one(s):
    q = dict(product='currents_predictions', station=s['id'], begin_date='20261230', time_zone='gmt'); q |= {'bin': s['currbin']} if s.get('currbin') else {}
    ev = sorted((t(e['Time']), e['Type'], float(e['Velocity_Major'])) for e in get(**q, range='192', interval='MAX_SLACK').get('current_predictions', {}).get('cp', [])); ser = get(**q, range='191', interval='6').get('current_predictions', {}).get('cp', []); d = []
    for e in ser:
        x = t(e['Time']); a = [v for v in ev if v[0] <= x]; b = [v for v in ev if v[0] > x]
        if not a or not b or 'Velocity_Major' not in e: continue
        a, b = a[-1], b[0]
        if (a[1] == 'slack') == (b[1] == 'slack') or b[0] - a[0] > 32400: continue
        peak, part = (b[2], x - a[0]) if a[1] == 'slack' else (a[2], b[0] - x); d.append((abs(peak * math.sin(math.pi / 2 * part / (b[0] - a[0])) - float(e['Velocity_Major'])), e['Time'], float(e['Velocity_Major']), round(peak * math.sin(math.pi / 2 * part / (b[0] - a[0])), 2)))
    return s['name'], s['id'], sorted(d)
rows = [r for r in cf.ThreadPoolExecutor(4).map(one, {s['id']: s for s in S}.values()) if r[2]]; al = sorted(x[0] for r in rows for x in r[2])
print(f'SINE beside NOAA at {len(rows)} main stations, 8 days, {len(al)} times: half within {al[len(al)//2]:.2f} kt, 9 in 10 within {al[int(len(al)*.9)]:.2f}, worst {al[-1]:.2f}; over 0.1 kt {sum(x > .1 for x in al)/len(al):.0%}, over 0.3 kt {sum(x > .3 for x in al)/len(al):.0%}')
for r in sorted(rows, key=lambda r: -r[2][-1][0])[:8] + [r for r in rows if r[1] == 'NYH1904']: print(' ', r[0], r[1], 'worst', [round(r[2][-1][0], 2), *r[2][-1][1:]], '9 in 10 within', round(r[2][int(len(r[2])*.9)][0], 2))
