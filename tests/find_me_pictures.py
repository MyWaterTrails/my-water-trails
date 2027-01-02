"""Pictures of the map's one button (owner, Dec 31) on the real map with live NOAA data: the target, the arrow, found, and each message. The position is
a made-up one, on a street corner by the Brooklyn Bridge. Writes each picture and all of them in one, a phone wide, to tests/out/arrows.
Usage: python3 tests/find_me_pictures.py (needs network)"""
import asyncio, base64, json, pathlib, sys
from playwright.async_api import async_playwright
from live import APP, open_app
AT = [40.7029, -73.9916]
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1'
PHONE = """(a)=>{const say=(y,n)=>a[0]==='ok'?y({coords:{latitude:a[1],longitude:a[2],accuracy:a[3]},timestamp:Date.now()}):a[0]==='no'&&n({code:a[1],message:''});window.__phone=(x)=>{a=x};
  Object.defineProperty(navigator,'geolocation',{value:{watchPosition(y,n){return setInterval(()=>say(y,n),300)},clearWatch(t){clearInterval(t)},getCurrentPosition(y,n){setTimeout(()=>say(y,n),100)}}})}"""
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z||m.getZoom(),duration:300,essential:true},{originalEvent:{}})})"
OUT = pathlib.Path('tests/out/arrows'); shots = []

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=3, timezone_id='America/New_York', has_touch=True, is_mobile=True, user_agent=IPHONE); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('FAIL page error', e))
        await pg.add_init_script(f'({PHONE})({json.dumps(["ok", *AT, 25])})'); await pg.add_init_script("try{localStorage.setItem('mwt14-base','\"chart\"')}catch(e){}" if 'chart' in sys.argv else '')
        await open_app(pg, 15000, place=False)
        async def take(title, sub, top=0, high=None):
            low = await pg.evaluate("document.querySelector('#sheet').getBoundingClientRect().top"); h = high or low - top + 104
            await pg.screenshot(path=OUT / f'find-{len(shots) + 1}.png'); s = await pg.screenshot(clip={'x': 0, 'y': top, 'width': 393, 'height': h}); shots.append((title, sub, base64.b64encode(s).decode(), h))
            print(title, await pg.evaluate("[document.querySelector('#c-ret').getAttribute('aria-label'),document.querySelector('#loc-name').textContent,document.querySelector('#loc-sub').textContent].join(' | ')"))
        async def say(a, title, sub):
            await pg.evaluate('(a)=>window.__phone(a)', a); await pg.click('#c-ret'); await pg.wait_for_selector('#loc-note:not([hidden])', timeout=20000); await pg.wait_for_timeout(400)
            y = await pg.evaluate("document.querySelector('#loc-note').getBoundingClientRect().top"); await take(title, sub, y - 28, await pg.evaluate("document.querySelector('#loc-note').getBoundingClientRect().height") + 40)
        await take('Nothing picked: the target', 'A tap finds you.')
        await pg.click('#c-ret'); await pg.wait_for_timeout(9000); await take('Found: you and the nearest water', 'With that water’s readings. The target turns blue.')
        near = await pg.evaluate("(()=>{const m=window.__mwt.getMap(),y=m.project([window.__mwt.S.you.lon,window.__mwt.S.you.lat]);return [...document.querySelectorAll('.mk.place')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(Math.hypot(r.left+r.width/2-y.x,r.top+r.height/2-y.y)),e.getAttribute('aria-label')]}).sort((a,b)=>a[0]-b[0]).slice(0,3)})()"); print('nearest pins to You, px:', near)
        await pg.evaluate("(()=>{const m=window.__mwt.getMap(),q=window.__mwt.S.cst.find(s=>/^Brooklyn Bridge/.test(s.name));window.__mwt.set({focus:{kind:'station',id:q.id,name:'Brooklyn Bridge',sub:'NOAA current station '+q.id,lat:q.lat,lon:q.lon}})})()"); await pg.wait_for_timeout(1200)
        await pg.evaluate(MOVE, [[-73.985, 40.7105], 13.6]); await pg.wait_for_timeout(6000); await take('You picked a place and moved the map: the arrow', 'A tap goes back to it.')
        await pg.click('#c-ret'); await pg.wait_for_timeout(4000)
        await say(['no', 1], 'Location is off, or was declined', 'Your words. The map stays where it was.')
        await say(['ok', *AT, 5000], 'Precise Location is off', '')
        await say(['no', 3], 'No position came', '')
        await say(['ok', 42.36, -71.06, 30], 'Too far away', '')
        await say(['no', 1], '', ''); shots.pop(); await pg.click('#loc-note [data-a=how]'); await pg.wait_for_timeout(500)
        r = await pg.evaluate("(()=>{const r=document.querySelector('#dlg').getBoundingClientRect();return [r.top,r.height]})()"); await take('How to turn it on: the steps for the phone in use', '', r[0] - 12, r[1] + 24)
        page = await ctx.new_page(); await page.goto(APP.split('#')[0] + '#settings'); await page.wait_for_timeout(1500)  # for the app's own typeface
        await page.evaluate("""(l)=>{document.body.innerHTML='<main id="all" style="width:393px;background:#fff;color:#153D38;padding:20px 0;font-family:Inter">'+l.map(([t,s,p,h],i)=>`<section style="margin:0 0 24px"><h2 style="font-size:16px;line-height:20px;font-weight:600;margin:0 16px 2px">${i+1}. ${t}</h2>${s?`<p style="font-size:14px;line-height:20px;margin:0 16px;color:#4F636B">${s}</p>`:''}<img src="data:image/png;base64,${p}" style="display:block;width:393px;height:${h}px;margin-top:8px"></section>`).join('')+'</main>';document.documentElement.style.cssText=document.body.style.cssText='height:auto;overflow:visible;background:#fff'}""", shots)
        await page.wait_for_timeout(800); await (await page.query_selector('#all')).screenshot(path=OUT / 'find-all.png'); await b.close()
asyncio.run(main())
