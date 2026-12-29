"""Satellite (owner, Dec 29: "The satellite images are buggy"): zoomed out one even photo shows, without the gaps and seams of the aerial photos;
up close the aerial photos show, with the even photo below their gaps and over the blue-tinted square near Stamford.
Fixture data. Needs MWT_PHOTO_FILE (the even photo, .pmtiles) for the checks of what is drawn.
Run: python3 tests/satellite_test.py"""
import asyncio, base64, io, os, struct, sys, zlib
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)
def png(r, g, b, a=255):
    c = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', 256, 256, 8, 6, 0, 0, 0)) + c(b'IDAT', zlib.compress(b''.join(b'\0' + bytes((r, g, b, a)) * 256 for _ in range(256)))) + c(b'IEND', b'')
PINK, CLEAR = png(255, 0, 255), png(0, 0, 0, 0)  # the aerial photos are pink here, so they are easy to tell from the even photo
PHOTO = open(os.environ['MWT_PHOTO_FILE'], 'rb').read() if os.environ.get('MWT_PHOTO_FILE') else None
SHOWN = "(()=>{const m=window.__mwt.getMap();return Object.fromEntries(['far','even','usgs','patch0','patch1','nys'].map(k=>[k,m.getLayoutProperty('base-satellite-'+k,'visibility')==='visible']))})()"
GO = "([lon,lat,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>setTimeout(r,1500));m.jumpTo({center:[lon,lat],zoom:z})})"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'], executable_path=os.environ.get('MWT_CHROME'))
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await F.install(pg); asked = {'even': 0, 'usgs': 0}; up = {'photo': True}; cors = {'Access-Control-Allow-Origin': '*'}
        async def photo(route):
            asked['even'] += 1
            if not up['photo'] or not PHOTO: return await route.abort()
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(PHOTO) - 1)
            await route.fulfill(status=206, headers={**cors, 'Content-Range': f'bytes {a}-{z}/{len(PHOTO)}', 'Content-Type': 'application/octet-stream'}, body=PHOTO[a:z + 1])
        async def usgs(route): asked['usgs'] += 1; await route.fulfill(status=200, headers={**cors, 'Content-Type': 'image/png'}, body=PINK)
        async def nys(route): await route.fulfill(status=200, headers={**cors, 'Content-Type': 'image/png'}, body=CLEAR)
        await pg.route('**/mwt-even-photo*', photo); await pg.route('https://basemap.nationalmap.gov/**', usgs); await pg.route('https://orthos.its.ny.gov/**', nys)
        await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('base-satellite-nys')", timeout=30000); await pg.wait_for_timeout(1500)
        async def pink():  # share of the upper map that shows an aerial photo
            from PIL import Image
            im = Image.open(io.BytesIO(await pg.screenshot(clip={'x': 0, 'y': 60, 'width': 320, 'height': 300}))).convert('RGB'); d = list(im.convert('RGB').getdata()); return sum(r > 200 and g < 60 and bl > 200 for r, g, bl in d) / len(d)
        s = await pg.evaluate(SHOWN); check('Standard: no photo shows and none is asked for', not any(s.values()) and not asked['even'] and not asked['usgs'], (s, asked))
        await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.evaluate(GO, [-73.62, 40.95, 11]); s = await pg.evaluate(SHOWN)
        if PHOTO: check('zoomed out over the Sound: the even photo alone', s['even'] and not s['far'], s); check('zoomed out: no aerial photo is asked for', asked['usgs'] == 0, asked)
        t = await pg.evaluate("document.querySelector('.maplibregl-ctrl-attrib-inner').textContent"); check('the credit line is there', 'Contains modified Copernicus Sentinel data 2024' in t, t)
        if PHOTO: check('zoomed out: nothing of the aerial photos shows', await pink() == 0, await pink())
        await pg.evaluate(GO, [-73.05, 40.95, 10.5]); s = await pg.evaluate(SHOWN); check('past the end of the even photo: the aerial photos show there', s['far'] and s['even'], s)
        await pg.evaluate(GO, [-74.02, 40.69, 14]); s = await pg.evaluate(SHOWN); v = await pink(); check('up close: the aerial photos show', not (PHOTO and s['far']) and v > .8, (s, v))
        if PHOTO:
            await pg.evaluate(GO, [-73.465, 41.10, 14]); v = await pink(); check('up close at the tinted square: the even photo covers it', v < .02, v)
            await pg.evaluate(GO, [-73.545, 41.05, 14]); v = await pink(); check('up close beside it, in Stamford: the aerial photos show', v > .8, v)
        if PHOTO: await pg.evaluate(GO, [-73.50, 40.97, 14]); v = await pink(); check('up close on open water: the even photo, no aerial blocks', v < .02, v)
        ok = await pg.evaluate("window.__mwt.getMap().areTilesLoaded()"); check('nothing is left loading', ok, ok)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(300); s = await pg.evaluate(SHOWN); check('Standard again: no photo shows', not any(s.values()), s)
        # the even photo can't be reached: the aerial photos take its place, and it comes back by itself
        up['photo'] = False; await pg.reload(); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('base-satellite-nys')", timeout=30000)
        await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.evaluate(GO, [-73.62, 40.95, 11]); await pg.wait_for_timeout(1500); s = await pg.evaluate(SHOWN); v = await pink()
        check('without the even photo: the aerial photos take its place', s['far'] and v > .8, (s, v))
        if PHOTO:
            up['photo'] = True; await pg.wait_for_timeout(18000); s = await pg.evaluate(SHOWN); v = await pink(); check('it comes back by itself', not s['far'] and v == 0, (s, v))
        check('no page errors', not errs, errs); await b.close()
asyncio.run(main())
print('ok' if not FAILS else 'failed: ' + ', '.join(FAILS)); sys.exit(1 if FAILS else 0)
