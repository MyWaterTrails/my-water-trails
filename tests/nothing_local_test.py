"""Nothing local to show, and why: no forecast or station for the water, one too far away, one on other water, or an answer that didn't come, which never reads as
none. Also the line for a modeled speed, and the marine forecast of the place's own zone (owner, Dec 30). Made-up answers. Usage: python3 tests/nothing_local_test.py"""
import asyncio, json, re, sys
import fixtures as F
from playwright.async_api import async_playwright
TXT = "(q)=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()"
H = {'Access-Control-Allow-Origin': '*'}
at = lambda name, lat, lon: {'kind': 'water', 'id': name, 'name': name, 'sub': '', 'lat': lat, 'lon': lon}
RIVER, BAY, FAR = at('East River', 40.745, -73.965), at('Fort Pond Bay', 41.05, -71.96), at('Off Shinnecock', 40.8, -72.45); UPPER = at('Upper Bay', 40.68, -74.025); OPEN = at('Open ocean', 40.2, -72.6)
def model(lat, lon, values=True):
    async def add(pg):
        t0 = int(F.H0.timestamp()) // 86400 * 86400
        async def h(r): await r.fulfill(status=200, content_type='application/json', headers=H, body=json.dumps({'latitude': lat, 'longitude': lon, 'hourly': {'time': [t0 + 3600 * i for i in range(192)], **{k: [0.4 if values else None] * 192 for k in ('wave_height', 'wave_period', 'wave_direction')}}}))
        await pg.route('https://marine-api.open-meteo.com/**', h)
    return add
def flat(add):  # and NWS has no wave cell anywhere
    async def both(pg):
        await add(pg)
        async def h(r):
            if '/gridpoints/' not in r.request.url or 'hourly' in r.request.url: return await r.fallback()
            x, y = map(int, re.search(r'/OKX/(\d+),(\d+)', r.request.url).groups()); await r.fulfill(status=200, content_type='application/json', body=json.dumps(F.grid(x, y, False)), headers=H)
        await pg.route('https://api.weather.gov/**', h)
    return both
async def nws_off(pg):
    await model(40.583, -74.0, False)(pg)
    async def h(r): await (r.abort() if '/gridpoints/' in r.request.url and 'hourly' not in r.request.url else r.fallback())
    await pg.route('https://api.weather.gov/**', h)
async def tide_off(pg):
    async def h(r): await (r.abort() if 'product=predictions' in r.request.url else r.fallback())
    await pg.route('https://api.tidesandcurrents.noaa.gov/**', h)
def zone(z):  # the marine zone NWS names for the water, or none
    async def add(pg):
        async def h(r):
            u = r.request.url
            if '/zones?type=coastal' in u: body = {'features': [{'properties': z}] if z else []}
            elif z and f"/zones/forecast/{z['id']}" in u: body = {'properties': {'updated': F.iso(F.H0), 'periods': [{'name': 'Today', 'detailedForecast': 'N winds 10 kt. Seas 2 ft.'}]}}
            else: return await r.fallback()
            await r.fulfill(status=200, content_type='application/json', body=json.dumps(body), headers=H)
        await pg.route('https://api.weather.gov/**', h)
    return add
async def forecast_off(pg):
    async def h(r): await (r.abort() if '/zones/forecast/' in r.request.url else r.fallback())
    await pg.route('https://api.weather.gov/**', h)
SOUND = {'id': 'ANZ332', 'name': 'Long Island Sound East of the Mouth of the Connecticut River'}
def late(ms):  # the forecast comes after the page was opened
    async def add(pg):
        await zone(SOUND)(pg)
        async def h(r):
            if '/zones/forecast/' in r.request.url: await asyncio.sleep(ms / 1000)
            await r.fallback()
        await pg.route('https://api.weather.gov/**', h)
    return add
