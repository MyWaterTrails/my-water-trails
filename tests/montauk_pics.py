"""Montauk at phone size, today's app branch and the test branch: the map in its three types, the sheet, and what it says (look only)."""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright
from live import open_app
import review_pictures
from review_pictures import send
MOVE = "([c,z,b])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:300,essential:true,padding:{top:0,left:0,right:0,bottom:b}},{originalEvent:{}})})"
TXT = "(q)=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader'])
        for tag, d in (('before', '../base'), ('after', '.')):
            review_pictures.tag = tag; ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, 9000, url=pathlib.Path(d, 'index.html').resolve().as_uri() + '#explore', place=False)
            shot = lambda n: pg.screenshot(type='jpeg', quality=74)
            await pg.evaluate("window.__mwt.set({sheet:'map'})"); await asyncio.sleep(9); await pg.evaluate(MOVE, [(-71.93, 41.075), 10.9, 200]); await asyncio.sleep(3)
            for base in ('standard', 'satellite', 'chart'):
                await pg.evaluate("b=>window.__mwt.set({base:b,sheet:'map'})", base); await pg.evaluate(MOVE, [(-71.93, 41.075), 9.9, 200]); await asyncio.sleep(14); await send('map-' + base, await shot(0))
            await pg.evaluate("window.__mwt.set({base:'standard',sheet:'partial'})"); await pg.evaluate(MOVE, [(-71.922, 41.065), 12.2, 380]); await asyncio.sleep(12); await send('sheet', await shot(0)); print('TEXT', tag, 'sheet', await pg.evaluate(TXT, '#sheet'))
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await asyncio.sleep(10); print('TEXT', tag, 'full', await pg.evaluate(TXT, '#exp'), flush=True)
            for k in range(5):
                await send(f'full-{k}', await shot(0)); await pg.evaluate("document.querySelector('#exp').scrollBy(0,640)"); await asyncio.sleep(1)
            await pg.evaluate("location.hash='notifications-marine'"); await asyncio.sleep(5); await send('notices', await shot(0)); print('TEXT', tag, 'notices', await pg.evaluate(TXT, '#screen'), flush=True); await ctx.close()
        await b.close()
if __name__ == "__main__": asyncio.run(main())
