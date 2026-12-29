import asyncio, io, sys
sys.path.insert(0, 'tests')
from live import open_app
from sheet_follows import MOVE
from playwright.async_api import async_playwright
PX = "()=>new Promise(r=>{const m=window.__mwt.getMap();m.once('render',()=>{const g=m.painter.context.gl,H=g.drawingBufferHeight,s=H/innerHeight,o={};for(const y of [5,40,65,80,120]){const b=new Uint8Array(4);g.readPixels(60*s,H-y*s,1,1,g.RGBA,g.UNSIGNED_BYTE,b);o[y]=[...b]}r(o)});m.triggerRepaint()})"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for mob, h in ((True, 724), (True, 852), (False, 724)):
            ctx = await b.new_context(viewport={'width': 402, 'height': h}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=mob); pg = await ctx.new_page()
            await open_app(pg, 6000); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1500); await pg.evaluate(MOVE, [[-73.94, 40.87], 13.6]); await pg.wait_for_timeout(5000)
            print('BAND', mob, h, 'drawn', await pg.evaluate(PX)); await pg.screenshot(path='/tmp/a.png')
            await pg.evaluate("async()=>{}")
            import subprocess, sys as _s
            print('BAND shot', await pg.evaluate("async(u)=>{const i=new Image();i.src=u;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);const o={};for(const y of [5,40,65,80,120])o[y]=[...x.getImageData(120,y*2,1,1).data];return o}", 'data:image/png;base64,' + __import__('base64').b64encode(open('/tmp/a.png', 'rb').read()).decode())); await ctx.close()
        await b.close()
asyncio.run(main())
