"""Live: at stations NOAA calls weak and variable (no predictions) the app says nothing failed, and asks NOAA a few times, not over and over.
Usage: python tests/weak_station.py [before]   (before: only prints)"""
import asyncio, os, pathlib, sys
from playwright.async_api import async_playwright
PAGE = os.environ.get('MWT_PAGE') or pathlib.Path('index.html').resolve().as_uri()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); bad = 0
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')
        await ctx.add_init_script("try{for(const k of ['mwt14-intro','mwt14-intro-seen'])localStorage.setItem(k,'true')}catch(e){}")
        pg = await ctx.new_page(); n = [0, 0]; now = [0]
        def asked(r):
            if 'datagetter' in r.url: n[0] += 1
        def failed(r):
            if 'datagetter' in r.url: n[1] += 1
        pg.on('request', asked); pg.on('requestfailed', failed); await pg.goto(PAGE); await pg.wait_for_timeout(9000)
        await pg.evaluate("window.__mwt.getMap().jumpTo({center:[-73.665,40.845],zoom:13},{originalEvent:{}})"); await pg.wait_for_timeout(4000)
        for lat, lon, z in ((40.845, -73.665, 13), (40.94, -73.715, 13), (40.88, -73.47, 13), (40.955, -73.575, 10.6)):
            n[:] = [0, 0]; await pg.evaluate("([a,o,z])=>window.__mwt.getMap().easeTo({center:[o,a],zoom:z,duration:300},{originalEvent:{}})", [lat, lon, z]); await pg.wait_for_timeout(22000)
            t = await pg.evaluate("(document.querySelector('#net')&&!document.querySelector('#net').hidden?document.querySelector('#net').innerText:'').trim()"); name = await pg.evaluate("document.querySelector('#loc-name').innerText")
            wrong = n[0] > 150 or n[1] > 5 or 'urrent' in t; bad += wrong; print('WRONG' if wrong else 'ok   ', lat, lon, name, '| asked NOAA', n[0], 'times,', n[1], 'failed | notice:', t or 'none')
        await b.close(); return bad
bad = asyncio.run(main()); print(bad, 'problems'); sys.exit(bool(bad) and sys.argv[-1] != 'before')
