"""How many current station arrows does the map show on each day in the date row, and how many could it show? (MWT-042)
Opens the built app with the live NOAA service, taps each date button, and counts the station arrows hour by hour. Beside it
stands what NOAA publishes for the same stations and hours, from a separate request. A measurement: it changes nothing in the app
and fails only when it could not measure.
Usage: python3 tests/day_arrows.py [path to index.html]   (needs network)"""
import asyncio, datetime as dt, json, pathlib, sys, time, urllib.parse, urllib.request
from playwright.async_api import async_playwright

PAGE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'index.html').resolve().as_uri() + '#explore'
OUT = pathlib.Path('tests/out/days'); OUT.mkdir(parents=True, exist_ok=True)
API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'
SETTLED = "(()=>{const m=window.__mwt&&window.__mwt.getMap();return !!m && m.loaded() && m.areTilesLoaded()})()"
LOADED = "()=>(window.__mwt.S.cst||[]).filter(s=>window.__mwt.S.cev[s.id]).map(s=>({id:s.id,bin:s.bin,type:s.type,name:s.name,series:(window.__mwt.S.cser[s.id]||[]).length?[window.__mwt.S.cser[s.id][0].t,window.__mwt.S.cser[s.id].at(-1).t]:null,events:window.__mwt.S.cev[s.id].length?[window.__mwt.S.cev[s.id][0].t,window.__mwt.S.cev[s.id].at(-1).t]:null}))"
COUNT = "()=>({st:document.querySelectorAll('.mk.cur:not(.model)').length,model:document.querySelectorAll('.mk.cur.model:not(.still)').length})"
SET = "([day,t])=>{window.__mwt.set({day,t,exact:false})}"
iso = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime('%b %d %H:%M') if t else None

def events(s):
    """Times and kinds of every Slack and Max NOAA publishes for a station, from yesterday, for 8 days."""
    q = {'product': 'currents_predictions', 'station': s['id'], 'begin_date': (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime('%Y%m%d'), 'range': '192', 'interval': 'MAX_SLACK', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
    if s['bin'] is not None: q['bin'] = s['bin']
    for k in range(3):
        try:
            cp = (json.load(urllib.request.urlopen(API + urllib.parse.urlencode(q), timeout=40)).get('current_predictions') or {}).get('cp') or []
            return sorted((int(dt.datetime.fromisoformat(e['Time'].replace(' ', 'T') + '+00:00').timestamp() * 1000), e['Type'].lower()) for e in cp)
        except Exception: time.sleep(3)
    return None

def published(s, ev, t):
    """True where NOAA gives a speed at t: its main stations have one every 6 minutes, the others between a Slack and a Max."""
    a = [e for e in ev if e[0] <= t]; b = [e for e in ev if e[0] > t]
    if not a or not b: return False
    return s['type'] == 'H' or ((a[-1][1] == 'slack') != (b[0][1] == 'slack') and b[0][0] - a[-1][0] <= 9 * 3600000)

async def main():
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def page():
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            for _ in range(3):  # the map library comes from a public host and now and then does not arrive
                await pg.goto(PAGE); await pg.wait_for_timeout(12000)
                if await pg.evaluate("!!(window.__mwt&&window.__mwt.getMap())"): return pg
            sys.exit('the map did not load')
        async def jump(pg, c, z, ms):
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z})", [c, z])
            try: await pg.wait_for_function(SETTLED, timeout=15000)
            except Exception: pass
            await pg.wait_for_timeout(ms)
        async def tap(pg, d):  # the date button itself, then back to the map
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1200)
            await pg.locator(f'[data-day="{d}"]').first.click(); await pg.wait_for_timeout(500)
            await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(10000)

        pg = await page(); await pg.evaluate("window.__mwt.set({sheet:'map'})")
        for k in range(8): await jump(pg, [-74.03 + (k % 4) * 0.03, 40.66 + (k // 4) * 0.1], 10, 6000)
        await jump(pg, [-73.99, 40.70], 10.6, 5000)
        st = await pg.evaluate(LOADED); ev = {s['id']: events(s) for s in st}; lost = [s['name'] for s in st if ev[s['id']] is None]
        mdl = await pg.evaluate("()=>{const m=window.__mwt.S.model;return m?[m.tt[0],m.tt.at(-1)]:null}")
        print(f"STATIONS loaded today: {len(st)}, {sum(s['type'] == 'H' for s in st)} main; NOAA could not be asked about {len(lost)}")
        print('HARBOR MODEL covers (UTC):', mdl and [iso(x) for x in mdl])
        ends = sorted({(s['type'] == 'H', iso(s['series'][1]) if s['series'] else 'no series', iso(s['events'][1]) if s['events'] else None) for s in st}, key=str); print('LOADED UNTIL (main station, 6-minute series, Slack and Max), UTC:', ends[:12])
        rows = []
        for d in range(5):
            await tap(pg, d); lab = await pg.evaluate("()=>{const M=window.__mwt;return [M.S.day,M.S.t,M.dayStart(M.S.day)]}")
            now = await pg.evaluate(COUNT); await pg.screenshot(path=str(OUT / f'day{d}.png'))
            shown = int(time.time() * 1000) if d == 0 else lab[2] + 12 * 3600000; could = sum(published(s, ev[s['id']], shown) for s in st if ev[s['id']])
            print(f"DAY {d} as it opens, {iso(shown)} UTC: {now['st']} station arrows of {could} NOAA publishes, {now['model']} model arrows in view")
            line = []
            for h in range(0, 24):
                t = lab[2] + h * 3600000 + 1800000
                if t < time.time() * 1000: continue
                await pg.evaluate(SET, [d, t]); await pg.wait_for_timeout(250); c = await pg.evaluate(COUNT); n = sum(published(s, ev[s['id']], t) for s in st if ev[s['id']]); line.append((h, c['st'], n, c['model'])); rows.append((d, h, c['st'], n, c['model']))
            print(f'DAY {d} by hour, New York time (hour:shown/published, model):', ' '.join(f'{h}:{a}/{n},{m}' for h, a, n, m in line))
        # the other way round: a place first looked at with a later day chosen, then Today again
        pg = await page(); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await jump(pg, [-74.0, 40.70], 13, 6000); first = len(await pg.evaluate(LOADED))
        await tap(pg, 3); before = {s['id'] for s in await pg.evaluate(LOADED)}
        for k in range(4): await jump(pg, [-74.03 + k * 0.03, 40.72], 10, 7000)
        later = await pg.evaluate(LOADED); c3 = await pg.evaluate(COUNT); await tap(pg, 0); c0 = await pg.evaluate(COUNT)
        could = sum(published(s, ev[s['id']], time.time() * 1000) for s in later if ev.get(s['id'])); print(f'THE OTHER WAY ROUND: {first} stations loaded today, {len(later)} after moving around on day 3: {c3["st"]} arrows on day 3; back on Today {c0["st"]} of {could} NOAA publishes')
        await b.close()
    print('page errors:', errs or 'none'); sys.exit(1 if len(st) < 30 or len(rows) < 90 else 0)

asyncio.run(main())
