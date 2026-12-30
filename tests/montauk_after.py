"""Montauk as built: the chart's line at the top, the launches list, and New York beside them (look only)."""
import asyncio, os, pathlib
from playwright.async_api import async_playwright
from live import open_app, serve_chart
import review_pictures
from review_pictures import send
from montauk_pics import MOVE, TXT
NEAR = "()=>[...document.querySelectorAll('#exp .card')].find(c=>/Nearby launches/.test(c.textContent))"
LINE = "(()=>{const e=document.querySelector('#depth');return [e.hidden,e.innerText.trim(),document.querySelector('#net').hidden]})()"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); review_pictures.tag = 'after'
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('PAGE ERROR', e)); await serve_chart(pg)
        await open_app(pg, 9000, url=pathlib.Path('index.html').resolve().as_uri() + '#explore', place=False); shot = lambda: pg.screenshot(type='jpeg', quality=78)
        for name, c in (('ny', (-74.02, 40.68)), ('montauk', (-71.93, 41.075))):
            await pg.evaluate("window.__mwt.set({base:'chart',sheet:'partial'})"); await asyncio.sleep(6)
            for _ in range(3): await pg.evaluate(MOVE, [c, 11.2, 380]); await asyncio.sleep(3)
            await asyncio.sleep(8); print(name, 'LINE', await pg.evaluate(LINE), flush=True); await send(name + '-chart', await shot())
            await pg.click('#c-layers'); await asyncio.sleep(1); print(name, 'LAYERS', await pg.evaluate("document.querySelector('#l-chart').innerText"), flush=True); await pg.keyboard.press('Escape')
            await pg.evaluate("window.__mwt.set({base:'standard',sheet:'expanded'})"); await asyncio.sleep(10); await pg.evaluate(f"({NEAR})().scrollIntoView({{block:'center'}})"); await asyncio.sleep(2)
            print(name, 'LIST', await pg.evaluate(f"({NEAR})().innerText.replace(/\\s+/g,' ')"), flush=True); await send(name + '-list', await shot())
        await b.close()
asyncio.run(main())
