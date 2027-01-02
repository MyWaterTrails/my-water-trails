"""On the page: a measured hour of the Wind chart shows only what was measured, and the small Weather tile has a moon after sunset, as the full sheet
has (Jan 1, 2027). Made-up answers at a fixed time, 5:40 PM on January 2, an hour after sunset, when NWS's own flag still says day.
Usage: python3 tests/wind_measured_page_test.py"""
import os
os.environ['MWT_TEST_NOW'] = '2027-01-02T22:40:00Z'
import asyncio, datetime as dt, json, re, sys
import fixtures as F
from playwright.async_api import async_playwright
H = {'Access-Control-Allow-Origin': '*'}
RIVER = {'kind': 'water', 'id': 'East River', 'name': 'East River', 'sub': '', 'lat': 40.745, 'lon': -73.965}
MIDNIGHT = dt.datetime(2027, 1, 2, 5, tzinfo=dt.timezone.utc)
# LaGuardia's reports by hour: knots, degrees, gust. Hour 6 has none. 1 is calm, 2 has no gust, 4 is variable
REPORTS = {h: (8, 200, 18) for h in range(18)} | {1: (0, 0, None), 2: (8, 200, None), 4: (3, None, None)}; del REPORTS[6]
bad = []
def check(name, ok, got=''):
    print('PASS' if ok else 'FAIL', name, '' if ok else f'[{got}]', flush=True); ok or bad.append(name)
async def answers(pg):
    async def obs(r):
        if '/KLGA/' not in r.request.url: return await r.fulfill(status=404, headers=H, body='{}')
        v = lambda x: {'value': None if x is None else x / 0.539957}
        rows = [{'properties': {'timestamp': F.iso(MIDNIGHT + dt.timedelta(hours=h, minutes=31)), 'textDescription': 'Clear', 'temperature': {'value': 5}, 'windSpeed': v(k), 'windDirection': {'value': d}, 'windGust': v(g)}} for h, (k, d, g) in REPORTS.items()][::-1]
        await r.fulfill(status=200, content_type='application/geo+json', headers=H, body=json.dumps({'features': rows}))
    async def text(r):
        b = F.hourly()
        for p in b['properties']['periods']: p['shortForecast'] = 'Clear'
        await r.fulfill(status=200, content_type='application/geo+json', headers=H, body=json.dumps(b))
    await pg.route(re.compile(r'https://api\.weather\.gov/stations/K\w+/observations.*'), obs)
    await pg.route(re.compile(r'https://api\.weather\.gov/gridpoints/.*/forecast/hourly.*'), text)
HEAD = "()=>{const e=document.querySelector('#g-weather .readout.touch');return e?[...e.children].map(c=>c.textContent.replace(/\\s+/g,' ').trim()).join('|'):''}"
LINES = """()=>{const s=document.querySelector('#ch-wind svg.chart'),box=(p)=>{const b=p.getBBox();return [b.x,b.x+b.width]},by=(c)=>[...s.querySelectorAll('path')].filter(p=>p.getAttribute('stroke')===c&&p.getAttribute('fill')==='none');
  return {wind:by('var(--line)').map(box),gusts:by('var(--gust)').map(box),arrows:by('var(--muted)').map(p=>+/translate\\(([\\d.]+)/.exec(p.getAttribute('transform'))[1])}}"""
