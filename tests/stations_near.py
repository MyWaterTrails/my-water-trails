"""Look only: which NOAA and NWS stations measure wind, air temperature, rain, visibility, water temperature or waves near the waters the app covers, how
fresh their readings are, and which of them a browser may ask. Reads public lists and readings, changes nothing. Usage: python3 tests/stations_near.py"""
import collections, concurrent.futures as cf, csv, datetime as dt, io, json, math, re, statistics, sys, time, urllib.request
UA = {'User-Agent': 'MyWaterTrails station survey', 'Accept': 'application/geo+json'}
NOW = dt.datetime.now(dt.timezone.utc)
PLACES = [('Bear Mountain', 41.318, -73.985), ('Haverstraw', 41.19, -73.945), ('Tarrytown', 41.08, -73.875), ('Beacon', 41.505, -73.99), ('Stamford', 41.02, -73.54), ('City Island', 40.85, -73.78), ('The Battery', 40.70, -74.02),
          ('Jamaica Bay', 40.617, -73.835), ('Sandy Hook', 40.46, -74.03), ('Jones Inlet', 40.59, -73.57), ('Democrat Point', 40.63, -73.30), ('Great South Bay', 40.68, -73.10), ('Montauk', 41.078, -71.935)]
def nm(a, b):
    p = math.pi / 180; h = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 3440.065 * 2 * math.asin(math.sqrt(h))
def get(u, h=None, raw=False, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(h or {})}), timeout=40) as r: b = r.read(); return (b.decode('utf8', 'replace'), r.headers) if raw else json.loads(b)
        except Exception as e:
            err = e
            if getattr(e, 'code', 0) in (400, 404): break
            time.sleep(1.5 * (i + 1))
    raise err
def val(p, k): v = p.get(k); return None if not isinstance(v, dict) else v.get('value')
def nws(sid):
    """Every reading of the past 24 hours: how many, how old the newest is, what it measures and what the NWS quality check says of it"""
    try: j = get(f'https://api.weather.gov/stations/{sid}/observations?start={(NOW - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")}')
    except Exception as e: return {'err': str(e)[:40]}
    f = [x['properties'] for x in j.get('features', [])]; n = len(f); out = {'n': n}
    if not n: return out
    ts = sorted(dt.datetime.fromisoformat(p['timestamp']) for p in f); gaps = [(b - a).total_seconds() / 60 for a, b in zip(ts, ts[1:])]
    out.update(age=round((NOW - ts[-1]).total_seconds() / 60), every=round(statistics.median(gaps)) if gaps else None)
    for k, s in (('windSpeed', 'wind'), ('windGust', 'gust'), ('temperature', 'temp'), ('visibility', 'vis'), ('precipitationLastHour', 'rain1h')):
        g = [p for p in f if val(p, k) is not None]; out[s] = len(g)
        if g:
            l = max(g, key=lambda p: p['timestamp']); out[s + '_last'] = round(val(l, k) * {'windSpeed': .539957, 'windGust': .539957, 'visibility': 1 / 1609.34}.get(k, 1), 1); out[s + '_age'] = round((NOW - dt.datetime.fromisoformat(l['timestamp'])).total_seconds() / 60)
            out[s + '_qc'] = dict(collections.Counter(p[k].get('qualityControl') for p in g))
    return out
