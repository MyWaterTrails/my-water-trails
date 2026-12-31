"""The phone link itself, on a phone-sized screen, with nothing replaced: the page from raw.githack.com, the chart from the app's storage, live NOAA."""
import asyncio, collections, pathlib, sys
from playwright.async_api import async_playwright
K = pathlib.Path('tests/out/keep'); K.mkdir(parents=True, exist_ok=True); U = sys.argv[1]
P = {'tappan': (-73.885, 41.066, 12.4), 'bear': (-73.982, 41.318, 13.6), 'newburgh': (-73.994, 41.508, 12.8), 'stamford': (-73.538, 41.012, 13.0), 'harbor': (-74.02, 40.69, 12.8)}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True)
        await ctx.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); pg = await ctx.new_page(); got, errs = collections.Counter(), []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('response', lambda r: got.update([(r.url.split('/')[-1][:50], r.status)]) if '.pmtiles' in r.url else None)
        # raw.githack.com shows this computer a page of its own first, so the page's bytes come from GitHub, at the same address; the rest is live
        import urllib.request; page = urllib.request.urlopen(U.replace('raw.githack.com', 'raw.githubusercontent.com'), timeout=60).read()
        await pg.route(U, lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=page))
        r = await pg.goto(U); print('LINK page', r.status, len(await r.body())); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().loaded()", timeout=60000)
        for base in ('chart', 'satellite', 'standard'):
            await pg.evaluate("b=>window.__mwt.set({base:b})", base)
            for n, (lon, lat, z) in P.items():
                await pg.evaluate("([lon,lat,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:[lon,lat],zoom:z,duration:300,essential:true},{originalEvent:{}})})", [lon, lat, z])
                try: await pg.wait_for_function("window.__mwt.getMap().loaded()&&window.__mwt.getMap().areTilesLoaded()", timeout=25000)
                except Exception: print('LINK still loading', base, n)
                await pg.wait_for_timeout(5000); await pg.screenshot(path=str(K / f'link-{base}-{n}.jpg'), type='jpeg', quality=80)
                print('LINK', base, n, await pg.evaluate("[window.__mwt.chartStatus(),(document.querySelector('#loc-name')||{}).innerText,(document.querySelector('#readings')||{innerText:''}).innerText.replace(/\\s+/g,' ').slice(0,110)]"), flush=True)
        print('LINK files', dict(got)); print('LINK page errors', errs); await b.close()
asyncio.run(main())
