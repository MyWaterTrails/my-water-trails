"""Look only: which NOAA stations measure water temperature near the app's waters, what they read now, and how far apart they are in winter and summer. python temp_look.py"""
import json, time, urllib.request, statistics as st
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(u, timeout=40))
        except Exception as e: err = e; time.sleep(4)
    return {'error': str(err)}
L = [s for s in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=watertemp').get('stations', []) if 40.2 < float(s['lat']) < 41.7 and -74.5 < float(s['lng']) < -71.6]
B = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=water_temperature&units=english&time_zone=lst_ldt&format=json&station='
for s in L:
    now = (get(B + s['id'] + '&date=latest').get('data') or [{}])[0]; out = []
    for a, b in (('20260201', '20260228'), ('20260501', '20260531'), ('20260801', '20260831'), ('20261221', '20261230')):
        v = [float(x['v']) for x in get(B + s['id'] + f'&interval=h&begin_date={a}&end_date={b}').get('data', []) if x.get('v')]; out.append((round(st.mean(v), 1), len(v)) if v else None)
    print('TEMP', json.dumps([s['id'], s['name'], float(s['lat']), float(s['lng']), now.get('t'), now.get('v'), out]), flush=True)
