"""How old NOAA's chart server's dredged channels are, for the charts where they differ from NOAA's own download."""
import json, sys, urllib.parse, urllib.request
B = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer'; get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90))
I = next(l['id'] for l in get(B + '?f=json')['layers'] if 'Dredged' in l['name'] and l.get('geometryType', '').endswith('Polygon'))
for c in sys.argv[1:]:
    for f in get(f'{B}/{I}/query?' + urllib.parse.urlencode({'f': 'json', 'where': f"DSNM LIKE '{c}%'", 'outFields': '*', 'returnGeometry': 'false'})).get('features', []):
        a = f['attributes']; print('AGE', c, a.get('OBJNAM'), a.get('DRVAL1'), a.get('SORDAT'), a.get('SORIND'), a.get('INFORM'))