ICON = "(q)=>{const e=document.querySelector(q);return e?e.innerHTML:''}"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await F.install(pg, obs={}); await answers(pg)
        await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(1500)
        await pg.evaluate("w=>window.__mwt.set({focus:w,sheet:'partial',day:0,t:null})", RIVER)
        TILE = '#readings [data-go=weather] .lb svg'
        for _ in range(40):
            await pg.wait_for_timeout(500)
            if await pg.evaluate(ICON, TILE): break
        night = await pg.evaluate(ICON, TILE)
        await pg.evaluate("window.__mwt.set({t:Date.now()+19*3600e3})"); await pg.wait_for_timeout(500); day = await pg.evaluate(ICON, TILE)
        check('Weather tile: an hour after sunset its icon is not the one of midday', night and day and night != day, [night[:80], day[:80]])
        late = []
        for at in ('2027-01-03T21:30:00Z', '2027-01-03T21:45:00Z'): await pg.evaluate("t=>window.__mwt.set({t:Date.parse(t)})", at); await pg.wait_for_timeout(500); late.append(await pg.evaluate(ICON, TILE))
        check('Weather tile follows the slider: sun at 4:30 PM tomorrow, moon at 4:45, with sunset at 4:41', late == [day, night], [x[:80] for x in late])
        await pg.evaluate("window.__mwt.set({t:null,sheet:'expanded',atmoTab:'weather'})"); await pg.wait_for_timeout(1200)
        sheet = await pg.evaluate(ICON, '#g-weather .readout .kv svg')
        check('Weather tile: the same icon as the full sheet', bool(sheet) and sheet == night, [sheet[:80], night[:80]])
        want = [7 <= h <= 16 for h in range(25)]; kind = lambda xs: [True if x == day else False if x == night else None for x in xs]
        for name, how, q in (('hourly strip', "{day:1,weatherView:'charts'}", '#g-weather .hstrip > div > svg'), ('List', "{day:1,weatherView:'list'}", '#g-weather .across tbody tr:first-child td svg')):
            await pg.evaluate(f'window.__mwt.set({how})'); await pg.wait_for_timeout(900); got = kind(await pg.evaluate("q=>[...document.querySelectorAll(q)].map(e=>e.innerHTML)", q))
            check(f'{name}, tomorrow: sun from 7 AM to 4 PM, moon at every other hour', got == want, got)
        await pg.evaluate("window.__mwt.set({day:0,weatherView:'charts',atmoTab:'wind'})")
        for _ in range(40):
            await pg.wait_for_timeout(500)
            if 'Measured' in await pg.evaluate("()=>(document.querySelector('#g-weather .wline')||{}).innerText||''"): break
        title = "()=>{const e=document.querySelector('#g-weather .wxhead');return [e.querySelector('.ks').textContent.replace(/\\s+/g,' ').trim(),e.offsetHeight]}"
        rest = await pg.evaluate(title); check('the day title has its gusts line', bool(re.fullmatch(r'Gusts up to \d+ kt at \d+ [AP]M', rest[0])), rest)
        L = await pg.evaluate(LINES); x = lambda h: 28 + h / 24 * 306
        check('one wind line, from midnight to midnight', len(L['wind']) == 1 and abs(L['wind'][0][0] - x(0)) < 1 and abs(L['wind'][0][1] - x(24)) < 1, L['wind'])
        check('gusts in three pieces: a gap at the calm hour and the hour without a gust, and one at the variable hour', [[round((v - 28) / 306 * 24) for v in g] for g in L['gusts']] == [[0, 1], [3, 4], [5, 24]], L['gusts'])
        check('no arrow at the calm hour or the variable one, and an arrow at every other third hour', [round((a - 28) / 306 * 24) for a in L['arrows']] == [7, 10, 13, 16, 19, 22], L['arrows'])
        await pg.focus('#ch-wind svg.chart'); got = []; tall = []
        for k in ['Home'] + ['ArrowRight'] * 23: await pg.keyboard.press(k); await pg.wait_for_timeout(60); got.append(await pg.evaluate(HEAD)); tall.append((await pg.evaluate(title))[1])
        check('12 AM, measured with a gust', got[0] == '12 AM|8 kt SSW 200°|Gusts 18 kt · Measured', got[0])
        check('1 AM, calm: no direction and no gust', got[1] == '1 AM|0 kt|Calm · Measured', got[1])
        check('2 AM, no gust reported: only Measured', got[2] == '2 AM|8 kt SSW 200°|Measured', got[2])
        check('4 AM, variable: no direction', got[4] == '4 AM|3 kt|Measured', got[4])
        check('6 AM, no reading: the forecast, and it says so', bool(re.fullmatch(r'6 AM\|\d+ kt [NSEW]{1,3} \d{3}°\|Gusts \d+ kt · Forecast', got[6])), got[6])
        check('6 PM, after the last reading: Forecast', got[18].startswith('6 PM|') and got[18].endswith('Forecast'), got[18])
        hour = [(re.search(r'Gusts (\d+) kt', x), x.split('|')[0]) for x in got]; top = max(int(m[1]) for m, _ in hour if m); first = next(h for m, h in hour if m and int(m[1]) == top)
        check('the title gives the strongest gust of the 24 hours, and the first hour that has it', len(set(h for _, h in hour)) == 24 and rest[0] == f'Gusts up to {top} kt at {first}', [rest[0], top, first, got])
        check('the title is as high at every hour as at rest, so nothing jumps', set(tall) == {rest[1]}, [rest[1], tall])
        ONE = "()=>{const e=document.querySelector('#g-weather .wxhead .ks'),lines=()=>{const r=document.createRange();r.selectNodeContents(e);return new Set([...r.getClientRects()].map(b=>Math.round(b.top))).size};const a=[e.textContent.replace(/\\s+/g,' ').trim(),lines()];e.textContent='Gusts up to 100 mph at 12 PM';return [...a,lines(),e.scrollWidth<=e.clientWidth]}"
        for day in (0, 1, 4):
            for w in (320, 360, 393):
                await pg.set_viewport_size({'width': w, 'height': 852}); await pg.evaluate(f"window.__mwt.set({{day:{(day + 1) % 5}}})"); await pg.wait_for_function("!document.querySelector('#g-weather .readout.touch')", timeout=5000); await pg.wait_for_timeout(200); await pg.evaluate(f"window.__mwt.set({{day:{day}}})"); await pg.wait_for_timeout(500); one = await pg.evaluate(ONE)
                check(f'{w} px wide, day {day}: the gusts line has its hour and stays on one line, the longest one too', bool(re.fullmatch(r'Gusts up to \d+ kt at \d+ [AP]M|No gusts forecast', one[0])) and one[1:] == [1, 1, True], one)
        # every direction has its degrees, and the title of an hour stays on one line with a two-digit wind, on a narrow phone, in both units
        HOUR = "()=>{const e=document.querySelector('#g-weather .readout.touch .kv'),s=document.querySelector('#ch-wind svg.chart');return e?[e.textContent.replace(/\\s+/g,' ').trim(),e.offsetHeight,e.scrollWidth<=e.clientWidth&&e.querySelector('small').getClientRects().length===1,s.getAttribute('aria-valuetext')||'']:['',0,false,'']}"
        BARE = re.compile(r'\b[NESW]{1,3}\b(?! \d{3}°)'); await pg.set_viewport_size({'width': 360, 'height': 780})
        for unit in ('kt', 'mph'):
            await pg.evaluate("u=>localStorage.setItem('mwt14-u-wind',JSON.stringify(u))", unit); await pg.reload(); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(1500)
            await pg.evaluate("w=>window.__mwt.set({focus:w,sheet:'expanded',atmoTab:'wind',weatherView:'charts',day:0,t:null})", RIVER); seen = []
            for _ in range(40):
                await pg.wait_for_timeout(500)
                if 'Measured' in await pg.evaluate("()=>(document.querySelector('#g-weather .wline')||{}).innerText||''"): break
            for day in (0, 1, 2):
                await pg.evaluate(f'window.__mwt.set({{day:{day}}})'); await pg.wait_for_timeout(700); await pg.focus('#ch-wind svg.chart')
                for k in ['Home'] + ['ArrowRight'] * 23: await pg.keyboard.press(k); await pg.wait_for_timeout(40); seen.append(await pg.evaluate(HOUR))
            bare = [x for x in seen if BARE.search(x[0]) or BARE.search(x[3])]; two = [x for x in seen if re.fullmatch(rf'\d\d {unit} [NSEW]{{2,3}} \d{{3}}°', x[0])]
            check(f'{unit}: no direction without its degrees, in the title or for a screen reader, in the 72 hours of three days', len(seen) == 72 and not bare and sum(bool(re.fullmatch(rf'\d+ {unit} [NSEW]{{1,3}} \d{{3}}°', x[0])) for x in seen) >= 60 and any('°' in x[3] for x in seen), bare[:3] or seen[:3])
            check(f'{unit}, 360 px wide: a two-digit wind with its direction and degrees stays on one line', bool(two) and all(x[2] for x in seen) and len({x[1] for x in seen}) == 1, [two[:2], sorted({x[1] for x in seen}), [x for x in seen if not x[2]][:2]])
        check('no errors on the page', not errs, errs); await b.close()
    print(f'\n{len(bad)} failed'); sys.exit(1 if bad else 0)
asyncio.run(main())
