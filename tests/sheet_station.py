"""With the map moved over a stretch of water, which NOAA station the sheet's current and Slack times come from, and which one is closest (look only)."""
import asyncio, json, sys
from playwright.async_api import async_playwright
from live import open_app
from review_pictures import send
import review_pictures
ARGS = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']
AT = {'harlem-muscota': (-73.9168, 40.8737), 'harlem-207th': (-73.9155, 40.8640), 'roosevelt-east': (-73.9460, 40.7625), 'harlem-willis': (-73.9300, 40.8050), 'rock-dock': (-73.9345, 40.7885)}
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:400,essential:true},{originalEvent:{}})})"
READ = """()=>{const S=window.__mwt.S,t=(s)=>(document.querySelector(s)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),f=S.focus||S.view||S.ref,nm=(a,b)=>Math.hypot((a.lat-b.lat)*60,(a.lon-b.lon)*60*Math.cos(a.lat*Math.PI/180));
  const near=[...S.cst].map(s=>[+nm(f,s).toFixed(2),s.name,s.type]).sort((a,b)=>a[0]-b[0]).slice(0,4);return {title:t('#loc-name'),sub:t('#loc-sub'),at:[f.lat,f.lon],tiles:t('#readings').slice(0,260),near}}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); review_pictures.tag = 'sheet'
        for n, c in AT.items():
            await pg.evaluate(MOVE, [c, 14]); await pg.wait_for_timeout(9000); r = await pg.evaluate(READ); print('SHEET', n, json.dumps(r), flush=True); await send(n, await pg.screenshot(type='jpeg', quality=72))
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(6000); print('FULL', n, (await pg.evaluate("()=>document.querySelector('#sheet').innerText.replace(/\\s+/g,' ')"))[:420], '...', await pg.evaluate("()=>(document.querySelector('#sheet').innerText.match(/[^\\n]*NOAA [^\\n]*\\(([A-Za-z0-9]+)\\)[^\\n]*/g)||[]).slice(0,4).join(' | ')"), flush=True)
            await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1500)
        await b.close()
asyncio.run(main())
