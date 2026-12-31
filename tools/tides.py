"""NOAA's own high and low tides beside what the app's open sheet showed (Dec 31, read off the page)."""
import json, urllib.parse, urllib.request
APP = {'Tarrytown': ['16:06 2.8', '22:44 0.1'], 'Peekskill': ['16:45 2.5', '23:50 0.0'], 'Haverstraw': ['16:49 2.6', '23:31 -0.2'], 'Beacon, Flushkill': ['17:49 2.8', '00:18 0.0'], 'Newburgh': ['18:03 2.5', '00:50 0.0'], 'Alpine, N.J.': ['21:49 0.1', '03:58 3.7'],
       'Long Neck Point': ['17:34 6.2', '23:48 0.4'], 'Cos Cob Harbor': ['17:36 6.3', '23:53 0.3'], 'Cold Spring Harbor': ['17:47 6.6', '23:56 0.2']}
G = 'https://api.tidesandcurrents.noaa.gov/'; get = lambda u: json.load(urllib.request.urlopen(u, timeout=60)); S = {s['name']: s['id'] for s in get(G + 'mdapi/prod/webapi/stations.json?type=tidepredictions')['stations'] if 40.8 < s['lat'] < 41.6 and -74.1 < s['lng'] < -73.4}; bad = 0
for n, want in APP.items():
    i = next((v for k, v in S.items() if k.startswith(n)), None); p = get(G + 'api/prod/datagetter?' + urllib.parse.urlencode(dict(product='predictions', station=i, interval='hilo', datum='MLLW', begin_date='20261231', range=48, units='english', time_zone='lst_ldt', format='json')))['predictions']
    noaa = {f"{x['t'][11:]} {float(x['v']):.1f}".replace('-0.0', '0.0') for x in p}; ok = all(w in noaa for w in want); bad += not ok; print('TIDE', 'same' if ok else 'DIFFERS', n, i, want, '' if ok else sorted(noaa))
print('TIDE', bad, 'of', len(APP), 'differ')
