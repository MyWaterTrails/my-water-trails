"""Look only: water temperature at Rockaway Inlet (USGS 01311875) and at NOAA's stations for the same hours, and the city's samples in Jamaica Bay. Prints packed tables. python temp_city.py"""
import base64, gzip, json, re, time, urllib.request, urllib.parse
def raw(u, n=5):
    for i in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'Accept-Encoding': 'identity', 'User-Agent': 'Mozilla/5.0'}), timeout=120).read().decode()
        except Exception as e:
            err = f'{e} {getattr(e, "read", lambda: b"")()[:200]}'
            if '404' in err or '400' in err: break
            time.sleep(6 * (i + 1))
    print('NO ANSWER', u[:200], err, flush=True); return ''
def pack(name, text):
    b = base64.b64encode(gzip.compress(text.encode(), 9)).decode(); print('PACK', name, len(text), len(b), flush=True)
    for i in range(0, len(b), 4000): print(f'DATA {name} {b[i:i + 4000]}', flush=True)
C = 'https://data.cityofnewyork.us/'
v = json.loads(raw(C + 'api/views/5uug-f49n.json')); names = [c['fieldName'] for c in v['columns']]; print('CITY MORE COLUMNS', [n for n in names if re.search('lat|lon|long|type|remark|note', n)], 'UPDATED', v.get('rowsUpdatedAt'), flush=True)
want = [n for n in names if n in ('sampling_location', 'sample_date', 'sample_time', 'top_sample_temperature_c', 'bottom_sample_temperature_c', 'site_actual_depth_ft', 'top_sample_depth_ft', 'bottom_sample_depth_ft', 'lat', 'long', 'latitude', 'longitude', 'duplicate_sample')]
out = []
for k in range(0, 400000, 20000):
    t = raw(C + 'resource/5uug-f49n.json?' + urllib.parse.urlencode({'$select': ','.join(want), '$where': "sample_date >= '2010-01-01T00:00:00'", '$order': ':id', '$limit': 20000, '$offset': k})); d = json.loads(t) if t else []
    out += d; print('CITY', k, len(d), flush=True)
    if len(d) < 20000: break
pack('city', json.dumps([want] + [[r.get(n) for n in want] for r in out]))
A = 'https://api.tidesandcurrents.noaa.gov/'
for i in ('8518750', '8531680', '8516945'):
    out = []
    for y in [2010, 2011, 2012, 2013, 2020, 2021, 2022, 2023, 2024, 2025, 2026]:
        for a, b in ((f'{y}0101', f'{y}0630'), (f'{y}0701', f'{y}1231')):
            t = raw(A + f'api/prod/datagetter?product=water_temperature&units=metric&time_zone=gmt&format=json&interval=h&station={i}&begin_date={a}&end_date={b}'); d = json.loads(t) if t else {}
            if 'data' not in d: print('NOAA', i, a, str(d)[:160], flush=True)
            out += [f"{x['t']},{x.get('v')},{x.get('f')}" for x in d.get('data', [])]
    print('NOAA', i, len(out), flush=True); pack('more_' + i, '\n'.join(out))
