"""The three map views at the same places, and a Satellite with one even photo below the aerial ones (a try-out in the page only; the app is not changed).
Usage: satpics.py   needs tools/sat_tiles/{z}/{x}/{y}.jpg (Sentinel-2, Sept 3, 2024)"""
import asyncio, os, pathlib, re
from playwright.async_api import async_playwright
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); C = pathlib.Path(os.environ['CHART']); chart = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
P = {'sound': (-73.555, 40.955, 10.75), 'bay': (-74.03, 40.545, 10.75), 'peter': (-73.39, 40.955, 10.15), 'edge': (-73.556, 41.0, 13.1), 'hudson': (-73.965, 41.37, 11.6)}
ADD = """()=>{const m=window.__mwt.getMap();if(!m.getSource('even')){m.addSource('even',{type:'raster',tiles:['https://even.test/{z}/{x}/{y}.jpg'],tileSize:256,minzoom:10,maxzoom:14});m.addLayer({id:'even',type:'raster',source:'even'},'base-satellite-usgs')}
 m.setLayerZoomRange('base-satellite-usgs',13,24)}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def pm(route):
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(chart) - 1)
            await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(chart)}', 'Content-Type': 'application/octet-stream'}, body=chart[a:z + 1])
        async def even(route):
            f = C / 'tools/sat_tiles' / route.request.url.split('even.test/')[1]
            await route.fulfill(status=200 if f.exists() else 404, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'image/jpeg'}, body=f.read_bytes() if f.exists() else b'')
        async def one(ver, base):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); await pg.route('**/*.pmtiles', pm); await pg.route('https://even.test/**', even)
            pg.on('pageerror', lambda e: print('PAGE ERROR', ver, e)); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto((C / 'preview/index.html').as_uri())
            await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.wait_for_timeout(3000); await pg.evaluate("b=>window.__mwt.set({base:b})", base)
            if ver == 'proposed': await pg.evaluate(ADD)
            for n, (lon, lat, z) in P.items():
                await pg.evaluate("([lon,lat,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:[lon,lat],zoom:z,duration:300,essential:true},{originalEvent:{}})})", [lon, lat, z])
                try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=25000)
                except Exception: print('still loading', ver, n)
                await pg.wait_for_timeout(7000); await pg.screenshot(path=str(KEEP / f'view-{ver}-{n}.jpg'), type='jpeg', quality=88); print(ver, n)
            await ctx.close()
        await asyncio.gather(one('standard', 'standard'), one('chart', 'chart'), one('today', 'satellite'), one('proposed', 'satellite')); await b.close()
asyncio.run(main())
