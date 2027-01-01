"""The line under the Wind chart says when the wind was measured, in few words (owner, Jan 1, 2027): "Measured 3:48 PM · 12.4 mi away, on land".
A reading shows its time, so one from 100 minutes ago can be told from one from 20. No station name and no sentence on that line: the station is named
under Data, Sources & Glossary. Made-up answers. Usage: python3 tests/measured_line_test.py"""
import asyncio, datetime as dt, json, re, sys, zoneinfo
import fixtures as F
from playwright.async_api import async_playwright
H = {'Access-Control-Allow-Origin': '*'}
RIVER = {'kind': 'water', 'id': 'East River', 'name': 'East River', 'sub': '', 'lat': 40.745, 'lon': -73.965}
NY = zoneinfo.ZoneInfo('America/New_York')
def label(minutes):  # the time as the app writes it, such as "3:48 PM"
    t = (F.NOW - dt.timedelta(minutes=minutes)).astimezone(NY); return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"
def water(minutes):  # a NOAA station on the water reports wind every 6 minutes, the last one so many minutes ago
    async def add(pg):
        async def h(r):
            if 'product=wind' not in r.request.url or 'range=24' not in r.request.url: return await r.fallback()
            last = F.NOW - dt.timedelta(minutes=minutes)
            rows = [{'t': F.fmt(last - dt.timedelta(minutes=6 * i)), 's': '11.5', 'd': '250.0', 'dr': 'WSW', 'g': '16.2'} for i in range(30)][::-1]
            await r.fulfill(status=200, content_type='application/json', headers=H, body=json.dumps({'data': rows}))
        await pg.route('https://api.tidesandcurrents.noaa.gov/**', h)
    return add
LINE = "()=>{const e=document.querySelector('#g-weather .wline');return e?e.innerText.replace(/[ \\u00a0\\u202f]+/g,' ').split('\\n').map(s=>s.trim()).filter(Boolean):[]}"
SRC = "()=>[...document.querySelectorAll('#exp .srcacc li')].map(e=>e.textContent.replace(/\\s+/g,' ')).filter(s=>s.startsWith('Wind before now'))"
CASES = [  # what, the answers, minutes since the reading, on land or not, the station that Data, Sources & Glossary must name
    ('an airport that reported 20 minutes ago', {'obs': {'KLGA': (20, 0.0)}}, 20, True, 'LaGuardia Airport'),
    ('an airport that reported 100 minutes ago shows that time', {'obs': {'KLGA': (100, 0.0)}}, 100, True, 'LaGuardia Airport'),
    ('a station on the water, with no "on land"', {'add': water(14)}, 14, False, None),
]
async def case(b, c, bad):
    name, how, minutes, land, station = c; ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await F.install(pg, obs=how.get('obs'))
    if how.get('add'): await how['add'](pg)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(1500)
    await pg.evaluate("w=>window.__mwt.set({focus:w,sheet:'expanded',atmoTab:'wind',day:0})", RIVER); lines = []
    want = re.compile(r'^Measured ' + re.escape(label(minutes)) + r' · (under )?\d+\.\d (mi|nmi|km) away' + (', on land' if land else '') + '$')
    for _ in range(40):
        await pg.wait_for_timeout(700); lines = await pg.evaluate(LINE)
        if any(want.search(s) for s in lines): break
    last = next((s for s in lines if s.startswith('Measured')), ''); src = ' '.join(await pg.evaluate(SRC))
    good = bool(want.search(last)) and 'Airport' not in last and 'stronger' not in last and not last.endswith('.') and not errs
    named = 'last reading ' + label(minutes) in re.sub(r'[\u00a0\u202f]', ' ', src) and (station is None or station in src)
    print('PASS' if good else 'FAIL', 'wind line:', name, '' if good else f'[{lines}] wanted {want.pattern} {errs}', flush=True)
    print('PASS' if named else 'FAIL', 'sources still name the station and its last reading:', name, '' if named else f'[{src[:300]}]', flush=True)
    bad.extend(([] if good else [name]) + ([] if named else [name + ' (sources)'])); await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for c in CASES: await case(b, c, bad)
        await b.close()
    print(f'\n{len(CASES) * 2 - len(bad)} of {len(CASES) * 2} passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
