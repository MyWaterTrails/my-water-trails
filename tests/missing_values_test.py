"""A value that a source leaves out reads as missing, never as zero, never as calm or dry, and never as another water's value (Dec 30). Made-up answers,
nothing live. Usage: python3 tests/missing_values_test.py"""
import asyncio, json, re, sys, urllib.parse as up
import fixtures as F
from playwright.async_api import async_playwright
TXT = "(q)=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()"
H = {'Access-Control-Allow-Origin': '*'}; NOW = F.fmt(F.H0)
FAR = {'kind': 'water', 'id': 'far', 'name': 'Off Shinnecock', 'sub': '', 'lat': 40.8, 'lon': -72.45}; BAY = {'kind': 'water', 'id': 'bay', 'name': 'Fort Pond Bay', 'sub': '', 'lat': 41.05, 'lon': -71.96}
def water(name, lat, lon): return {'kind': 'water', 'id': name, 'name': name, 'sub': '', 'lat': lat, 'lon': lon}
TEMP = r'Water temp ?'; wt = lambda a: noaa(lambda q: a if q.get('product') == 'water_temperature' else None)
def noaa(fn):
    async def add(pg):
        async def h(route):
            a = fn(dict(up.parse_qsl(up.urlparse(route.request.url).query)))
            await (route.fallback() if a is None else route.fulfill(status=a, body='busy', headers=H) if isinstance(a, int) else route.fulfill(status=200, content_type='application/json', body=json.dumps(a), headers=H))
        await pg.route('https://api.tidesandcurrents.noaa.gov/**', h)
    return add
def nws(change):
    async def add(pg):
        async def h(route):
            u = route.request.url
            if '/gridpoints/' not in u or 'hourly' in u: return await route.fallback()
            x, y = map(int, re.search(r'/OKX/(\d+),(\d+)', u).groups()); g = F.grid(x, y, y < 27); change(g['properties']); await route.fulfill(status=200, content_type='application/json', body=json.dumps(g), headers=H)
        await pg.route('https://api.weather.gov/**', h)
    return add
async def no_model(pg): await pg.route('https://marine-api.open-meteo.com/**', lambda r: r.abort())
none = {'values': []}
def early(p): p['quantitativePrecipitation'] = {'values': [v for v in p['quantitativePrecipitation']['values'] if F.dt.datetime.fromisoformat(v['validTime'].split('/')[0]) < F.H0 + F.dt.timedelta(hours=65)]}
CASES = [  # what is missing, how, where, what is set, what is read, what must and must not be there
    ('water temperature sent empty', noaa(lambda q: {'metadata': {'name': 'The Battery'}, 'data': [{'t': NOW, 'v': ''}]} if q.get('product') == 'water_temperature' else None), None, {}, '.sec', r'— No recent reading', r'0°F'),
    ('water temperature 7 hours old', wt({'data': [{'t': F.fmt(F.H0 - F.dt.timedelta(hours=7)), 'v': '44.1'}]}), None, {}, '.sec', TEMP + '— ?No recent reading', r'44°F'),
    ('water temperature, NOAA fails', wt(503), None, {}, '.sec', TEMP + '— ?No recent reading', r'°F|No station near'),
    ('NOAA fails to send the list of sensors: that is not "none near"', noaa(lambda q: 503 if q.get('type') == 'watertemp' else None), None, {}, '.sec', TEMP + '— ?No recent reading', r'°F|No station near'),
    ('water temperature at Pier 4', None, None, {}, '.sec', TEMP + r'44°F ?NOAA The Battery, ', r'No station near'),
    ('Canarsie: no other water\'s temperature', None, water('Canarsie Pier', 40.6285, -73.8838), {}, '.sec', TEMP + '— ?No station near', r'°F|Battery'),
    ('Fort Totten: Kings Point is silent, and The Battery doesn\'t stand in', None, water('Fort Totten', 40.7955, -73.7800), {}, '.sec', TEMP + '— ?No recent reading', r'°F|Battery'),
    ('Fort Pond Bay has Montauk\'s', None, BAY, {}, '.sec', TEMP + r'47°F ?NOAA Montauk, ', r'No station near'),
    ('and Ditch Plains, on the ocean side, none', None, water('Ditch Plains', 41.035, -71.917), {}, '.sec', TEMP + '— ?No station near', r'°F|Montauk,'),
    ('tide heights sent empty', noaa(lambda q: {'predictions': [{**e, 'v': ''} for e in (F.tide_hilo(F.H0) if q.get('interval') == 'hilo' else F.tide_series(F.H0 - F.dt.timedelta(hours=20)))]} if q.get('product') == 'predictions' else None), None, {}, '#readings', r'Tide Height ?—', r'0\.0 ft'),
    ('gusts left out', nws(lambda p: p.update(windGust=none)), None, {'day': 1}, '#g-weather', r'Gusts not available', r'No gusts'),
    ('wind direction left out: no arrow either', nws(lambda p: p.update(windDirection=none)), None, {}, '#readings [data-go=wind]', r'^Wind ?\d+ kt', r'°|\b[NESW]{1,3}\b(?! ?\d)'),
    ('rain amounts left out for a day', nws(lambda p: p.update(quantitativePrecipitation=none)), None, {'day': 1, 'atmoTab': 'precip'}, '#g-weather', r'NWS has no rain amounts for this day yet\.', r'No precipitation expected'),
    ('rain amounts that end after 65 hours, 4 days on', nws(early), None, {'day': 4, 'atmoTab': 'precip'}, '#g-weather', r'NWS has no rain amounts for this day yet\.', r'No precipitation expected'),
    ('real zeros stay zeros', nws(lambda p: [p[k]['values'].__setitem__(slice(None), [{**v, 'value': 0} for v in p[k]['values']]) for k in ('quantitativePrecipitation', 'probabilityOfPrecipitation')]), None, {'day': 1, 'atmoTab': 'precip'}, '#g-weather', r'0 ?% ?No precipitation expected', r'no rain amounts'),
    ('no station near, in the list', None, FAR, {'tideView': 'list'}, '#g-tidal', r'No nearby current station\. No local tide prediction available The nearest station is too far away to show\.', r'Loading'),
    ('no waves for Montauk: never New York\'s', no_model, BAY, {}, '#g-swell', r"Wave forecast could not be loaded The wave model didn't answer", r'Upper (?:New York )?Bay|Narrows|\d ft Period'),
]
async def case(b, c, bad):
    name, add, loc, state, q, must, never = c; ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await F.install(pg)
    if add: await add(pg)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(2500)
    await pg.evaluate("([p,s])=>window.__mwt.set({...(p?{focus:p}:{}),...s,sheet:'expanded'})", [loc, state]); t = ''
    for _ in range(12):
        await pg.wait_for_timeout(700); t = await pg.evaluate(TXT, q)
        if re.search(must, t): break
    good = bool(re.search(must, t)) and not re.search(never, t)
    if 'no arrow' in name: good = good and await pg.evaluate("document.querySelectorAll('#readings [data-go=wind] .wdir').length") == 0
    print('PASS' if good else 'FAIL', name, '' if good else f'[{t[:300]}]', flush=True); bad.extend([] if good else [name]); await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); gate = asyncio.Semaphore(3)
        async def one(c):
            async with gate: await case(b, c, bad)
        await asyncio.gather(*[one(c) for c in CASES]); await b.close()
    print(len(CASES) - len(bad), 'of', len(CASES), 'passed'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
