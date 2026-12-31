"""Two charts where NOAA's chart server and NOAA's download differ: what each says about its edition, and the download itself, kept."""
import json, pathlib, sys, urllib.parse, urllib.request, zipfile, io, re
K = pathlib.Path('tests/out/keep/zips'); K.mkdir(parents=True, exist_ok=True); H = {'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=90)
for c in sys.argv[1:]:
    r = get(f'https://www.charts.noaa.gov/ENCs/{c}.zip'); b = r.read(); (K / f'{c}.zip').write_bytes(b); z = zipfile.ZipFile(io.BytesIO(b)); print(c, len(b), r.headers.get('Last-Modified'))
    for i in z.infolist(): print('   ', i.filename, i.file_size, i.date_time)
    for n in z.namelist():
        if re.search(r'\.\d{3}$', n) and c in n: print('   head', n, z.read(n)[:900].decode('latin1').encode('ascii', 'replace').decode()[-420:])
for base in ('https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer',):
    j = json.load(get(base + '?f=json')); print({k: j.get(k) for k in ('serviceDescription', 'description', 'copyrightText')}); L = {l['name']: l['id'] for l in j['layers']}
    for c in sys.argv[1:]:
        for n, i in L.items():
            if not re.search('Sounding_point|Depth_Area$|Quality|Coverage', n): continue
            try: q = json.load(get(f'{base}/{i}/query?' + urllib.parse.urlencode({'f': 'json', 'where': f"DSNM LIKE '{c}%'", 'outFields': '*', 'returnGeometry': 'false', 'resultRecordCount': 1})))
            except Exception as e: print(c, n, e); continue
            f = q.get('features') or []; print(c, n, f[0]['attributes'] if f else str(q)[:150])