def main():
    T0 = time.time(); seen = {}
    print('## lists NWS gives for a place')
    for name, la, lo in PLACES:
        try:
            pt = get(f'https://api.weather.gov/points/{la},{lo}')['properties']; u = pt['observationStations']; fs, more = [], u + '?limit=500'
            while more and len(fs) < 3000:
                j = get(more, {'Feature-Flags': 'obs_station_provider'}); g = j.get('features', []); fs += g; more = (j.get('pagination') or {}).get('next') if len(g) >= 500 else None
            rows = []
            for x in fs:
                lo2, la2 = x['geometry']['coordinates'][:2]; q = x['properties']; sid = q['stationIdentifier']; d = nm((la, lo), (la2, lo2)); seen[sid] = dict(name=q['name'], lat=la2, lon=lo2, prov=q.get('provider'), sub=q.get('subProvider'), elev=val(q, 'elevation')); rows.append((d, sid, q['name'], q.get('provider'), q.get('subProvider')))
            print(f'{name}: {pt["gridId"]} grid, {len(rows)} stations; within 15 nmi {sum(r[0] <= 15 for r in rows)}; providers', dict(collections.Counter(f'{r[3]}/{r[4]}' for r in rows)))
            for r in rows[:12]: print('   ', f'{r[0]:.1f} nmi', *r[1:])
        except Exception as e: print(name, 'no list:', e)
    print('\n## every station NWS lists in the three states, inside the box 40.2 to 41.8 N, 74.6 to 71.6 W')
    for st in ('NY', 'NJ', 'CT', 'RI'):
        more, k, got = f'https://api.weather.gov/stations?state={st}&limit=500', 0, 0
        while more and k < 20:
            try: j = get(more, {'Feature-Flags': 'obs_station_provider'})
            except Exception as e: print(st, 'page', k, e); break
            g = j.get('features', []); got += len(g); k += 1
            for x in g:
                lo2, la2 = x['geometry']['coordinates'][:2]
                if 40.2 <= la2 <= 41.8 and -74.6 <= lo2 <= -71.6: q = x['properties']; seen.setdefault(q['stationIdentifier'], dict(name=q['name'], lat=la2, lon=lo2, prov=q.get('provider'), sub=q.get('subProvider'), elev=val(q, 'elevation')))
            more = (j.get('pagination') or {}).get('next') if g else None
        print(st, got, 'stations in', k, 'pages')
    near = {k: v for k, v in seen.items() if min(nm((v['lat'], v['lon']), p[1:]) for p in PLACES) <= 15}
    print(len(seen), 'in the box,', len(near), 'within 15 nmi of a compared place;', dict(collections.Counter(f'{v["prov"]}/{v["sub"]}' for v in near.values())))
    with cf.ThreadPoolExecutor(8) as ex: obs = dict(zip(near, ex.map(nws, near)))
    print('\n## NWS stations that sent a reading in the past 24 hours'); silent = []
    for k, v in sorted(near.items(), key=lambda kv: (str(kv[1]['prov']), str(kv[1]['sub']), kv[0])):
        o = obs[k]; d = sorted((round(nm((v['lat'], v['lon']), p[1:]), 1), p[0]) for p in PLACES)[:3]
        if o.get('n'): print('NWS', json.dumps({'id': k, **v, **o, 'near': d}, separators=(',', ':')))
        else: silent.append(k + ('!' if 'err' in o else ''))
    print('silent for 24 hours:', len(silent), ' '.join(silent))
    print('\n## NOAA CO-OPS stations with weather instruments'); ids = {}
    for t in ('met', 'watertemp', 'visibility', 'wind', 'airtemp'):
        try:
            for x in get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=' + t).get('stations', []):
                la, lo = float(x['lat']), float(x.get('lng') or x.get('lon'))
                if 40.2 <= la <= 41.8 and -74.6 <= lo <= -71.6: ids.setdefault(x['id'], dict(name=x['name'], lat=la, lon=lo, types=[]))['types'].append(t)
        except Exception as e: print(t, 'list:', e)
    def coops(i):
        out = {}
        for pr in ('wind', 'air_temperature', 'water_temperature', 'visibility'):
            try:
                d = get(f'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product={pr}&station={i}&range=24&units=english&time_zone=gmt&format=json&application=MyWaterTrails'); rs = [r for r in d.get('data', []) if (r.get('s') or r.get('v') or '').strip()]
                if rs: r = rs[-1]; out[pr] = dict(n=len(rs), age=round((NOW - dt.datetime.fromisoformat(r['t'] + '+00:00')).total_seconds() / 60), last=r.get('s') or r.get('v'), gust=r.get('g'), dir=r.get('d'), flags=r.get('f'))
                else: out[pr] = str((d.get('error') or {}).get('message', 'empty'))[:60]
            except Exception as e: out[pr] = str(e)[:40]
        return out
    for i, v in ids.items(): print('COOPS', json.dumps({'id': i, **v, **coops(i), 'near': sorted((round(nm((v['lat'], v['lon']), p[1:]), 1), p[0]) for p in PLACES)[:3]}, separators=(',', ':')))
    print('\n## NDBC: buoys, coastal stations and partners'); kinds = {}
    try:
        for m in re.finditer(r'<station ([^>]*)/?>', get('https://www.ndbc.noaa.gov/activestations.xml', raw=True)[0]): a = dict(re.findall(r'(\w+)="([^"]*)"', m[1])); kinds[a['id'].upper()] = a
    except Exception as e: print('names:', e)
    try:
        L = get('https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt', raw=True)[0].splitlines(); H = L[0].lstrip('#').split()
        for l in L[2:]:
            r = dict(zip(H, l.split())); la, lo = float(r['LAT']), float(r['LON'])
            if 40.0 <= la <= 41.8 and -74.6 <= lo <= -71.3:
                a = kinds.get(r['STN'].upper(), {}); t = dt.datetime(*(int(r[x]) for x in ('YYYY', 'MM', 'DD', 'hh', 'mm')), tzinfo=dt.timezone.utc)
                print('NDBC', json.dumps({'id': r['STN'], 'name': a.get('name'), 'owner': a.get('owner'), 'pgm': a.get('pgm'), 'type': a.get('type'), 'elev': a.get('elev'), 'lat': la, 'lon': lo, 'age': round((NOW - t).total_seconds() / 60), **{k: r[k] for k in ('WDIR', 'WSPD', 'GST', 'WVHT', 'DPD', 'ATMP', 'WTMP', 'VIS') if r.get(k) not in (None, 'MM')}, 'near': sorted((round(nm((la, lo), p[1:]), 1), p[0]) for p in PLACES)[:2]}, separators=(',', ':')))
        got = {l.split()[0].upper() for l in L[2:]}
        print('listed there, no reading now:', [(k, a.get('name'), a.get('owner')) for k, a in kinds.items() if k not in got and 40.0 <= float(a['lat']) <= 41.8 and -74.6 <= float(a['lon']) <= -71.3])
    except Exception as e: print('readings:', e)
    print('\n## may a web page ask it?')
    for u in ('https://api.weather.gov/stations/KNYC/observations/latest', 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=met', 'https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt', 'https://coastwatch.pfeg.noaa.gov/erddap/tabledap/cwwcNDBCMet.json?station,time,wspd&time>=now-3hours&station="KPTN6"', 'https://data.neracoos.org/erddap/info/index.json?page=1&itemsPerPage=5'):
        try: h = get(u.replace('"', '%22').replace('>', '%3E'), {'Origin': 'https://example.org'}, raw=True, tries=1)[1]; print(u[:90], '->', h.get('Access-Control-Allow-Origin'))
        except Exception as e: print(u[:90], '->', e)
    print('took', round(time.time() - T0), 's'); return 0
if __name__ == '__main__': sys.exit(main())
