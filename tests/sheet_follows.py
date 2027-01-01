"""The sheet is always about the water on the map: up the Hudson, by a tap, on a slow connection and with no water on screen. Live street map,
NOAA and NWS. On Dec 28 the sheet kept Dyckman Street's readings while the map showed Alpine: the street map files that stretch as a lake."""
import asyncio, sys
sys.path.insert(0, 'tests')
from live import open_app, serve_chart
from playwright.async_api import async_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else 'standard'
STOPS = [('Dyckman Street', -73.9400, 40.8700), ('Spuyten Duyvil', -73.9290, 40.8850), ('Riverdale', -73.9185, 40.9040), ('Yonkers', -73.9095, 40.9350), ('Alpine', -73.9070, 40.9500), ('north of Alpine', -73.9000, 40.9700), ('where the lake ends', -73.8970, 40.9850), ('Hastings', -73.8940, 40.9950), ('Tappan Zee', -73.8850, 41.0650)]
TAPS = [('the Hudson at Alpine', -73.9123, 40.9452, 'Hudson River'), ('the Hudson off Midtown', -74.0085, 40.7660, 'Hudson River'), ('the East River off Midtown', -73.9640, 40.7480, 'East River'), ('the Harlem River', -73.9330, 40.8230, 'Harlem River')]
NAMED = {'Tappan Zee': 'Tappan Zee'} # NOAA's charts give this wide part of the river its own name (tests/water_names.py)
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:400,essential:true},{originalEvent:{}})})"
NOW = "()=>{const S=window.__mwt.S,p=S.focus||S.view||S.ref,t=(q)=>document.querySelector(q).textContent;return {name:t('#loc-name'),sub:window.__mwt.line(),kind:p.kind,at:[p.lat,p.lon],unseen:!!S.unseen,current:t('#readings [data-go=current]')}}"
bad = []
def ok(what, good, more=''): print('ok  ' if good else 'BAD ', what, '|', more); bad.append(what) if not good else None
def about(s, lat, lon, by=.006): return abs(s['at'][0] - lat) < by and abs(s['at'][1] - lon) < by * 1.4
async def until(pg, good, s=12):
    for _ in range(int(s * 4)):
        n = await pg.evaluate(NOW)
        if good(n): await pg.wait_for_timeout(200); return await pg.evaluate(NOW)  # the words are drawn a moment after the app has the place
        await pg.wait_for_timeout(250)
    return n
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def fresh():
            ctx = await b.new_context(viewport={'width': 402, 'height': 720}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
            if BASE == 'chart': await serve_chart(pg)
            await open_app(pg, 9000); await pg.evaluate("(b)=>window.__mwt.set({sheet:'partial',base:b})", BASE); await pg.wait_for_timeout(4000)
            ok(f'the map is drawn as {BASE}', await pg.evaluate("window.__mwt.S.base") == BASE and (BASE != 'chart' or await pg.evaluate("window.__mwt.chartStatus()") == 'ok')); return pg
        pg = await fresh()
        for z in (13.6, 16):
            for name, lon, lat in STOPS if z < 14 else STOPS[2:6]:
                await pg.evaluate(MOVE, [[lon, lat], z]); s = await until(pg, lambda n: about(n, lat, lon)); ok(f'{name}, zoom {z}: the sheet moves there', about(s, lat, lon) and not s['unseen'], f"{s['name']} · {s['sub']}")
                want = NAMED.get(name, 'Hudson River'); ok(f'{name}, zoom {z}: it is called {want}', s['name'] == want, s['name'])
                if lat > 40.89: ok(f'{name}, zoom {z}: nothing is left of Dyckman Street', 'Dyckman' not in s['sub'] and 'N,' in s['sub'], s['sub'])
        await pg.evaluate(MOVE, [[-73.9170, 40.9452], 16.4]); s = await until(pg, lambda n: about(n, 40.9452, -73.917)); ok('close to the Alpine shore too, where the map has no line for the river', about(s, 40.9452, -73.917) and s['name'] == 'Hudson River', f"{s['name']} · {s['sub']}")
        # by hand, with quick drags from Dyckman Street
        await pg.evaluate(MOVE, [[-73.94, 40.87], 14.2]); await until(pg, lambda n: about(n, 40.87, -73.94))
        for _ in range(9):
            await pg.mouse.move(200, 90); await pg.mouse.down()
            for j in range(8): await pg.mouse.move(200 - 6 * j, 90 + 28 * j); await pg.wait_for_timeout(16)
            await pg.mouse.up(); await pg.wait_for_timeout(300)
        await pg.wait_for_timeout(1500); c = await pg.evaluate("()=>{const c=window.__mwt.getMap().getCenter();return [c.lat,c.lng]}"); s = await until(pg, lambda n: about(n, *c, .01)); ok('after quick drags the sheet is about the water shown', c[0] > 40.89 and about(s, *c, .01), f"map {c}, sheet {s['at']} {s['sub']}")
        # no river or bay on screen
        await pg.evaluate(MOVE, [[-73.9628, 40.7853], 15.6]); await pg.wait_for_timeout(5000); s = await pg.evaluate(NOW); print(s); ok('with only a park lake on screen, the sheet says that its place is not in view', s['unseen'] and s['sub'].startswith('Not in view'), s['name'] + ' · ' + s['sub'])
        await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1500); ok('the full sheet says so too', (await pg.evaluate("document.querySelector('#x-sub').textContent")).startswith('Not in view'))
        await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1500); await pg.evaluate(MOVE, [[-74.013, 40.757], 13.6]); s = await until(pg, lambda n: about(n, 40.757, -74.013)); ok('and stops once water is on screen', not s['unseen'] and 'Not in view' not in s['sub'], s['name'] + ' · ' + s['sub'])
        await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(3000); s = await pg.evaluate(NOW); ok('opening the full sheet over its own place changes nothing', not s['unseen'], s['sub']); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1200)
        # a tap gives the same river name
        for where, lon, lat, want in TAPS:
            await pg.evaluate(MOVE, [[lon, lat], 14.4]); await pg.wait_for_timeout(3500); x, y = await pg.evaluate("([lo,la])=>{const q=window.__mwt.getMap().project([lo,la]);for(const [dx,dy] of [[0,0],[14,0],[-14,0],[0,18],[0,-18],[22,22]]){const e=document.elementFromPoint(q.x+dx,q.y+dy);if(e&&e.tagName==='CANVAS')return [q.x+dx,q.y+dy]}return [q.x,q.y]}", [lon, lat])
            await pg.touchscreen.tap(x, y); await pg.wait_for_timeout(1200); s = await pg.evaluate(NOW); ok(f'a tap on {where} is named', s['kind'] == 'water' and (s['name'].startswith(want) or s['name'].startswith('Off ')) and '° N' in s['sub'], f"{s['name']} · {s['sub']}"); await pg.evaluate("window.__mwt.set({focus:null})")
        await pg.context.close()
        # a slow street map: 12 seconds for each new piece
        pg = await fresh()
        async def late(r): await asyncio.sleep(12); await r.continue_()
        await pg.evaluate(MOVE, [[-73.94, 40.87], 13.6]); s = await until(pg, lambda n: about(n, 40.87, -73.94)); ok('on the Hudson at Dyckman Street', about(s, 40.87, -73.94), s['sub'])
        await pg.route('**/*.pbf', late); await pg.evaluate(MOVE, [[-73.8850, 41.0650], 13.6]); await pg.wait_for_timeout(2600); s = await pg.evaluate(NOW); ok('while the street map is still to come, the old readings are marked', about(s, 41.065, -73.885) or s['sub'].startswith('Not in view'), s['name'] + ' · ' + s['sub'])
        s = await until(pg, lambda n: about(n, 41.065, -73.885), 45); ok('and the sheet moves once it is there, with no new touch', about(s, 41.065, -73.885) and not s['unseen'], s['name'] + ' · ' + s['sub'])
        await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
