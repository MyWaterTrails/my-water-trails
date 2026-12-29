"""The Nautical Chart before and after a change, picture against picture, without arrows. Usage: samelook.py before.html after.html"""
import asyncio, io, os, pathlib, sys
from PIL import Image, ImageChops
from playwright.async_api import async_playwright
chart = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes(); KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True)
P = {'Stamford': (-73.538, 41.012, 13), 'Greenwich': (-73.612, 40.992, 12.8), 'Sound': (-73.575, 40.955, 11), 'harbor': (-74.02, 40.69, 12.5), 'Gowanus': (-73.995, 40.672, 14.6), 'Tappan Zee': (-73.885, 41.07, 13), 'Bear Mountain': (-73.982, 41.318, 13.6), 'Oyster Bay': (-73.515, 40.898, 15.2)}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def pm(route):
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(chart) - 1)
            await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(chart)}', 'Content-Type': 'application/octet-stream'}, body=chart[a:z + 1])
        async def one(f):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page(); await pg.route('**/*.pmtiles', pm); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
            await pg.goto(pathlib.Path(f).resolve().as_uri()); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.add_style_tag(content='.maplibregl-marker,body>*:not(#map):not(:has(#map)){visibility:hidden!important}'); await pg.wait_for_timeout(8000); await pg.evaluate("window.__mwt.getMap().setLayoutProperty('sup','visibility','none')"); R = {}
            for n, (lon, lat, z) in P.items():
                await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", [lon, lat, z])
                try: await pg.wait_for_function("window.__mwt.getMap().loaded()&&window.__mwt.getMap().areTilesLoaded()", timeout=25000)
                except Exception: pass
                await pg.wait_for_timeout(5000); R[n] = (Image.open(io.BytesIO(await pg.locator('#map canvas').first.screenshot())).convert('RGB'), await pg.evaluate("(()=>{const m=window.__mwt.getMap(),c=k=>{try{return m.queryRenderedFeatures({layers:[k]}).length}catch(e){return -1}};return ['hc-pmt-sound','hc-pmt-soundhi','hc-pmt-buoy','hc-pmt-rock','hc-pmt-names'].map(c)})()"))
            await ctx.close(); return R
        A, B = await asyncio.gather(one(sys.argv[1]), one(sys.argv[2])); bad = 0; await b.close()
        for n in P:
            d = ImageChops.difference(A[n][0], B[n][0]).convert('L').crop((0, 100, 786, 1000)); share = 100 * sum(d.histogram()[24:]) / (d.width * d.height); print(n, 'pixels that differ %.2f%%' % share, '| depth numbers, buoys, rocks, names', A[n][1], B[n][1]); bad += share > 1 or A[n][1] != B[n][1]
            if share > .3: w = Image.new('RGB', (786 * 2, 900)); w.paste(A[n][0].crop((0, 100, 786, 1000))); w.paste(B[n][0].crop((0, 100, 786, 1000)), (786, 0)); w.save(KEEP / f'same-{n}.jpg')
        print(bad, 'places differ'); return bad
sys.exit(bool(asyncio.run(main())))
