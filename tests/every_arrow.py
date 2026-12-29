"""Every station arrow close up with NOAA's own position (pink), to see by eye whether it stands in the water its name says (look only)."""
import asyncio, io, subprocess, sys
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pillow'])
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright
from live import open_app
from water import jump
import review_pictures
from review_pictures import ARGS, send
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 700, 'height': 700}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg); review_pictures.tag = 'all'
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard',layers:{...window.__mwt.S.layers,data:false,tides:false,places:false,launches:false,spatial:false}})"); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000)
        st = sorted(await pg.evaluate("window.__mwt.S.cst.map(s=>({id:s.id,name:s.name,ll:[s.lon,s.lat]}))"), key=lambda s: s['ll'][0]); part = int(sys.argv[1]); st = st[part::3]; sheets = []
        for i, s in enumerate(st):
            await jump(pg, s['ll'], 12.8, 1500)
            at = await pg.evaluate("""([id,ll])=>{const m=window.__mwt.getMap(),a=window.__arrows().find(a=>a.k==='cur'&&a.id===id),p=m.project(ll),q=a?m.project(a.at):p,b=m.getContainer().getBoundingClientRect();return [p.x+b.left,p.y+b.top,q.x+b.left,q.y+b.top,!!a&&!a.wait]}""", [s['id'], s['ll']])
            im = Image.open(io.BytesIO(await pg.screenshot())).convert('RGB'); d = ImageDraw.Draw(im); x, y, u, v, on = at; d.line((x, y, u, v), fill='#E5007D', width=2); d.ellipse((x - 4, y - 4, x + 4, y + 4), fill='#E5007D', outline='white')
            t = im.crop((int(x) - 120, int(y) - 100, int(x) + 120, int(y) + 100)); d = ImageDraw.Draw(t); d.rectangle((0, 0, 240, 14), fill='white'); d.text((3, 2), f"{i} {s['name'][:36]}" + ('' if on else ' NONE'), fill='black')
            if i % 20 == 0: sheets.append(Image.new('RGB', (1200, 800), 'white'))
            sheets[-1].paste(t, ((i % 20 % 5) * 240, (i % 20 // 5) * 200)); print(part, i, s['name'], [round(z) for z in at[:4]], flush=True)
        for i, o in enumerate(sheets):
            f = io.BytesIO(); o.save(f, 'JPEG', quality=70); await send(f'{part}-{i}', f.getvalue())
        await b.close()
asyncio.run(main())
