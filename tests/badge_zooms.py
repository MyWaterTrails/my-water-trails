"""How many current speeds can be read at each zoom, and where arrows go when the map cannot tell water from land
(MWT-042). Real street map and live NOAA predictions; nothing in the app changes. A view with three or more NOAA station
arrows and no readable speed fails, at every zoom. Usage: python3 tests/badge_zooms.py [phone|desktop]   (needs network; writes tests/out/)"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright
from overlap import OVER

OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
PLACES = {'brooklyn-bridge-park': [-74.0005, 40.6975], 'governors-island': [-74.0160, 40.6890], 'east-river': [-73.9720, 40.7300],
          'roosevelt-island': [-73.9525, 40.7600], 'hell-gate': [-73.9235, 40.7790], 'harlem-river': [-73.9330, 40.8080]}
ZOOMS = [10, 11, 12, 12.2, 12.5, 13.6, 15]
SIZES = {'phone': (393, 852), 'desktop': (1280, 900)}
SETTLED = "(()=>{const m=window.__mwt.getMap();return !!m && m.loaded() && m.areTilesLoaded()})()"
# Station arrows whose middle is on the open map (not under the sheet, a control or the navigation), and the speeds among
# them that can be read: shown, on screen, not under the interface, and not covered by a quarter or more by a marker on top.
COUNT = """()=>{const W=innerWidth,H=innerHeight,map=document.querySelector('#map');
  const open=(x,y)=>{if(x<0||y<0||x>W||y>H)return false;const e=document.elementFromPoint(x,y);return !!e&&map.contains(e)};
  const all=[...document.querySelectorAll('.mk.cur:not(.model):not(.off)')].map((e,i)=>{const l=e.querySelector('.lbl'),a=e.querySelector('.arw')||e,r=l&&getComputedStyle(l).display!=='none'?l.getBoundingClientRect():null;
    return {i,z:+(e.style.zIndex||0),sel:e.classList.contains('sel'),a:a.getBoundingClientRect(),r:r&&r.width?r:null,t:l?l.textContent:''}});
  const hit=(r,q)=>Math.max(0,Math.min(r.right,q.right)-Math.max(r.left,q.left))*Math.max(0,Math.min(r.bottom,q.bottom)-Math.max(r.top,q.top));
  const on=all.filter(o=>open((o.a.left+o.a.right)/2,(o.a.top+o.a.bottom)/2));
  const read=on.filter(o=>{if(!o.r||!open((o.r.left+o.r.right)/2,(o.r.top+o.r.bottom)/2)||o.r.left<0||o.r.right>W)return false;
    return !all.some(p=>p!==o&&(p.z>o.z||(p.z===o.z&&p.i>o.i))&&(hit(o.r,p.a)+(p.r?hit(o.r,p.r):0))>o.r.width*o.r.height/4)});
  const s=all.find(o=>o.sel);return {arrows:on.length,readableSpeeds:read.length,speedsCoveredOrCut:on.filter(o=>o.r&&!read.includes(o)).length,selected:s?{speedReadable:read.includes(s),speed:s.r?s.t:null}:null}}"""
SELECT = """()=>{const W=innerWidth/2,H=innerHeight/2,l=[...document.querySelectorAll('.mk.cur:not(.model):not(.off)')].map(e=>{const r=e.getBoundingClientRect();return {e,d:Math.hypot(r.left+r.width/2-W,r.top+r.height/2-H)}}).sort((a,b)=>a.d-b.d)[0];if(l)l.e.click();return l?l.e.getAttribute('aria-label'):null}"""
AUDIT = """()=>{const r=window.__mwt.arrowAudit();return {arrows:r.length,crossedLand:r.filter(x=>x.crossed).length,touchLand:r.filter(x=>x.arrowDry>0).length,mostlyOffWater:r.filter(x=>x.arrowDry>x.arrowPts/2).length}}"""
# place every arrow again; with fail, the map's water lookup throws while it happens, as it would if the query failed
AGAIN = """(fail)=>{const m=window.__mwt.getMap(),q=m.queryRenderedFeatures;document.querySelectorAll('.mk.cur').forEach(e=>{delete e.dataset.wz;delete e.dataset.ws});
  if(fail)m.queryRenderedFeatures=()=>{throw new Error('test: water lookup failed')};m.fire('idle');return new Promise(r=>setTimeout(()=>{m.queryRenderedFeatures=q;r()},1500))}"""

async def view(pg, c, z):
    await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0})", [c, z])
    try: await pg.wait_for_function(SETTLED, timeout=15000)
    except Exception: print('  (map still loading after 15 s)')
    await pg.wait_for_timeout(1800)

async def main():
    only, known, errs, covered, unseen = sys.argv[1:], [], [], [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for tag, (w, h) in SIZES.items():
            if only and tag not in only: continue
            ctx = await b.new_context(viewport={'width': w, 'height': h}, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await pg.wait_for_timeout(12000)
            async def look(name, c, z, state):
                await view(pg, c, z); r = await pg.evaluate(COUNT); fail = r['arrows'] and not r['readableSpeeds']
                print(f"{'NO SPEED TO READ' if fail else 'MEASURED'} · {name} · {tag} · {state} · zoom {z}: {json.dumps(r)}")
                s = r['selected']; print('  selected speed not on the map' if s and not s['speed'] else '', end='\n' if s and not s['speed'] else ''); unseen.extend([f'{tag} zoom {z}'] if s and not s['speed'] and z >= 11 else [])
                if fail and r['arrows'] >= 3 and not state.startswith('expanded'): known.append(f'{name} {tag} {state} zoom {z}')
                for x in ([] if state.startswith('expanded') else await pg.evaluate(OVER)): covered.append(f'{name} {tag} {state} zoom {z}: {x}')
                await pg.screenshot(path=OUT / f"speeds-{name}-{tag}-{state.replace(' ', '-')}-z{z}.png")
            first = 'map' if tag == 'phone' else 'partial'
            await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", first)
            for name, c in PLACES.items():
                for z in ZOOMS: await look(name, c, z, 'full map' if tag == 'phone' else 'side panel')
                if tag != 'phone': continue  # the water check is slow on a large map, and the phone run covers it
                await view(pg, c, 13.6); usual = await pg.evaluate(AUDIT); await pg.evaluate(AGAIN, True); lost = await pg.evaluate(AUDIT); await pg.screenshot(path=OUT / f'water-unknown-{name}-{tag}.png'); await pg.evaluate(AGAIN, False)
                print(f'WATER LOOKUP FAILS · {name} · {tag} · zoom 13.6 · usual: {json.dumps(usual)} · failed: {json.dumps(lost)}')
            for state in (('partial', 'expanded') if tag == 'phone' else ('expanded',)):
                await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", state); await pg.wait_for_timeout(900)
                for z in (12, 13.6): await look('brooklyn-bridge-park', PLACES['brooklyn-bridge-park'], z, state + ' sheet')
            await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", first); await view(pg, PLACES['brooklyn-bridge-park'], 13.6)
            print(f'selected on {tag}:', await pg.evaluate(SELECT)); await pg.wait_for_timeout(1500); await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", first)
            for z in ZOOMS: await look('brooklyn-bridge-park', PLACES['brooklyn-bridge-park'], z, 'station selected')
            await ctx.close()
        await b.close()
    print(f'{len(known)} views have three or more station arrows and no readable speed', known)
    print(f'{len(covered)} speeds cover something or are cut off'); print('\n'.join('  COVERS ' + x for x in covered[:60]))
    print('page errors:', errs or 'none'); print('selected speed missing at zoom 11 or closer:', unseen or 'never'); sys.exit(1 if errs or known or covered or unseen else 0)

asyncio.run(main())
