"""Look only: water temperature at Rockaway Inlet (USGS 01311875) and at NOAA's stations for the same hours, and the city's samples in Jamaica Bay. Prints packed tables. python temp_fetch.py"""
import base64, gzip, json, time, urllib.request, urllib.parse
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
W = 'https://waterservices.usgs.gov/nwis/'
pack('usgs_site', raw(W + 'site/?format=rdb&sites=01311875&seriesCatalogOutput=true&siteStatus=all') + '\n' + raw(W + 'site/?format=rdb&sites=01311875&siteOutput=expanded'))
pack('usgs_near', raw(W + 'site/?format=rdb&bBox=-74.05,40.50,-73.70,40.70&parameterCd=00010&seriesCatalogOutput=true&siteStatus=all'))
rows = []; meta = set()
for y in range(2014, 2020):
    for a, b in ((f'{y}-01-01', f'{y}-06-30'), (f'{y}-07-01', f'{y}-12-31')):
        t = raw(W + f'iv/?format=json&sites=01311875&parameterCd=00010&startDT={a}&endDT={b}&siteStatus=all')
        for s in (json.loads(t)['value']['timeSeries'] if t else []):
            for m in s['values']:
                d = json.dumps(m.get('method')); meta.add(d + ' | ' + s['variable']['variableDescription'])
                rows += [f"{v['dateTime']},{v['value']},{'/'.join(v['qualifiers'])},{(m.get('method') or [{}])[0].get('methodID')}" for v in m['value']]
        print('USGS', a, len(rows), flush=True)
print('METHODS', meta); pack('usgs_iv', '\n'.join(rows))
A = 'https://api.tidesandcurrents.noaa.gov/'
for i in ('8518750', '8531680', '8516945'):
    out = []
    for y in range(2014, 2020):
        for a, b in ((f'{y}0101', f'{y}0630'), (f'{y}0701', f'{y}1231')):
            t = raw(A + f'api/prod/datagetter?product=water_temperature&units=metric&time_zone=gmt&format=json&interval=h&station={i}&begin_date={a}&end_date={b}'); d = json.loads(t) if t else {}
            if 'data' not in d: print('NOAA', i, a, str(d)[:160], flush=True)
            out += [f"{x['t']},{x.get('v')},{x.get('f')}" for x in d.get('data', [])]
    print('NOAA', i, len(out), flush=True); pack('noaa_' + i, '\n'.join(out))
    pack('meta_' + i, raw(A + f'mdapi/prod/webapi/stations/{i}.json?expand=details,sensors') + '\n' + raw(A + f'mdapi/prod/webapi/stations/{i}/sensors.json'))
C = 'https://data.cityofnewyork.us/'
v = raw(C + 'api/views/5uug-f49n.json'); cols = [(c['fieldName'], c['name']) for c in json.loads(v)['columns']] if v else []; print('CITY COLUMNS', cols, flush=True)
one = raw(C + 'resource/5uug-f49n.json?$limit=2'); print('CITY SAMPLE', one[:3000], flush=True)
