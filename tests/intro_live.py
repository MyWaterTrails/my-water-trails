"""The intro screen on the real map with live NOAA and NWS data: pictures at phone size, and that the made-up position of a paddler in
Midtown goes to no service at all, map tiles included. Usage: python3 tests/intro_live.py (needs network)"""
import time, asyncio, base64, pathlib, sys
from playwright.async_api import async_playwright

APP, OUT = pathlib.Path('index.html').resolve().as_uri(), pathlib.Path('tests/out/arrows')
AT = {'latitude': 40.76903, 'longitude': -73.99054, 'accuracy': 40}
bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + (f'  [{seen}]' if seen != '' else ''), flush=True)
    if not good: bad.append(name)
STATE = "()=>{const M=window.__mwt,S=M.S,m=M.getMap(),c=m.getCenter(),t=(s)=>document.querySelector(s).textContent,v=[...document.querySelectorAll('#readings .reading')].map(e=>e.innerText.replace(/\\s+/g,' ').trim());return {open:document.querySelector('#intro').open,name:t('#loc-name'),sub:window.__mwt.line(),ret:document.querySelector('#c-ret').dataset.state,at:[c.lat,c.lng],ref:[S.ref.lat,S.ref.lon],zoom:m.getZoom(),dots:document.querySelectorAll('.mk.you').length,v,arrows:document.querySelectorAll('.mk.cur:not(.off):not(.wait):not(.still)').length}}"
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:500,essential:true},{originalEvent:{}})})"

