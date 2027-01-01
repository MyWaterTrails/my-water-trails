"""Look only: the named water areas of NOAA's charts (SEAARE, RIVERS, CANALS, LAKARE) from Long Branch to Montauk and up to Beacon, as outlines with their
names. NOAA's corrections are applied. Kept as out/waternames.json.gz. Usage: python3 tools/water_names.py   (needs network and ogr2ogr)"""
import collections, concurrent.futures as cf, gzip, io, json, os, pathlib, subprocess, time, urllib.request, zipfile
K = pathlib.Path('out'); K.mkdir(exist_ok=True); W = pathlib.Path('/tmp/enc'); W.mkdir(exist_ok=True); C = json.load(open('tools/water_name_charts.json'))
def one(c):
    n = c[0]
    for k in range(4):
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://www.charts.noaa.gov/ENCs/{n}.zip', headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read())); break
        except Exception as e: last = e; time.sleep(3)
    else: return n, 'FAILED ' + str(last), []
    for f in z.namelist():
        b = os.path.basename(f)
        if b.startswith(n + '.0'): (W / b).write_bytes(z.read(f))
    out = []
    for L in ('SEAARE', 'RIVERS', 'CANALS', 'LAKARE'):
        d = W / f'{n}_{L}.json'; subprocess.run(['ogr2ogr', '-q', '-f', 'GeoJSON', '-skipfailures', str(d), str(W / f'{n}.000'), L], env=dict(os.environ, OGR_S57_OPTIONS='SPLIT_MULTIPOINT=ON,RETURN_PRIMITIVES=OFF,LNAM_REFS=ON'), capture_output=True)
        if d.exists() and d.stat().st_size > 2:  # a chart without this kind of area gives an empty file
            for f in json.load(open(d), parse_float=lambda x: round(float(x), 5)).get('features', []):
                p, g = f['properties'], f.get('geometry')
                if g and p.get('OBJNAM'): out.append([p['OBJNAM'], L, p.get('CATSEA'), n, c[1], g['type'], g['coordinates']])
    return n, c[1], out
T, no = [], []
with cf.ThreadPoolExecutor(8) as ex:
    for n, s, o in ex.map(one, C):
        T += o
        if 'FAILED' in str(s): no.append((n, s))
with gzip.open(K / 'waternames.json.gz', 'wt') as f: json.dump(T, f, separators=(',', ':'))
print(len(C), 'charts,', len(no), 'not answered', no[:5]); print(len(T), 'named areas,', len({t[0] for t in T}), 'names'); print(collections.Counter((t[1], t[5]) for t in T)); print(collections.Counter(str(t[2]) for t in T))