NONE, TIDE = r'No local wave forecast available ', r'No local tide prediction available '
CASES = [  # what, how, where (a point, or a station's id), what is read, what must and must not be there
    ('waves: too far away on the same water', flat(model(40.583, -74.0)), RIVER, '#g-swell', NONE + r'The nearest forecast is too far away to show\.', r'other water|Refresh|loaded'),
    ('waves: near, but the cell is about other water', flat(model(40.670, -73.985)), UPPER, '#g-swell', NONE + r"The nearest forecast is for other water, so it isn't shown\.", r'too far|Refresh|loaded'),
    ('waves: too far away, where the wave model has nothing either', flat(model(40.75, -73.97, False)), RIVER, '#g-swell', NONE + r'The nearest forecast is too far away to show\.', r'other water|Refresh|loaded'),
    ("waves: NWS didn't answer, never as none", nws_off, RIVER, '#g-swell', r"Wave forecast could not be loaded NWS didn't answer\. There may be a forecast that we can't show\. Refresh", r'No local'),
    ('tide: too far away on the same water', None, at('Throgs Neck', 40.80, -73.80), '#p-tide', TIDE + r'The nearest station is too far away to show\.', r'other water|Refresh|loaded'),
    ('tide: too far away, off Shinnecock', None, FAR, '#p-tide', TIDE + r'The nearest station is too far away to show\.', r'other water|Refresh|loaded'),
    ("tide: NOAA didn't answer, never as none", tide_off, None, '#p-tide', r"NOAA tides unavailable Refresh or check back soon\. Refresh", r'No local|No tide'),
    ('measured wind: no station within 15 nautical miles', None, OPEN, '.wline', r'^Forecast .* No measured wind nearby$', r'unavailable'),
    ('measured wind: stations near, and every one silent', None, RIVER, '.wline', r'^Forecast .* Measured wind unavailable$', r'nearby'),
    ("a speed between NOAA's times says so", None, 'SUB0001', '#p-current', r"Now \d\.\d kt · modeled between NOAA's times", r'NOAA publishes only'),
    ('a main station, with NOAA\'s own speeds, does not', None, 'NYH1920', '#p-current', r'Next slack', r'modeled'),
    ('marine forecast: the zone of the water itself', zone(SOUND), BAY, '#screen', r'Marine forecast · Long Island Sound East of the Mouth of the Connecticut River \(ANZ332\) Today N winds', r'New York Harbor \(ANZ338\)'),
    ('marine forecast: the nearest zone by water, up to 5 miles, with its distance', zone(None), at('Pier 84', 40.7638, -74.0004), '#screen', r"Marine forecast · New York Harbor \(ANZ338\) NWS has no marine zone for the water at Pier 84\. This is the nearest, 3\.9 miles away by water\.", r'No local'),
    ('marine forecast: farther than that, none', zone(None), at('Dyckman Street', 40.8697, -73.9322), '#screen', r'Marine forecast No local marine forecast available The nearest forecast is too far away to show\.', r'Marine forecast ·'),
    ('marine forecast: water that leads to no zone', zone(None), at('The Reservoir', 40.7857, -73.9625), '#screen', r'No local marine forecast available NWS has no marine forecast for this water\.', r'Marine forecast ·|too far'),
    ('marine forecast: could not be asked for, never as none', forecast_off, BAY, '#screen', r"Marine forecast could not be loaded NWS didn't answer\. There may be a forecast that we can't show\.", r'No local|Marine forecast ·'),
    ('marine forecast: shows on the open page when it comes late', late(9000), BAY, '#screen', r'Marine forecast · Long Island Sound East', r'No local|could not'),
    ('waves on a river: never those of a marine zone it is not in', zone(None), at('Pier 84', 40.7638, -74.0004), '#g-swell', r'No local wave forecast available', r'NWS marine forecast'),
]
async def case(b, c, bad):
    name, add, where, q, must, never = c; ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await F.install(pg)
    if add: await add(pg)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(1500)
    await pg.evaluate("w=>{const M=window.__mwt,s=typeof w==='string'&&M.S.cst.find(x=>x.id===w);M.set({...(s?{focus:{kind:'station',id:s.id,name:s.name,sub:'',lat:s.lat,lon:s.lon}}:w?{focus:w}:{}),sheet:'expanded'})}", where); t = ''
    if q == '#screen': await pg.wait_for_timeout(2500); await pg.click('#m-notices')
    for _ in range(24):
        await pg.wait_for_timeout(700); t = await pg.evaluate(TXT, q)
        if re.search(must, t): break
    good = bool(re.search(must, t)) and not re.search(never, t) and not errs
    if good and 'answer' in name:  # a tap answers at once, and says when it did not help
        await pg.click(q + ' [data-again]'); await pg.wait_for_timeout(80); busy = await pg.locator(q + ' [aria-busy=true]').count() == 1
        for _ in range(24):
            await pg.wait_for_timeout(700); t = await pg.evaluate(TXT, q)
            if "Couldn't refresh" in t: break
        good = busy and "Couldn't refresh" in t and not re.search(never, t)
    if good and 'says so' in name:
        await pg.click('#cur-tip-b'); await pg.wait_for_timeout(200); a = await pg.evaluate(TXT, q); await pg.click('#cur-tip-b'); await pg.wait_for_timeout(200); t = a + ' // ' + await pg.evaluate(TXT, q)
        good = "Modeled speed NOAA publishes only Slack, Max Flood and Max Ebb here." in a and 'publishes only' not in t.split(' // ')[1]
    print('PASS' if good else 'FAIL', name, '' if good else f'[{t[:250]} ... {t[-500:]}] {errs}', flush=True); bad.extend([] if good else [name]); await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); gate = asyncio.Semaphore(3)
        async def one(c):
            async with gate: await case(b, c, bad)
        await asyncio.gather(*[one(c) for c in CASES]); await b.close()
    print(len(CASES) - len(bad), 'of', len(CASES), 'passed'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
