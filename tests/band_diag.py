"""Temporary: is the top of the map drawn on this build and on the one before it?"""
import asyncio, base64, pathlib, urllib.request
from playwright.async_api import async_playwright
OLD = pathlib.Path('/tmp/old.html'); OLD.write_bytes(urllib.request.urlopen('https://raw.githubusercontent.com/MyWaterTrails/my-water-trails/03ae04e80a7f23d1ab15c6d14a165987b0c8c62e/index.html').read())
Q = """()=>new Promise(r=>{const m=window.__mwt.getMap(),c=m.getCanvas();m.once('render',()=>{const g=c.getContext('webgl2')||c.getContext('webgl'),px=(y)=>{const b=new Uint8Array(4);g.readPixels(20,g.drawingBufferHeight-1-Math.round(y*devicePixelRatio),1,1,g.RGBA,g.UNSIGNED_BYTE,b);return [...b].slice(0,3).join()};const k=c.getBoundingClientRect();r({buf:[g.drawingBufferWidth,g.drawingBufferHeight],vp:[...g.getParameter(g.VIEWPORT)],css:[k.top,k.height],tr:m.transform.height,inner:innerHeight,px:[1,20,40,60,70,75,90,150].map(px),net:!document.querySelector('#net').hidden})});m.triggerRepaint()})"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for name, path in (('old', OLD), ('new', pathlib.Path('index.html').resolve())):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
            await pg.add_init_script("localStorage.setItem('mwt14-intro','1');localStorage.setItem('mwt14-ref','\"pier-96-kayak-dock\"')")
            await pg.goto(path.as_uri() + '#explore'); await pg.wait_for_function("window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(9000); print(name, await pg.evaluate(Q))
            for kind, k in (('jpg', dict(type='jpeg', quality=40, scale='css')), ('png', dict(type='jpeg', quality=20))):
                t = base64.b64encode(await pg.screenshot(**k)).decode()
                for i in range(0, len(t), 4000): print(f'PICTURE {name}-{kind} {i // 4000:03d} {t[i:i + 4000]}')
            print(name, await pg.evaluate(Q)); await ctx.close()
        await b.close()
asyncio.run(main())
