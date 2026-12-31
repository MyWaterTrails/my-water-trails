"""How old the soundings are that NOAA's chart server shows for a chart: count by source date. Usage: oldcopy.py chart names"""
import collections, json, sys, urllib.parse, urllib.request
B = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer'; get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90))
S = next(l['id'] for l in get(B + '?f=json')['layers'] if l['name'].endswith('Sounding_point'))
for c in sys.argv[1:]:
    n = collections.Counter(); off = 0
    while True:
        f = get(f'{B}/{S}/query?' + urllib.parse.urlencode({'f': 'json', 'where': f"DSNM LIKE '{c}%'", 'outFields': 'SORDAT,SORIND', 'returnGeometry': 'false', 'resultOffset': off, 'resultRecordCount': 1000})).get('features', []); off += len(f)
        for x in f: n[(x['attributes']['SORDAT'], x['attributes']['SORIND'])] += 1
        if len(f) < 1000: break
    print('SOURCE', c, sum(n.values()), n.most_common(8))
