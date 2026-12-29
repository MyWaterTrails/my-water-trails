"""Pictures of the same taps on two built versions of the app, live. Usage: python3 tests/land_pictures.py before.html after.html"""
import asyncio, base64, pathlib, sys
from playwright.async_api import async_playwright
SPOTS = {'inland': (-73.9871, 40.6907, 13.2), 'pier': (-74.0125, 40.7331, 15.4)}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def one(ver, path, name):
            lon, lat, z = SPOTS[name]
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
            await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(pathlib.Path(path).resolve().as_uri() + '#explore')
            await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); await pg.wait_for_timeout(9000)
            await pg.evaluate("([lon,lat,z])=>window.__mwt.getMap().jumpTo({center:[lon,lat],zoom:z})", [lon, lat, z]); await pg.wait_for_timeout(7000)
            x, y = await pg.evaluate("([lo,la])=>{const q=window.__mwt.getMap().project([lo,la]);return [q.x,q.y]}", [lon, lat])
            css = await pg.add_style_tag(content='.mk{pointer-events:none!important}'); await pg.touchscreen.tap(x, y); await css.evaluate('e=>e.remove()'); await pg.wait_for_timeout(16000)
            r = await pg.evaluate("(()=>{const e=document.querySelector('.mk.water'),r=e&&e.getBoundingClientRect(),t=(q)=>document.querySelector(q).textContent;return [t('#loc-name'),t('#loc-sub'),r&&[r.left+r.width/2,r.top+r.height/2],document.querySelector('#sheet').getBoundingClientRect().top]})()")
            t = base64.b64encode(await pg.screenshot(type='jpeg', quality=82)).decode(); n = f'{ver}_{name}'; out = [f'STATE {n} tap {x:.1f},{y:.1f} {r}']
            out += [f' SHOT {n} {i // 4000} {t[i:i + 4000]}' for i in range(0, len(t), 4000)]; await ctx.close(); return out
        for o in await asyncio.gather(*[one(v, f, n) for v, f in (('before', sys.argv[1]), ('after', sys.argv[2])) for n in SPOTS]): print('\n'.join(o))
        await b.close()
asyncio.run(main())
