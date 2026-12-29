"""The three Map Type pictures, taken from the app's own maps: the same place and the same crop, without arrows, pins or street names."""
import asyncio, base64, sys
from playwright.async_api import async_playwright
from live import open_app, serve_chart
SPOTS = [('gov', -74.0135, 40.6905, 12.4), ('gov2', -74.0085, 40.694, 13.0), ('piers', -74.0005, 40.6975, 13.4), ('red', -74.014, 40.680, 12.8)]
W, H = 114, 76
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=3, timezone_id='America/New_York'); pg = await ctx.new_page(); await serve_chart(pg); await open_app(pg)
        for base in ('standard', 'satellite', 'chart'):
            await pg.evaluate("b=>window.__mwt.set({base:b,sheet:'map'})", base); await pg.wait_for_timeout(12000 if base != 'standard' else 1500)
            print(base, await pg.evaluate("()=>window.__mwt.getMap().getStyle().layers.filter(l=>l.type==='symbol'&&(l.layout||{}).visibility!=='none').map(l=>l.id).join(' ')"))
            await pg.evaluate("""()=>{const m=window.__mwt.getMap();for(const l of m.getStyle().layers)if(l.type==='symbol'&&l.source==='openmaptiles')m.setLayoutProperty(l.id,'visibility','none');
              if(!document.getElementById('bare')){const s=document.createElement('style');s.id='bare';s.textContent='body>*:not(#app):not(#map):not(main){}.maplibregl-marker,.mk,.maplibregl-control-container{display:none!important}';document.head.append(s)}
              for(const e of document.querySelectorAll('body *'))if(!e.closest('#map')&&!e.querySelector('#map'))e.style.setProperty('visibility','hidden','important')}""")
            for name, x, y, z in SPOTS:
                await pg.evaluate("([x,y,z])=>window.__mwt.getMap().jumpTo({center:[x,y],zoom:z},{originalEvent:{}})", [x, y, z])
                await pg.wait_for_timeout(9000 if base == 'satellite' else 5000)
                r = await pg.evaluate("()=>{const r=document.getElementById('map').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}")
                c = await pg.evaluate("([x,y])=>{const q=window.__mwt.getMap().project([x,y]);return [q.x,q.y]}", [x, y]); box = await pg.evaluate("()=>{const r=document.getElementById('map').getBoundingClientRect();return [r.x,r.y]}")
                d = base64.b64encode(await pg.screenshot(type='png', clip={'x': box[0] + c[0] - W / 2, 'y': box[1] + c[1] - H / 2, 'width': W, 'height': H})).decode(); print('PICTURE', base, name, len(d))
                for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000])
        await b.close()
asyncio.run(main())
