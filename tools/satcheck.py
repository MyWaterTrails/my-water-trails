"""Satellite on the test page against the page before it, with the real photo services. Usage: satcheck.py <pics|load|gaps> before=page.html after=page.html
pics: the same views on both pages. load: requests, size and seconds until everything on screen is there, on a good and on a slow connection.
gaps: every bit of the area at zoom 11.3 and 13.05, share without any photo."""
import asyncio, io, os, pathlib, sys, time
from PIL import Image
from playwright.async_api import async_playwright
MODE = sys.argv[1]; PAGES = dict(a.split('=', 1) for a in sys.argv[2:]); KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True)
P = {'stamford': (-73.49, 40.985, 10.6), 'sound': (-73.555, 40.955, 11), 'bay': (-74.03, 40.545, 11), 'ocean': (-73.86, 40.50, 11), 'harbor': (-74.02, 40.69, 12), 'hudson': (-73.965, 41.37, 11.6), 'close-harbor': (-74.0, 40.698, 14), 'close-sound': (-73.55, 41.0, 13.2), 'close-bay': (-74.03, 40.52, 13.2), 'close-ocean': (-73.93, 40.535, 13.1), 'close-tint': (-73.47, 41.075, 13.2)}
INTRO = "try{localStorage.setItem('mwt14-intro','1')}catch(e){}"
async def page(b, f, w=393, h=852, k=2):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=k, timezone_id='America/New_York', has_touch=w < 900, is_mobile=w < 900 and MODE != 'pics'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('PAGE Error', e)); await pg.add_init_script(INTRO)
    await pg.route('https://raw.githack.com/check/**', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=pathlib.Path(f).read_text())); await pg.goto('https://raw.githack.com/check/index.html');   # storage hands the photo only to addresses it knows, this one included
    await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('base-satellite-usgs')", timeout=60000); await pg.wait_for_timeout(3000); return pg
async def go(pg, q, cap=30):
    await pg.evaluate("([lon,lat,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:[lon,lat],zoom:z,duration:200,essential:true},{originalEvent:{}})})", q)
    t = time.time(); await pg.wait_for_timeout(60)
    try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=cap * 1000, polling=50); return time.time() - t
    except Exception: return None
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        if MODE == 'pics':
            async def one(v, f):
                pg = await page(b, f); await pg.evaluate("window.__mwt.set({base:'satellite'})")
                for n, q in P.items(): await go(pg, q); await pg.wait_for_timeout(6000); await pg.screenshot(path=str(KEEP / f'sat2-{v}-{n}.jpg'), type='jpeg', quality=88); print('PART', v, n, await pg.evaluate("(()=>{const r=window.__mwt.getMap().getCanvas().getBoundingClientRect();return [r.y,r.height,window.__mwt.getMap().getCanvas().height]})()"))
            await asyncio.gather(*[one(v, f) for v, f in PAGES.items()])
        if MODE == 'load':
            for speed, net in (('good', None), ('slow', {'offline': False, 'latency': 300, 'downloadThroughput': 1.6e6 / 8, 'uploadThroughput': 750e3 / 8})):
                for v, f in PAGES.items():
                    pg = await page(b, f); c = await pg.context.new_cdp_session(pg); await c.send('Network.enable'); await c.send('Network.setCacheDisabled', {'cacheDisabled': True}); T = {'n': 0, 'b': 0}
                    who = {}
                    c.on('Network.requestWillBeSent', lambda e: who.__setitem__(e['requestId'], e['request']['url']))
                    def done(e):
                        if any(k in who.get(e['requestId'], '') for k in ('nationalmap', 'orthos', 'even-photo')): T['n'] += 1; T['b'] += e['encodedDataLength']
                    c.on('Network.loadingFinished', done)
                    if net: await c.send('Network.emulateNetworkConditions', net)
                    first = True
                    for n in ('sound', 'bay', 'harbor', 'close-harbor', 'close-sound'):
                        T.update(n=0, b=0)
                        if first: await go(pg, P[n], 40); await pg.wait_for_timeout(1500); T.update(n=0, b=0); t0 = time.time(); await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.wait_for_timeout(60); s = await go(pg, P[n], 60); s = s and time.time() - t0; first = False
                        else: s = await go(pg, P[n], 60)
                        print(f'WORK {speed} connection, {v}, {n}:', T['n'], 'photo requests', round(T['b'] / 1e3), 'kB,', 'done in %.1f s' % s if s else 'not done in 60 s', flush=True); await pg.wait_for_timeout(500)
                    await pg.context.close()
        if MODE == 'gaps':
            for v, f in PAGES.items():
                pg = await page(b, f, 1100, 1100, 1); await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.wait_for_timeout(500)
                await pg.evaluate("()=>{const m=window.__mwt.getMap();for(const l of m.getStyle().layers)if(!l.id.startsWith('base-satellite'))m.setLayoutProperty(l.id,'visibility','none');m.addLayer({id:'pink',type:'background',paint:{'background-color':'#ff00ff'}},m.getStyle().layers[0].id);document.head.insertAdjacentHTML('beforeend','<style>body *{visibility:hidden!important}canvas{visibility:visible!important}</style>')}")
                for z, sx, sy in ((11.3, .56, .42), (13.05, .175, .13)):
                    tot = bad = n = 0; worst = []; lat = 40.43
                    while lat < 41.54:
                        lon = -74.28
                        while lon < -73.42 + sx / 2:
                            await go(pg, (lon, lat, z), 25); await pg.wait_for_timeout(500); im = Image.open(io.BytesIO(await pg.screenshot())).convert('RGB').resize((550, 550), Image.NEAREST); d = list(im.getdata()); g = sum(r > 235 and gg < 25 and bl > 235 for r, gg, bl in d); tot += len(d); bad += g; n += 1
                            if g > 30: worst.append((round(100 * g / len(d), 1), round(lon, 2), round(lat, 2)))
                            lon += sx
                        lat += sy
                    print(f'PART {v} zoom {z}: {n} screens, without any photo {100 * bad / tot:.2f}%', sorted(worst, reverse=True)[:5], flush=True)
        await b.close()
asyncio.run(main())
