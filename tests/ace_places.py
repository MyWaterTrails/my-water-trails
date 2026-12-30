"""Look only: every launch and Shore Stop, its tide station, its waves and its tiles as the app shows them; with pictures of a few. Usage: ace_places.py <part> <parts> [pictures]"""
import asyncio, json, re, sys
from playwright.async_api import async_playwright
from live import open_app
ARGV, sys.argv = sys.argv, sys.argv[:1]  # that file reads its own list of views from the command line
import review_pictures
from review_pictures import send
TXT = "(q)=>[...document.querySelectorAll(q)].map(e=>e.innerText||e.textContent).join(' ').replace(/\\s+/g,' ').trim()"
PIC = {'shoelace-park-boat-launch': '#p-tide', 'halletts-cove-beach': '#g-swell'}
async def main():
    part, parts = int(ARGV[1]), int(ARGV[2]); pics = len(ARGV) > 3
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await open_app(pg, place=False); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.tst", timeout=90000); ids = await pg.evaluate("window.__mwt.placeIds()")
        for i in (list(PIC) if pics else ids[part::parts]):
            await pg.evaluate("i=>{window.__mwt.pick(i);window.__mwt.set({sheet:'expanded',day:0,t:null})}", i); t = full = ''
            for _ in range(20):
                await pg.wait_for_timeout(700); t = await pg.evaluate(TXT, '#readings'); full = await pg.evaluate("document.querySelector('#exp').textContent.replace(/\\s+/g,' ')")
                if 'Loading' not in t and 'Loading' not in full: break
            src = await pg.evaluate("[...document.querySelectorAll('#srcacc .srclist li')].map(e=>e.textContent).slice(0,2).join(' ¶ ')"); sw = await pg.evaluate(TXT, '#g-swell .swsub, #g-swell .swm, #g-swell .note')
            print(f"{i} | {t} | {src[:260]} | {sw[:170]}", flush=True)
            if pics:
                await pg.evaluate("q=>document.querySelector(q).scrollIntoView({block:'center'})", PIC[i]); await pg.wait_for_timeout(1500); await send(i, await pg.screenshot(type='jpeg', quality=80))
        if pics:
            for n, f, st, q in [('ditch-plains', {'kind': 'water', 'id': 'wd', 'name': 'Ditch Plains', 'sub': 'Montauk, ocean side', 'lat': 41.035, 'lon': -71.917}, {}, '#p-tide'), ('rain-4-days', None, {'day': 4, 'atmoTab': 'precip'}, '#g-weather')]:
                await pg.evaluate("([f,s])=>window.__mwt.set({...(f?{focus:f}:{focus:null}),...s})", [f, st]); await pg.wait_for_timeout(9000); await pg.evaluate("q=>document.querySelector(q).scrollIntoView({block:'center'})", q); await pg.wait_for_timeout(1500); await send(n, await pg.screenshot(type='jpeg', quality=80))
        print('page errors', errs); await b.close()
asyncio.run(main())
