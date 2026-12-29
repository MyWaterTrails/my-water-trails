"""Does the sheet follow the map up the Hudson, in both map styles? Live map, live NOAA and NWS. For a look, not a check yet."""
import asyncio, json, sys
sys.path.insert(0, 'tests')
from live import APP, open_app
from playwright.async_api import async_playwright
STOPS = [('Dyckman', -73.9400, 40.8700), ('Riverdale', -73.9185, 40.9040), ('Yonkers', -73.9095, 40.9350), ('Alpine edge', -73.9060, 40.9500), ('Alpine', -73.9040, 40.9560), ('Alpine north', -73.9000, 40.9700), ('Hastings', -73.8940, 40.9950), ('Dobbs Ferry', -73.8880, 41.0150), ('Tappan Zee', -73.8850, 41.0650)]
MOVE = "([c,z,ms])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:ms,essential:true},{originalEvent:{}})})"
NOW = """()=>{const M=window.__mwt,S=M.S,m=M.getMap(),c=m.getCenter(),q=m.project(c),t=(s)=>document.querySelector(s).textContent;let kinds=[];
  try{const ids=m.getStyle().layers.filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id);kinds=m.queryRenderedFeatures([q.x,q.y],{layers:ids}).map(f=>f.layer.id+':'+(f.properties.class||'')+':'+(f.properties.brunnel||'')+':'+(f.properties.intermittent??''))}catch(e){kinds=[String(e)]}
  return {name:t('#loc-name'),sub:t('#loc-sub'),view:S.view&&[+S.view.lat.toFixed(3),+S.view.lon.toFixed(3)],focus:!!S.focus,place:!!S.place,station:!!S.station,at:[+c.lat.toFixed(3),+c.lng.toFixed(3)],moving:m.isMoving(),street:m.isSourceLoaded('openmaptiles'),kinds,tiles:[...document.querySelectorAll('#readings .reading')].map(e=>e.innerText.replace(/\\s+/g,' ').trim())}}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for base in ('chart', 'standard'):
            ctx = await b.new_context(viewport={'width': 402, 'height': 720}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('PAGE ERROR', e))
            await open_app(pg, 12000, place=False); await pg.evaluate("(b)=>window.__mwt.set({sheet:'partial',base:b})", base); await pg.wait_for_timeout(4000)
            for name, lon, lat in STOPS:
                await pg.evaluate(MOVE, [[lon, lat], 13.6, 500]); s = None
                for k in range(24):
                    await pg.wait_for_timeout(500); s = await pg.evaluate(NOW)
                    if s['view'] and abs(s['view'][0] - lat) < .012: break
                await pg.wait_for_timeout(2500); s = await pg.evaluate(NOW); print(f"{'FOLLOWS' if s['view'] and abs(s['view'][0] - lat) < .012 else 'STAYS  '} {base} {name} after {k * .5 + .5:.1f} s", json.dumps(s))
            # by hand: from Dyckman north with quick drags, then stop
            await pg.evaluate(MOVE, [[-73.94, 40.87], 14.2, 400]); await pg.wait_for_timeout(9000); print('BY HAND from', json.dumps(await pg.evaluate(NOW)))
            for i in range(9):
                await pg.mouse.move(200, 90); await pg.mouse.down()
                for j in range(8): await pg.mouse.move(200 - 6 * j, 90 + 28 * j); await pg.wait_for_timeout(16)
                await pg.mouse.up(); await pg.wait_for_timeout(350)
            for k in range(12): await pg.wait_for_timeout(1000); s = await pg.evaluate(NOW); print(f'  {k + 1} s', s['name'], '|', s['sub'], s['view'], s['at'], s['moving'], s['street'], s['kinds'])
            await ctx.close()
        await b.close()
asyncio.run(main())
