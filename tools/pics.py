"""The same places before and after, at phone size, in the Nautical Chart and Standard. Usage: pics.py (in the app folder)"""
import asyncio, os, pathlib, re, subprocess, sys, urllib.parse, urllib.request
from playwright.async_api import async_playwright
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True)
subprocess.run('git fetch -q --depth 1 origin import/app && git show FETCH_HEAD:index.html > before.html; [ -f "$CHART/preview/index.html" ] && cp "$CHART/preview/index.html" index.html; true', shell=True, check=True)
new, V8 = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes(), 'https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-enc-nyc-v8.pmtiles'
P = {'edge': (-73.899, 40.955, 13.2), 'tappan': (-73.885, 41.066, 12.4), 'haverstraw': (-73.945, 41.21, 12.0), 'bear': (-73.982, 41.318, 13.6), 'westpoint': (-73.955, 41.393, 13.4), 'newburgh': (-73.994, 41.508, 12.8), 'river': (-73.95, 41.25, 10.2)}
if sys.argv[-1] == 'sound': P = {'greenwich': (-73.612, 40.992, 12.8), 'stamford': (-73.538, 41.012, 13.0), 'oyster': (-73.515, 40.898, 12.4), 'hempstead': (-73.665, 40.845, 12.6), 'rye': (-73.69, 40.945, 12.8), 'river': (-73.575, 40.955, 10.2)}
old = urllib.request.urlopen(urllib.request.Request(V8, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read()
async def chart(route):
    data = old if 'v8' in route.request.url else new; a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(data) - 1)
    await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Content-Type': 'application/octet-stream', 'Content-Range': f'bytes {a}-{z}/{len(data)}'}, body=data[a:z + 1])
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def one(ver, f, base):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); await pg.route('**/*.pmtiles', chart); pg.on('pageerror', lambda e: print('PAGE ERROR', ver, e))
            await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(pathlib.Path(f).resolve().as_uri() + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(6000)
            await pg.evaluate("b=>window.__mwt.set({base:b})", base)
            for n, (lon, lat, z) in P.items():
                await pg.evaluate("([lon,lat,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:[lon,lat],zoom:z,duration:300,essential:true},{originalEvent:{}})})", [lon, lat, z])
                try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=25000)
                except Exception: print('still loading', ver, base, n)
                await pg.wait_for_timeout(9000); await pg.screenshot(path=str(KEEP / f'{ver}-{base}-{n}.jpg'), type='jpeg', quality=85)
                print(ver, base, n, '|', await pg.evaluate("(()=>{const t=q=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ');return [window.__mwt.chartStatus(),t('#loc-name'),t('#loc-sub'),t('#readings').slice(0,160)].join(' | ')})()"), flush=True)
            await ctx.close()
        await asyncio.gather(one('before', 'before.html', 'chart'), one('after', 'index.html', 'chart'), one('standard', 'index.html', 'standard'))
        await b.close()
asyncio.run(main())
M = 'https://gis.charttools.noaa.gov/arcgis/rest/services/MCS/NOAAChartDisplay/MapServer/exts/MaritimeChartService/WMSServer'
import math
for n, (lon, lat, z) in P.items():
    if n == 'river': continue
    r = 40075016.686 / 512 / 2 ** z; x = lon / 180 * 20037508.34; y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.pi * 20037508.34
    u = M + '?' + urllib.parse.urlencode({'service': 'WMS', 'version': '1.3.0', 'request': 'GetMap', 'layers': '0,1,2,3,4,5,6,7,8,9,10,11,12', 'styles': '', 'crs': 'EPSG:3857', 'bbox': f'{x - 196 * r},{y - 426 * r},{x + 196 * r},{y + 426 * r}', 'width': 786, 'height': 1704, 'format': 'image/png', 'transparent': 'false'})
    try: d = urllib.request.urlopen(u, timeout=60).read(); (KEEP / f'noaa-{n}.png').write_bytes(d); print('noaa', n, len(d), d[:60] if len(d) < 3000 else '')
    except Exception as e: print('noaa', n, e)
