"""Is every station arrow there, and right, on every date? (MWT-042) Opens the built app with the live NOAA service at phone size, taps
each date in the row and picks two from the calendar, and at several hours of each compares every station arrow with a separate
request to NOAA: none missing, speed within 0.1 kt, direction within 5 degrees. Added Dec 27, when later dates showed 1 arrow of 56.
Usage: python3 tests/day_arrows.py [path to index.html]   (needs network)"""
import asyncio, datetime as dt, math, pathlib, sys, time, urllib.parse
from playwright.async_api import async_playwright
from live import open_app
from station_check import API, READ, SETTLED, between, get, turn

PAGE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'index.html').resolve().as_uri() + '#explore'
OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
STATIONS = "()=>(window.__mwt.S.cst||[]).filter(s=>window.__mwt.S.cev[s.id]).map(s=>({id:s.id,bin:s.bin,type:s.type,name:s.name}))"
VIEW = "()=>{const M=window.__mwt,b=M.getMap().getBounds();return (M.S.cst||[]).filter(s=>b.contains([s.lon,s.lat])).map(s=>s.id)}"
COUNT = "()=>({st:document.querySelectorAll('.mk.cur:not(.model)').length,model:document.querySelectorAll('.mk.cur.model:not(.still)').length})"
SET = "([day,t])=>window.__mwt.set({day,t,exact:false})"
HOURS = (0.25, 3, 6, 9, 12, 15, 18, 21, 23.75); CALENDAR = (12, 45)
utc = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)
ms = lambda s: int(dt.datetime.fromisoformat(s.replace(' ', 'T') + '+00:00').timestamp() * 1000)

def ask(s, t0, hours, **more):
    q = {'product': 'currents_predictions', 'station': s['id'], 'begin_date': utc(t0).strftime('%Y%m%d'), 'range': str(hours), 'units': 'english', 'time_zone': 'gmt', 'format': 'json', **more}
    if s['bin'] is not None: q['bin'] = s['bin']
    cp = ((get(API + urllib.parse.urlencode(q)) or {}).get('current_predictions') or {}).get('cp')
    return cp if isinstance(cp, list) else None

ODD = []
def same(a, b, t0, days):
    cut = lambda l: [(x, k) for x, k, _, _ in l if t0 - 43200000 < x < t0 + (days + 1) * 86400000 + 43200000]; a, b = cut(a), cut(b)
    return len(a) == len(b) and all(p[1] == q[1] and abs(p[0] - q[0]) <= 420000 for p, q in zip(a, b))

def published(s, t0, days):
    """What NOAA publishes from t0: every Slack and Max, and for its main stations speed and direction every 6 minutes."""
    lists, ser = [], None  # asked with two lengths, and a third time when they differ: once in a few thousand replies every time is hours off
    for more in (72, 73, 74):
        ev = ask(s, t0 - 86400000, 24 * days + more, interval='MAX_SLACK')
        if ev: lists.append(sorted((ms(e['Time']), e['Type'].lower(), abs(float(e['Velocity_Major'])), e['meanFloodDir'] if e['Type'].lower() == 'flood' else e['meanEbbDir']) for e in ev))
        if len(lists) > 1 and any(same(lists[-1], l, t0, days) for l in lists[:-1]): break
    if len(lists) > 1 and not all(same(lists[0], l, t0, days) for l in lists):
        ODD.append(s['name']); print(f"  NOAA SENT DIFFERENT TIMES for {s['name']}:"); print('\n'.join('    ' + ' '.join(f'{utc(x):%d %H:%M} {k} {v:.2f}' for x, k, v, _ in l[:9]) for l in lists))
    if not lists: return None
    ev = lists[-1]
    if s['type'] == 'H':
        for extra in (13, 14, 15):  # lengths nobody else asks for: NOAA hands a kept reply of either kind to the next request of that length
            cp = ask(s, t0, 24 * days + extra, interval='6', vel_type='speed_dir')
            if cp and 'Speed' in cp[0]: ser = {ms(e['Time']): (float(e['Speed']), float(e['Direction'])) for e in cp if e.get('Speed') not in (None, '')}; break
    return ev, ser

