"""Whether quicker placing gives every arrow the same spot as before: both builds, same views, spots in pixels (look only)."""
import asyncio, pathlib
from playwright.async_api import async_playwright
from live import open_app
V = [((-73.95, 40.765), 13.6), ((-73.925, 40.84), 13.6), ((-73.915, 40.87), 14.5), ((-73.93, 40.79), 13), ((-74.15, 40.645), 13), ((-73.85, 40.79), 12.5), ((-73.98, 40.72), 12), ((-73.82, 40.59), 12.5), ((-74.05, 40.62), 11), ((-73.75, 40.8), 11.5), ((-73.95, 40.75), 10), ((-73.94, 40.755), 15)]
Q = "()=>{const m=window.__mwt.getMap(),o={};for(const e of document.querySelectorAll('.mk.cur:not(.wait):not(.off)')){const r=(e.querySelector('.arw')||e).getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;if(x>0&&y>0&&x<innerWidth&&y<innerHeight)o[(e.classList.contains('model')?'M':'')+(e.getAttribute('aria-label')||'').slice(0,60).replace(/[\\d.]+ kt.*/,'')+(e.classList.contains('model')?Math.round(x/40)+'/'+Math.round(y/40):'')]=[Math.round(x),Math.round(y)]}return o}"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); P = []
        for d in ('../base', '.'):
            pg = await (await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')).new_page(); await open_app(pg, 9000, url=pathlib.Path(d, 'index.html').resolve().as_uri() + '#explore', place=False); P.append(pg)
        n = off = 0
        for c, z in V:
            for pg in P: await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z},{originalEvent:{}})", [c, z])
            await asyncio.sleep(16); A, B = [await pg.evaluate(Q) for pg in P]
            for k in A:
                if k not in B: 
                    if k[0] != 'M': print('only before', c, z, k)
                    continue
                n += 1; e = max(abs(A[k][i] - B[k][i]) for i in (0, 1))
                if e > 2: off += 1; print('MOVED', c, z, k, A[k], B[k], flush=True)
        print(n, 'arrows compared,', off, 'more than 2 px apart'); await b.close()
asyncio.run(main())
