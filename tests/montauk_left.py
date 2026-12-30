"""What still reads wrong at Montauk, at phone size, and a drawing of the smallest fix for each (look only: the drawing changes the page's words, not the app)."""
import asyncio, pathlib
from playwright.async_api import async_playwright
from live import open_app, serve_chart
import os, review_pictures
from review_pictures import send
from montauk_pics import MOVE, TXT
NEAR = "()=>[...document.querySelectorAll('#exp .card')].find(c=>/Nearby launches/.test(c.textContent))"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); review_pictures.tag = 'left'
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page()
        if os.environ.get('MWT_CHART_FILE'): await serve_chart(pg)
        await open_app(pg, 9000, url=pathlib.Path('index.html').resolve().as_uri() + '#explore', place=False); shot = lambda: pg.screenshot(type='jpeg', quality=78)
        await pg.evaluate("window.__mwt.set({base:'chart',sheet:'partial'})"); await asyncio.sleep(9)
        for _ in range(3): await pg.evaluate(MOVE, [(-71.93, 41.075), 11.2, 380]); await asyncio.sleep(3)
        await asyncio.sleep(10); print('DEPTH LINE NOW:', await pg.evaluate("(()=>{const e=document.querySelector('#depth');return [e.hidden,e.innerText,document.querySelector('#net').hidden,document.querySelector('#net').innerText]})()")); await send('chart-now', await shot())
        await pg.evaluate("(()=>{const e=document.querySelector('#depth');e.querySelector('span').textContent='No chart depths here yet';e.hidden=false})()"); await asyncio.sleep(1); await send('chart-fix', await shot())
        print('SHEET', await pg.evaluate(TXT, '#sheet'))
        await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.evaluate(MOVE, [(-71.93, 41.075), 11.2, 380]); await asyncio.sleep(12); await send('satellite', await shot())
        await pg.evaluate("window.__mwt.set({base:'standard',sheet:'expanded'})"); await asyncio.sleep(12); print('FULL', await pg.evaluate(TXT, '#exp'), flush=True)
        see = f"({NEAR})().scrollIntoView({{block:'center'}})"
        await pg.evaluate(see); await asyncio.sleep(2); await send('near-now', await shot())
        await pg.evaluate(f"(()=>{{const c=({NEAR})();c.querySelectorAll('.linkrow').forEach(e=>e.remove());const h=c.querySelector('h2');h.style.fontSize='20px';c.insertAdjacentHTML('beforeend','<p style=\"margin:8px 0 4px;font-size:14px;line-height:1.45;color:var(--muted)\">None listed within 10 miles yet.</p>')}})()"); await pg.evaluate(see); await asyncio.sleep(1); await send('near-fix', await shot())
        await pg.evaluate("location.hash='notifications-marine'"); await asyncio.sleep(6); await send('notices', await shot()); print('NOTICES', await pg.evaluate(TXT, '#screen'), flush=True)
        # Use my location, standing at Montauk
        c2 = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York', geolocation={'latitude': 41.047, 'longitude': -71.955, 'accuracy': 20}, permissions=['geolocation']); q = await c2.new_page(); await q.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await q.wait_for_selector('#intro[open]', timeout=20000); await q.click('[data-a=locate]'); await asyncio.sleep(12); print('USE MY LOCATION', await q.evaluate(TXT, '#intro'), '|', await q.evaluate("[window.__mwt.S.ref&&window.__mwt.S.ref.name,document.querySelector('#loc-name').textContent,document.querySelector('#loc-sub').textContent]"))
        await b.close()
if __name__ == '__main__': asyncio.run(main())
