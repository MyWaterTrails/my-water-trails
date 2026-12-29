"""The app branch and the fix at the same moment, place by place (look only)."""
import asyncio, pathlib, re
from playwright.async_api import async_playwright
from live import open_app
import review_pictures
from review_pictures import send
MOVE = "([c,z,b])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:300,essential:true,padding:{top:0,left:0,right:0,bottom:b}},{originalEvent:{}})})"
VIEWS = [('harlem-207', (-73.9152, 40.8625), 14.2, 'partial'), ('beach', (-73.8180, 40.5880), 12.3, 'map'), ('roosevelt', (-73.9500, 40.7625), 14.0, 'map'), ('harlem-south', (-73.9355, 40.7850), 13.8, 'map'), ('east-river', (-73.9500, 40.7700), 12.4, 'map')]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); pages = {}
        for tag, d in (('before', '../base'), ('after', '.')):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = pages[tag] = await ctx.new_page(); await open_app(pg, 9000, url=pathlib.Path(d, 'index.html').resolve().as_uri() + '#explore', place=False)
            await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000)
        for name, c, z, sheet in VIEWS:
            for tag, pg in pages.items(): await pg.evaluate("s=>window.__mwt.set({sheet:s})", sheet); await pg.wait_for_timeout(700); await pg.evaluate(MOVE, [c, z, 380 if sheet == 'partial' else 200])
            await asyncio.sleep(14)
            for tag, pg in pages.items(): review_pictures.tag = tag; await send(name, await pg.screenshot(type='jpeg', quality=74)); print(tag, name, (await pg.evaluate("document.querySelector('#sheet').innerText")).replace('\n', ' ')[:200], flush=True)
        await b.close()
asyncio.run(main())
