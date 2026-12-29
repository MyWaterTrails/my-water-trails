"""Pictures for the owner, printed as text. Not a check."""
import asyncio, base64, sys
sys.path.insert(0, 'tests')
from live import open_app, serve_chart
from sheet_follows import MOVE
from playwright.async_api import async_playwright
CV = "()=>{const m=window.__mwt.getMap(),c=m.getCanvas(),g=m.painter.context.gl,b=c.getBoundingClientRect();return {inner:innerHeight,box:[b.top,b.height],style:c.style.cssText,buf:[c.width,c.height,g.drawingBufferHeight],vp:[...g.getParameter(g.VIEWPORT)],tr:[m.transform.width,m.transform.height],pad:m.getPadding(),tiles:m.areTilesLoaded(),chart:window.__mwt.chartStatus()}}"
async def shot(pg, n):
    print('CV', n, await pg.evaluate(CV))
    # the test browser leaves the top strip of its pictures blank, though the map draws it: the map's own picture is laid over it
    await pg.evaluate("()=>new Promise(r=>{const m=window.__mwt.getMap();m.once('render',()=>{const u=m.getCanvas().toDataURL(),i=document.createElement('img');i.id='lay';i.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none';i.onload=()=>{m.getCanvas().after(i);r()};i.src=u});m.triggerRepaint()})")
    b = base64.b64encode(await pg.screenshot(type='jpeg', quality=72)).decode()
    for i in range(0, len(b), 3000): print('SHOT', n, i // 3000, b[i:i + 3000])
    await pg.evaluate("document.querySelector('#lay').remove()")
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 402, 'height': 724}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
        await serve_chart(pg); await open_app(pg, 9000); await pg.evaluate("window.__mwt.set({sheet:'partial',base:'chart'})"); await pg.wait_for_timeout(3000)
        await pg.evaluate(MOVE, [[-73.94, 40.87], 13.6]); await pg.wait_for_timeout(6000); await pg.evaluate(MOVE, [[-73.9080, 40.9490], 13.7]); await pg.wait_for_timeout(9000); await shot(pg, 'alpine')
        x, y = await pg.evaluate("()=>{const q=window.__mwt.getMap().project([-73.9123,40.9452]);return [q.x,q.y]}"); await pg.touchscreen.tap(x, y); await pg.wait_for_timeout(7000); await shot(pg, 'tap'); await pg.evaluate("window.__mwt.set({focus:null})")
        await pg.evaluate(MOVE, [[-73.925, 40.955], 15.2]); await pg.wait_for_timeout(9000); await shot(pg, 'away'); await b.close()
asyncio.run(main())
