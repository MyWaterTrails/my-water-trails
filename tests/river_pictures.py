"""Pictures only: the river before and after, on the real map. The modeled arrows are drawn over the page here and are not in the app.
Usage: river_pictures.py before|after page.html"""
import asyncio, base64, json, pathlib, sys
from playwright.async_api import async_playwright
SIDE, PAGE = sys.argv[1], pathlib.Path(sys.argv[2]).resolve().as_uri() + '#explore'; sys.argv = sys.argv[:1]
from live import open_app
MOD = json.loads((pathlib.Path(__file__).parent / 'data/modeled.json').read_text()); T = 1798547400000  # Dec 29, 7:30 AM ET
VIEWS = [('low', -73.897, 40.967, 11.1), ('high', -73.965, 41.268, 10.95), ('top', -73.975, 41.437, 11.2)]
DRAW = """(pts)=>{const m=window.__mwt.getMap(),src=document.querySelector('.mk.cur .arw svg'),box=document.querySelector('.maplibregl-canvas-container');const out=[];
 for(const p of pts){if(p.zoom&&m.getZoom()<p.zoom)continue;/* under about 110 px from a station's arrow */const q=m.project([p.lon,p.lat]);if(q.x<20||q.x>innerWidth-20||q.y<30||q.y>innerHeight-60)continue;const size=Math.round(32+14*Math.min(1,p.kt/3.5));const e=document.createElement('div');e.className='mk cur modeled';e.style.cssText=`position:absolute;left:${q.x-size/2}px;top:${q.y-size/2}px;--s:${size}px;z-index:5`;
  e.innerHTML='<span class="arw"></span><span class="lbl" style="height:auto;line-height:15px;padding:3px 9px 4px;text-align:center"></span>';e.firstChild.appendChild(src.cloneNode(true));e.firstChild.style.transform=`rotate(${p.dir}deg)`;const l=e.lastChild;l.innerHTML=`${p.kt.toFixed(1)} ±${p.pm} kt<br><span style="font-weight:500;font-size:11px">Modeled</span>`;box.appendChild(e);
  const s=e.querySelector('svg path').getBoundingClientRect(),o=e.getBoundingClientRect();l.style.top=(s.bottom-o.top)+'px';l.style.left='50%';l.style.transform='translateX(-50%)';if(p.side==='left'){l.style.left=(s.left-o.left-l.offsetWidth+4)+'px';l.style.top=(size/2-l.offsetHeight/2)+'px';l.style.transform='none'}out.push([p.gap,Math.round(q.x),Math.round(q.y),p.kt])}return out}"""
LIST = "()=>[...document.querySelectorAll('.mk.cur')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.x>-10&&r.x<innerWidth&&r.y>0&&r.y<innerHeight}).map(e=>(e.getAttribute('aria-label')||e.innerText)+' @'+Math.round(e.getBoundingClientRect().x)+','+Math.round(e.getBoundingClientRect().y))"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', bypass_csp=True); pg = await ctx.new_page(); await open_app(pg, url=PAGE)
        async def shot(n):
            print('sizes', await pg.evaluate("()=>{const m=window.__mwt.getMap(),c=m.getCanvas(),r=c.getBoundingClientRect();const a=[innerWidth,innerHeight,c.width,c.height,r.top,r.height,m.painter.width,m.painter.height,devicePixelRatio];m.resize();m.redraw();return a}")); await pg.wait_for_timeout(1500)
            d = base64.b64encode(await pg.screenshot(type='jpeg', quality=80)).decode(); print(f'PICTURE {SIDE}-{n} {len(d)}'); [print('P|' + d[i:i + 4000]) for i in range(0, len(d), 4000)]
        go = lambda x, y, z: pg.evaluate("([x,y,z])=>window.__mwt.getMap().easeTo({center:[x,y],zoom:z,duration:100,padding:{top:0,bottom:0,left:0,right:0}},{originalEvent:{}})", [x, y, z])
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_timeout(1000)
        for n, x, y, z in VIEWS:
            await go(x, y, z); await pg.wait_for_timeout(6000); await pg.evaluate("t=>window.__mwt.set({day:0,t,exact:true})", T)
            await pg.wait_for_timeout(14000); print(n, json.dumps(await pg.evaluate(LIST)), flush=True)
            if SIDE == 'after': print(' modeled', await pg.evaluate(DRAW, MOD))
            await shot(n); await pg.evaluate("document.querySelectorAll('.modeled').forEach(e=>e.remove())")
        await pg.evaluate("window.__mwt.set({sheet:'partial',base:'chart'})"); await go(-73.9123, 40.9452, 13); await pg.wait_for_timeout(7000)
        q = await pg.evaluate("()=>{const m=window.__mwt.getMap(),q=m.project([-73.9123,40.9452]),r=m.getContainer().getBoundingClientRect();return [q.x+r.x,q.y+r.y]}"); 
        if q[1] > 330: await go(-73.9123, 40.9452 - (q[1] - 240) * 7.2 / 111000, 13); await pg.wait_for_timeout(3000); q = await pg.evaluate("()=>{const m=window.__mwt.getMap(),q=m.project([-73.9123,40.9452]),r=m.getContainer().getBoundingClientRect();return [q.x+r.x,q.y+r.y]}")
        print('tap', q); await pg.mouse.click(*q); await pg.wait_for_timeout(6000); print(await pg.evaluate("document.querySelector('#loc-name').innerText+' | '+document.querySelector('#loc-sub').innerText+' | '+document.querySelector('#readings').innerText"))
        if SIDE == 'after':
            a = MOD[0]; await pg.evaluate("(a)=>{const e=document.querySelector('#readings [data-go=current]');e.querySelector('.v').innerHTML=a.kt.toFixed(1)+' <small>±'+a.pm+' kt</small>';e.querySelector('.c').innerHTML='<b>Ebb</b> · SSW<br>Modeled'}", a); await pg.evaluate(DRAW, MOD)
        await shot('tile'); await b.close()
asyncio.run(main())
