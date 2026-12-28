"""The intro screen on the real map with live NOAA and NWS data: pictures at phone size, and that the made-up position of a paddler in
Midtown goes to no service at all, map tiles included. Usage: python3 tests/intro_live.py (needs network)"""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright

APP, OUT = pathlib.Path('index.html').resolve().as_uri(), pathlib.Path('tests/out/arrows')
AT = {'latitude': 40.76903, 'longitude': -73.99054, 'accuracy': 40}
bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + (f'  [{seen}]' if seen != '' else ''), flush=True)
    if not good: bad.append(name)
STATE = "()=>{const M=window.__mwt,S=M.S,m=M.getMap(),c=m.getCenter(),t=(s)=>document.querySelector(s).textContent,v=[...document.querySelectorAll('#readings .reading')].map(e=>e.innerText.replace(/\\s+/g,' ').trim());return {open:document.querySelector('#intro').open,name:t('#loc-name'),sub:t('#loc-sub'),ret:document.querySelector('#c-ret').dataset.state,at:[c.lat,c.lng],ref:[S.ref.lat,S.ref.lon],zoom:m.getZoom(),dots:document.querySelectorAll('.mk.you').length,v,arrows:document.querySelectorAll('.mk.cur:not(.off):not(.wait):not(.still)').length}}"
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:500,essential:true},{originalEvent:{}})})"

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def visit(geo):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True, **({'geolocation': geo, 'permissions': ['geolocation']} if geo else {}))
            pg = await ctx.new_page(); pg.sent = []; pg.on('request', lambda r: pg.sent.append(r.url + ' ' + (r.post_data or ''))); pg.on('pageerror', lambda e: ok(f'no page error: {e}', False))
            await pg.goto(APP + '#explore'); await pg.wait_for_selector('#intro[open]', timeout=20000); return ctx, pg
        async def ready(pg, wait=9000):
            await pg.wait_for_function("window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(wait); s = await pg.evaluate(STATE); print(s); return s
        ctx, pg = await visit(AT); await pg.wait_for_timeout(1500); await pg.screenshot(path=OUT / 'intro-1-first-visit.png')
        await pg.click('[data-a=locate]'); s = await ready(pg); await pg.screenshot(path=OUT / 'intro-2-your-location.png')
        ok('your location opens Pier 96, with your distance', not s['open'] and s['name'] == 'Pier 96 kayak dock' and s['sub'] == 'Hudson River · 0.3 mi from you' and s['ret'] == 'at', s['name'] + ' · ' + s['sub'])
        ok('its four readings came', all(any(c.isdigit() for c in x) for x in s['v']), s['v']); ok('one dot, and arrows on the river', s['dots'] == 1 and s['arrows'] > 0, s['arrows'])
        ok('the map is centred on the launch', abs(s['at'][0] - s['ref'][0]) < .0005 and abs(s['at'][1] - s['ref'][1]) < .0005)
        await pg.evaluate(MOVE, [[-73.955, 40.825], 13]); s = await ready(pg, 8000); await pg.screenshot(path=OUT / 'intro-3-moved.png')
        ok('the sheet follows the map, not you', s['ret'] == 'away' and s['name'] == 'Hudson River' and 'from you' not in s['sub'], s['name'] + ' · ' + s['sub'])
        await pg.click('#c-ret'); s = await ready(pg, 5000); ok('the arrow button returns to your launch', s['name'] == 'Pier 96 kayak dock' and s['ret'] == 'at')
        marks = ('40.769', '73.990', '73.991'); hit = [u for u in pg.sent if any(m in u for m in marks)]; hosts = sorted({u.split('/')[2] for u in pg.sent if u.startswith('http')})
        ok(f'the position is in none of the {len(pg.sent)} requests to {len(hosts)} services', not hit and len(hosts) > 4, hit[:2] or hosts); await ctx.close()
        ctx, pg = await visit(None); await pg.click('[data-a=enter]'); await pg.keyboard.type('Hud'); await pg.wait_for_timeout(400); await pg.screenshot(path=OUT / 'intro-4-search.png')
        await pg.click('[data-water]'); s = await ready(pg); await pg.screenshot(path=OUT / 'intro-5-hudson-river.png'); ok('the Hudson River opens on the Hudson, with a launch named', s['name'] == 'Hudson River' and s['sub'].startswith('Near Pier') and s['zoom'] == 12 and all(any(c.isdigit() for c in x) for x in s['v']), s['sub'])
        await pg.click('#loc-open'); await pg.keyboard.type('pier 96'); await pg.keyboard.press('Enter'); s = await ready(pg); await pg.screenshot(path=OUT / 'intro-6-place.png'); ok('and Pier 96 on Pier 96', s['name'] == 'Pier 96 kayak dock' and s['zoom'] == 13.6 and s['dots'] == 0); await ctx.close(); await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)

asyncio.run(main())
