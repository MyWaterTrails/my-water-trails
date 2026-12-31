"""Look only: NOAA's average flood and ebb direction against its own direction at each Max, at every main current station near New York. python dir_look.py"""
import json, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
def get(u):
    for i in range(6):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=40))
            if 'error' not in d: return d
        except Exception: pass
        time.sleep(3)
    return {}
B = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=currents_predictions&units=english&time_zone=lst_ldt&format=json&station='
L = {}
for s in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=currentpredictions').get('stations', []):
    if s.get('type') == 'H' and 40.4 < s['lat'] < 41.15 and -74.3 < s['lng'] < -71.7:
        o = L.get(s['id'])
        if not o or (s.get('depth') or 99) < (o.get('depth') or 99): L[s['id']] = s
def one(s):
    q = B + f"{s['id']}&bin={s['currbin']}"; ev = get(q + '&interval=MAX_SLACK&begin_date=20261230&range=120').get('current_predictions', {}).get('cp', []); out = []
    for day, rng in (('20261230', 61), ('20270102', 61)):
        own = {e['Time']: e for e in get(q + f'&interval=6&vel_type=speed_dir&begin_date={day}&range={rng}').get('current_predictions', {}).get('cp', []) if e.get('Direction') is not None}
        for e in ev:
            if e['Type'] not in ('flood', 'ebb'): continue
            t = dt.datetime.fromisoformat(e['Time']); k = [(abs((dt.datetime.fromisoformat(x) - t).total_seconds()), x) for x in own]
            if not k or min(k)[0] > 360: continue
            o = own[min(k)[1]]; mean = e['meanFloodDir'] if e['Type'] == 'flood' else e['meanEbbDir']; d = abs((float(o['Direction']) - mean + 180) % 360 - 180); out.append((round(d, 1), e['Time'], e['Type'], mean, o['Direction'], abs(float(e['Velocity_Major']))))
    return s, out
with ThreadPoolExecutor(5) as p: R = list(p.map(one, L.values()))
allv = [(x[0], s['name'], s['id'], *x[1:]) for s, o in R for x in o]
for s, o in R:
    if s['id'] == 'NYH1920': print('NYH1920', *o, sep='\n  ')
    if not o: print('nothing', s['id'], s['name'])
n = len(allv); print('TOTAL', len(R), 'stations', n, 'maxes; same whole degree', sum(x[0] < .5 for x in allv), '; within 5', sum(x[0] <= 5 for x in allv), '; over 10', sum(x[0] > 10 for x in allv), '; over 22', sum(x[0] > 22 for x in allv))
seen = set()
for x in sorted(allv, reverse=True):
    if x[2] not in seen: seen.add(x[2]); print('  ', *x)
    if len(seen) > 14: break
