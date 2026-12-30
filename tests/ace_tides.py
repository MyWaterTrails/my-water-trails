"""Look only: NOAA's next highs and lows at the tide station the app takes for a place, and at the one its own water leads to. No browser."""
import datetime as dt
from geo_get import get
PAIR = [('Swindler Cove, Harlem River', '8518902', '8518903'), ('Shoelace Park, Bronx River', '8518905', '8518621'), ('Bayswater Park, Jamaica Bay', '8516881', '8516925'), ('Gerritsen Creek', '8517519', '8517531'), ('Plumb Beach', '8517531', '8517756'), ('Plank Road, Newtown Creek', '8518699', '8517673'), ('Rock Dock', '8517401', '8518643'),
        ('Off Rockaway Beach, ocean', '8517137', '8516881'), ('Off Long Beach, ocean', '8516663', '8516385'), ('Montauk ocean side: Fort Pond Bay, and the ocean at Shinnecock Inlet', '8510560', '8512354'), ('and Lake Montauk', '8510560', '8510448'), ('and Sandy Hook to Shinnecock', '8512354', '8531680')]
now = dt.datetime.now(dt.timezone.utc)
def hl(i):
    j = get(f'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&station={i}&datum=MLLW&units=english&time_zone=gmt&format=json&interval=hilo&begin_date={now:%Y%m%d}&range=96&application=MyWaterTrails')
    return [(dt.datetime.strptime(p['t'], '%Y-%m-%d %H:%M'), float(p['v']), p['type']) for p in j.get('predictions') or []]
for n, a, b in PAIR:
    A, B = hl(a), hl(b); out = []
    for t, v, y in A:
        c = [x for x in B if x[2] == y]; c = min(c, key=lambda x: abs((x[0] - t).total_seconds())) if c else None
        if c and abs((c[0] - t).total_seconds()) < 5 * 3600: out.append((y, round((c[0] - t).total_seconds() / 60), round(c[1] - v, 1)))
    f = lambda y: [x for x in out if x[0] == y][:6]; print(n, a, 'to', b, '| highs: minutes, feet', [x[1:] for x in f('H')], '| lows', [x[1:] for x in f('L')], len(A), len(B))
j = get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=tidepredictions'); print([(x['id'], x['name'], x['lat'], x['lng']) for x in j['stations'] if 40.75 < x['lat'] < 41.15 and -72.7 < x['lng'] < -71.8])