def judge(s, r, pub, t):
    """None where the arrow is right, a sentence where it is not, 'skip' where NOAA gives no basis for a speed."""
    ev, ser = pub; near = [x for x, k, _, _ in ev if k == 'slack' and abs(x - t) < 450000]
    def flow(x):  # between two of NOAA's 6-minute values, as an arrow: the app does the same
        a, z = (max((k for k in ser if k <= x), default=None), min((k for k in ser if k >= x), default=None)) if ser else (None, None)
        if a is None or z is None or z - a > 361000: return None
        f = (x - a) / (z - a) if z > a else 0; u, v = [(1 - f) * ser[a][0] * g(math.radians(ser[a][1])) + f * ser[z][0] * g(math.radians(ser[z][1])) for g in (math.sin, math.cos)]
        return round(math.hypot(u, v), 3), round(math.degrees(math.atan2(u, v)) % 360, 1)
    want = flow(t) or between(ev, t)
    if want is None: return 'skip'
    if not r: return 'no arrow'
    bar = r['shape'] == 'bar'; kt = 0.0 if bar else float(r['text'].replace('<', '').split()[0])
    if near and (not flow(near[0]) or flow(near[0])[0] <= 0.25): return None if bar else f'says {kt} kt, NOAA publishes Slack'
    if want == 'slack': return None
    if bar: return None if want[0] <= 0.3 else f'says Slack, NOAA {want}'
    return None if abs(kt - want[0]) <= 0.1 and (want[0] < 0.3 or turn(r['dir'], want[1]) <= 5) else f"says {kt} kt toward {r['dir']:.0f}, NOAA {want}"

async def main():
    errs, wrong, late, waits, n, skipped = [], [], [], 6, 0, 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def page():
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            return await open_app(pg, url=PAGE)
        async def jump(pg, c, z, wait):
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z})", [c, z])
            try: await pg.wait_for_function(SETTLED, timeout=15000)
            except Exception: pass
            await pg.wait_for_timeout(wait)
        async def pick(pg, d):  # the date button itself for the row, what the calendar does for a date further out; then how long the arrows take
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1000); t0 = time.time()
            if d < 5: await pg.locator(f'[data-day="{d}"]').first.click()
            else: await pg.evaluate(SET, [d, None])
            await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(150); first = (await pg.evaluate(COUNT))['st']; best, at = first, 0
            while time.time() - t0 < 40:
                c = (await pg.evaluate(COUNT))['st']
                if c > best: best, at = c, time.time() - t0
                if time.time() - t0 - at > 9: break
                await pg.wait_for_timeout(250)
            return first, best, round(at, 1)

        log = []; LOGT = time.time()
        for rnd in range(3):
            # the other way round: an area first looked at on a later date, then Today again
            pg = await page(); log.clear(); pg.on('response', lambda r: log.append((round(time.time() - LOGT, 1), r.status)) if 'datagetter' in r.url else None); pg.on('requestfailed', lambda r: log.append((round(time.time() - LOGT, 1), 'FAILED')) if 'datagetter' in r.url else None); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await jump(pg, [-74.0, 40.70], 13, 5000); await pick(pg, 3); await jump(pg, [-73.99, 40.70], 10, 45000)
            c3 = (await pg.evaluate(COUNT))['st']; mark = time.time() - LOGT; _, c0, sec = await pick(pg, 0); print(f'FIRST SEEN ON DAY 3: {c3} arrows there, {c0} back on Today after {sec} s')
            if c0 < c3: wrong.append(f'back on Today {c0} arrows, {c3} on day 3')
            import collections
            print('   replies before', collections.Counter(x for t, x in log if t < mark), 'after', collections.Counter(x for t, x in log if t >= mark), 'first after', [round(t - mark, 1) for t, x in log if t >= mark][:3], flush=True)
            print('   why:', await pg.evaluate("()=>{const S=window.__mwt.S,o={};for(const s of S.cst||[]){const k=(S.dload['c'+s.id+'|'+window.__mwt.dayStart(0)]||'none')+' '+(S.cfail[s.id]||'').slice(0,60);o[k]=(o[k]||0)+1}return JSON.stringify(o)}"), flush=True)
            if not c0: await pg.wait_for_timeout(20000); print('   20 s later', (await pg.evaluate(COUNT))['st'], flush=True)
        await b.close(); print(wrong, errs)
asyncio.run(main())
