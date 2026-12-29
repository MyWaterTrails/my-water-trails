import asyncio, io, sys
sys.path.insert(0, 'tests')
from live import open_app
from sheet_follows import MOVE
from playwright.async_api import async_playwright
PX = "()=>new Promise(r=>{const m=window.__mwt.getMap();m.once('render',()=>{const g=m.painter.context.gl,H=g.drawingBufferHeight,s=H/innerHeight,o={};for(const y of [5,40,65,80,120]){const b=new Uint8Array(4);g.readPixels(60*s,H-y*s,1,1,g.RGBA,g.UNSIGNED_BYTE,b);o[y]=[...b]}r(o)});m.triggerRepaint()})"
async def main():
    import base64, pathlib, subprocess
    out = {'now': pathlib.Path('index.html').resolve()}
    for n in ('753326d5', '1945b51c'):
        r = subprocess.run(['git', 'rev-parse', n], capture_output=True)
    subprocess.run(['git', 'fetch', '-q', '--depth=60', 'origin', 'import/app'], check=True)
    for n in ('753326d', '7a01288', '1945b51'):
        d = pathlib.Path(f'/tmp/{n}'); d.mkdir(exist_ok=True); (d / 'index.html').write_bytes(subprocess.run(['git', 'show', f'{n}:index.html'], capture_output=True, check=True).stdout); out[n] = d / 'index.html'
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def one(n, f):
            ctx = await b.new_context(viewport={'width': 402, 'height': 724}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
            await open_app(pg, 6000, url=f.as_uri() + '#explore'); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1500); await pg.evaluate(MOVE, [[-73.94, 40.87], 13.6]); await pg.wait_for_timeout(4000)
            SH = "async(u)=>{const i=new Image();i.src=u;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);const o={};for(const y of [5,40,65,80,120])o[y]=[...x.getImageData(120,y*2,1,1).data].slice(0,3).join();return JSON.stringify(o)}"
            sh = lambda: pg.screenshot(type='png')
            print('BAND', n, 'shot', await pg.evaluate(SH, 'data:image/png;base64,' + base64.b64encode(await sh()).decode()), 'under the finger:', await pg.evaluate("[...document.elementsFromPoint(60,40)].map(e=>e.tagName+'#'+e.id+'.'+(e.className.baseVal??e.className)+' '+Math.round(e.getBoundingClientRect().height)).join(' > ')"))
            await pg.evaluate("document.querySelector('#sheet').style.display='none'"); await pg.wait_for_timeout(500); print('BAND', n, 'no sheet', await pg.evaluate(SH, 'data:image/png;base64,' + base64.b64encode(await sh()).decode())); await ctx.close()
        for n, f in out.items(): await one(n, f)
        await b.close()
asyncio.run(main())
