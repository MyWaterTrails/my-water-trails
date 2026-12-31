"""The same places in all three map types, on the app branch and on the new version, as a phone shows them: pictures, and what is drawn in the middle of the
water. Usage: views.py now=page.html built=page.html"""
import asyncio, os, pathlib, sys
from playwright.async_api import async_playwright
PAGES = dict(a.split('=', 1) for a in sys.argv[1:]); KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True)
P = {'beacon': (-73.993, 41.508, 12.2), 'westpoint': (-73.955, 41.385, 13), 'haverstraw': (-73.93, 41.19, 11.5), 'tappanzee': (-73.888, 41.08, 12), 'stamford': (-73.535, 41.012, 12.3), 'rowayton': (-73.445, 41.045, 12.8), 'oysterbay': (-73.51, 40.9, 12), 'sound': (-73.58, 40.955, 10.6), 'hudson': (-73.95, 41.25, 9.6), 'harbor': (-74.02, 40.69, 12)}
CHART = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
async def chart(route):
    h = {'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Content-Type': 'application/octet-stream'}; a, z = route.request.headers.get('range', 'bytes=0-16383').split('=')[1].split('-'); a = int(a); z = min(int(z), len(CHART) - 1); h['Content-Range'] = f'bytes {a}-{z}/{len(CHART)}'
    await route.fulfill(status=206, headers=h, body=CHART[a:z + 1])
async def one(b, v, f):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('PAGE Error', v, e)); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
    await pg.route('https://raw.githack.com/check/**', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=pathlib.Path(f).read_text()))
    if v == 'built': await pg.route('**/mwt-enc-*.pmtiles', chart)
    await pg.goto('https://raw.githack.com/check/index.html'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(4000); await pg.evaluate("window.__mwt.set({sheet:'map'})")
    for base in ('standard', 'satellite', 'chart'):
        await pg.evaluate("b=>window.__mwt.set({base:b})", base); await pg.wait_for_timeout(6000)
        for n, q in P.items():
            await pg.evaluate("([lon,lat,z])=>window.__mwt.getMap().easeTo({center:[lon,lat],zoom:z,duration:200,essential:true},{originalEvent:{}})", q); await pg.wait_for_timeout(2500)
            try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=30000)
            except Exception: print('NOT READY', v, base, n)
            await pg.wait_for_timeout(5000); await pg.screenshot(path=str(KEEP / f'v-{v}-{base}-{n}.jpg'), type='jpeg', quality=85)
            print('VIEW', v, base, n, await pg.evaluate("()=>{const m=window.__mwt.getMap(),r=m.getContainer().getBoundingClientRect(),f=m.queryRenderedFeatures([r.width/2,r.height/2]).map(x=>x.layer.id);return [document.querySelector('#loc-name').innerText,document.querySelectorAll('.mk.cur:not(.model)').length+' arrows',window.__mwt.chartStatus(),[...new Set(f)].slice(0,4).join(' ')]}"), flush=True)
    await ctx.close()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); await asyncio.gather(*[one(b, v, f) for v, f in PAGES.items()]); await b.close()
asyncio.run(main())
