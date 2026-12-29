"""How many arrows a phone shows along the Hudson, Spuyten Duyvil to Newburgh, at Flood and at Ebb, and which stations are missing."""
import asyncio, json, sys, time
from playwright.async_api import async_playwright
sys.argv = sys.argv[:1]
from live import open_app
SPOTS = [('Spuyten Duyvil', -73.93, 40.89), ('Alpine', -73.905, 40.95), ('Dobbs Ferry', -73.887, 41.015), ('Tappan Zee', -73.888, 41.075), ('Ossining', -73.905, 41.15), ('Haverstraw Bay', -73.94, 41.2), ('Peekskill', -73.96, 41.28), ('Highlands', -73.965, 41.37), ('Newburgh', -73.995, 41.48)]
COUNT = """()=>{const top=(document.querySelector('.sheet,#sheet')||{getBoundingClientRect:()=>({top:852})}).getBoundingClientRect().top,o={sta:[],model:0,badge:0,top:Math.round(top)};
 for(const e of document.querySelectorAll('.mk.cur,.mk.model,.cur,.model')){const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;if(!r.width||x<0||x>innerWidth||y<0||y>top)continue;const n=e.getAttribute('aria-label')||'';if(!n)continue;const l=e.querySelector('.lbl');
  if(/harbor model/i.test(n))o.model++;else o.sta.push(n.split(':')[0]);if(l&&getComputedStyle(l).visibility!=='hidden'&&getComputedStyle(l).display!=='none'&&l.getBoundingClientRect().width)o.badge++}return o}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        go = lambda x, y, z: pg.evaluate("([x,y,z])=>window.__mwt.getMap().easeTo({center:[x,y],zoom:z,duration:100},{originalEvent:{}})", [x, y, z])
        for n, x, y in SPOTS: await go(x, y, 11); await pg.wait_for_timeout(4000)  # every station on the way asks NOAA
        ev = await pg.evaluate("()=>{const S=window.__mwt.S;return S.cev['ACT3701']||Object.entries(S.cev).filter(([k])=>S.cst.find(s=>s.id===k&&/Haverstraw/.test(s.name))).map(x=>x[1])[0]}")
        d0 = await pg.evaluate("()=>window.__mwt.dayStart(0)"); pk = {k: next(e['t'] for e in ev if e['ty'] == k and e['t'] > d0 + 3600000) for k in ('flood', 'ebb')}
        for k in ('flood', 'ebb'):
            for n, x, y in SPOTS:
                for z in (11, 12, 13):
                    await go(x, y, z); await pg.evaluate("t=>window.__mwt.set({day:0,t,exact:false})", pk[k]); await pg.wait_for_timeout(2600)
                    try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=8000)
                    except Exception: pass
                    await pg.wait_for_timeout(700); c = await pg.evaluate(COUNT); print(f"{k:5} {n:15} zoom {z}: {len(c['sta'])} station, {c['model']} model, {c['badge']} speeds; sheet at {c['top']}; {c['sta']}", flush=True)
        st = await pg.evaluate("()=>window.__mwt.S.cst.filter(s=>s.lat>40.87&&s.lon<-73.8).map(s=>s.id+' '+s.name+' '+(window.__mwt.S.cev[s.id]?'loaded':'NOT LOADED'))"); print('\n'.join(st)); await b.close()
asyncio.run(main())