async def shot(pg, name, show=False):
    """A picture for the run's files. show: also a small copy in the log, as text, for a reviewer who can open only the log."""
    await pg.screenshot(path=OUT / (name + '.png'))
    if show:
        t = base64.b64encode(await pg.screenshot(type='jpeg', quality=45, scale='css')).decode()
        for i in range(0, len(t), 4000): print(f'PICTURE {name} {i // 4000:03d} {t[i:i + 4000]}')

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def visit(geo):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True, **({'geolocation': geo, 'permissions': ['geolocation']} if geo else {}))
            pg = await ctx.new_page(); pg.sent = []; pg.on('request', lambda r: pg.sent.append(r.url + ' ' + (r.post_data or ''))); pg.on('pageerror', lambda e: ok(f'no page error: {e}', False))
            await pg.goto(APP + '#explore'); await pg.wait_for_selector('#intro[open]', timeout=20000); return ctx, pg
        async def ready(pg, wait=9000):
            await pg.wait_for_function("window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(wait); t0 = time.time()
            # NWS can take a minute (the app asks up to three times, 20 seconds each): read the sheet once each reading has an answer
            try: await pg.wait_for_function("![...document.querySelectorAll('#readings')].some(e=>e.getClientRects().length&&/Loading/.test(e.innerText))", timeout=80000)
            except Exception: print('STILL LOADING after 80 s more')
            if time.time() - t0 > 1: print(f'WAITED {time.time() - t0:.0f} s more for the readings')
            s = await pg.evaluate(STATE); print(s); return s
        MARKED = "[...document.querySelectorAll('.mk.place.ref')].map(e=>e.getAttribute('aria-label'))"  # launches marked as picked
        ctx, pg = await visit(AT); await pg.wait_for_timeout(1500); await shot(pg, 'intro-1-first-visit')
        await pg.click('[data-a=locate]'); s = await ready(pg); await shot(pg, 'intro-2-your-location', True)
        home, near = s['name'], await pg.evaluate("(()=>{const S=window.__mwt.S;return S.cst.filter(s=>s.type!=='W'&&(S.cev[s.id]||!S.cfail[s.id])).map(s=>[Math.hypot(s.lat-S.you.lat,(s.lon-S.you.lon)*.758),s.id]).sort((a,b)=>a[0]-b[0])[0][1]})()")
        ok('your location opens at the nearest station, with your distance', not s['open'] and await pg.evaluate('window.__mwt.S.ref.id') == near and s['sub'].startswith('Nearest NOAA current station · ') and s['sub'].endswith(' mi from you') and s['ret'] == 'at', s['name'] + ' · ' + s['sub'])
        ok('and marks you, and selects no launch or station', await pg.evaluate(MARKED) == [] and await pg.evaluate("document.querySelectorAll('.mk.sel').length") == 0, await pg.evaluate(MARKED)); ok('its four readings came', all(any(c.isdigit() for c in x) for x in s['v']), s['v']); ok('one dot, and arrows on the river', s['dots'] == 1 and s['arrows'] > 0, s['arrows'])
        ok('the map is centred on the station', abs(s['at'][0] - s['ref'][0]) < .0005 and abs(s['at'][1] - s['ref'][1]) < .0005)
        await pg.evaluate(MOVE, [[-73.955, 40.825], 13]); s = await ready(pg, 8000); await shot(pg, 'intro-3-moved', True)
        ok('the sheet follows the map, not you, and the button still offers your location', s['ret'] == 'at' and await pg.get_attribute('#c-ret', 'aria-label') == 'Use my location' and s['name'] == 'Hudson River' and 'from you' not in s['sub'], s['name'] + ' · ' + s['sub'])
        await pg.click('#c-ret'); s = await ready(pg, 5000); ok('a tap on it goes back to you and that station', s['name'] == home and s['ret'] == 'at')
        marks = ('40.769', '73.990', '73.991'); hit = [u for u in pg.sent if any(m in u for m in marks)]; hosts = sorted({u.split('/')[2] for u in pg.sent if u.startswith('http')})
        ok(f'the position is in none of the {len(pg.sent)} requests to {len(hosts)} services', not hit and len(hosts) > 4, hit[:2] or hosts); await ctx.close()
        ctx, pg = await visit(None); await pg.click('[data-a=enter]'); await pg.keyboard.type('Hud'); await pg.wait_for_timeout(400); await shot(pg, 'intro-4-search')
        await pg.click('[data-water]'); s = await ready(pg); await shot(pg, 'intro-5-hudson-river', True); ok('the Hudson River opens on the Hudson, with a launch named', s['name'] == 'Hudson River' and s['sub'].startswith('Near Pier') and s['zoom'] == 12, s['name'] + ' · ' + s['sub']); ok('with no launch marked', await pg.evaluate(MARKED) == [], await pg.evaluate(MARKED)); ok('and its four readings came', all(any(c.isdigit() for c in x) for x in s['v']), s['v'])
        await pg.goto(APP + '?intro=1#explore'); await pg.wait_for_selector('#intro[open]', timeout=20000); await pg.click('[data-a=enter]'); await pg.keyboard.type('pier 96'); await pg.keyboard.press('Enter'); s = await ready(pg); await shot(pg, 'intro-6-place'); ok('and Pier 96 on Pier 96, marked because it was picked', s['name'] == 'Pier 96 kayak dock' and s['zoom'] == 13.6 and s['dots'] == 0 and len(await pg.evaluate(MARKED)) == 1, await pg.evaluate(MARKED)); await ctx.close()
        ctx, pg = await visit(None); await pg.click('[data-a=skip]'); s = await ready(pg, 14000); await shot(pg, 'intro-7-skipped', True); ok('Skip opens at the Brooklyn Bridge current station', s['name'] == 'Brooklyn Bridge' and s['sub'] == 'NOAA current station NYH1920' and s['zoom'] == 13.6 and s['ret'] == 'at' and s['dots'] == 0, s['sub']); ok('nothing is selected: no launch marked, no ring', await pg.evaluate(MARKED) == [] and await pg.evaluate("document.querySelectorAll('.mk.sel').length") == 0, await pg.evaluate(MARKED)); ok('and its four readings came', all(any(c.isdigit() for c in x) for x in s['v']), s['v']); seen = await pg.evaluate("(()=>{const s=window.__mwt.S.cst.find(x=>x.id==='NYH1920');return s&&[s.name,s.lat,s.lon,s.type]})()"); ok('it is NOAA\'s own station, at NOAA\'s position', seen and seen[0] == 'Brooklyn Bridge' and abs(seen[1] - s['ref'][0]) < .0006 and abs(seen[2] - s['ref'][1]) < .0006, seen); await ctx.close(); await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)

asyncio.run(main())
