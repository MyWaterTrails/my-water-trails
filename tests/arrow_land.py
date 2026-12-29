"""No current arrow on land: opens the built app on the real map and looks at every arrow drawn, station and harbor model, over the whole
harbor with New Jersey and up the Hudson to Newburgh and in the Sound to Stamford, in Standard and in Nautical Chart, zoomed out and close up. Each arrow's middle must be on water as that style
draws it. It also moves the map with the street map held back, as on a weak signal: arrows must appear on water, and not move once
the map comes in. Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/arrow_land.py <standard|chart|slow> [part/parts] (needs network)"""
import asyncio, sys
from playwright.async_api import async_playwright
from chart_depth_places import page
from water import WATER, chart_on, jump

AREA = {10.4: [(-73.95, 40.72)], 11.3: [(-74.12, 40.62), (-73.98, 40.62), (-73.84, 40.62), (-74.12, 40.78), (-73.98, 40.78), (-73.84, 40.80)]}
PLACES = {'Hoboken and the Hudson': (-74.0205, 40.7500), 'Edgewater': (-73.9750, 40.8250), 'Jersey City': (-74.0330, 40.7080), 'Newark Bay': (-74.1400, 40.6780),
          'Kill Van Kull': (-74.1050, 40.6460), 'Arthur Kill': (-74.2100, 40.6200), 'Hackensack': (-74.0850, 40.7450), 'Perth Amboy': (-74.2600, 40.5000), 'Raritan Bay': (-74.1700, 40.4650),
          'Red Hook': (-74.0180, 40.6750), 'East River': (-73.9700, 40.7300), 'Hell Gate': (-73.9250, 40.7790), 'Harlem River': (-73.9330, 40.8200), 'Spuyten Duyvil': (-73.9200, 40.8800),
          'Yonkers': (-73.9080, 40.9150), 'Hutchinson River': (-73.8200, 40.8650), 'Throgs Neck': (-73.7950, 40.8000), 'Jamaica Bay': (-73.8400, 40.6100), 'Rockaway Inlet': (-73.9200, 40.5650), 'Coney Island': (-74.0000, 40.5700),
          'Dobbs Ferry': (-73.8850, 41.0150), 'Tappan Zee': (-73.8850, 41.0750), 'Ossining': (-73.9000, 41.1650), 'Haverstraw Bay': (-73.9500, 41.2150), 'Peekskill': (-73.9550, 41.2850),
          'Bear Mountain': (-73.9800, 41.3200), 'West Point': (-73.9550, 41.3850), 'Newburgh and Beacon': (-73.9900, 41.5100),
          'Hempstead Harbor': (-73.6650, 40.8450), 'Manhasset Bay': (-73.7150, 40.8350), 'Rye and Mamaroneck': (-73.6900, 40.9400), 'Greenwich': (-73.6100, 40.9950), 'Cos Cob': (-73.5970, 41.0150), 'Stamford': (-73.5380, 41.0100), 'Oyster Bay': (-73.5150, 40.8950), 'Cold Spring Harbor': (-73.4800, 40.8850), 'Mid Sound': (-73.5500, 40.9600)}
ZOOMS = (12.2, 13.0, 13.7, 14.6, 15.4)
# the middle of every arrow you can see: is it on water in the style that is showing?
LOOK = """(style)=>{const m=window.__mwt.getMap(),b=m.getContainer().getBoundingClientRect(),w=window.__wet[style],out=[];
  for(const e of document.querySelectorAll('.mk.cur')){if(getComputedStyle(e).visibility==='hidden'||e.classList.contains('still')||!e.querySelector('.arw'))continue;const r=e.getBoundingClientRect(),x=r.left+r.width/2-b.left,y=r.top+r.height/2-b.top;
    if(x<4||y<4||x>b.width-4||y>b.height-4)continue;const g=m.unproject([x,y]);out.push({name:(e.getAttribute('aria-label')||'').slice(0,60),model:e.classList.contains('model'),wet:w(x,y),x:Math.round(x),y:Math.round(y),at:[+g.lng.toFixed(5),+g.lat.toFixed(5)],id:e.dataset.mid||e.dataset.html&&e.getAttribute('aria-label')})}return out}"""
READY = "(()=>{const S=window.__mwt.S;return !!(S.model&&S.cst&&S.cst.some(s=>S.cev[s.id]))})()"

async def look(style):
    bad, n, errs = [], [0, 0], []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True); pg.on('pageerror', lambda e: errs.append(str(e)))
        if style == 'chart': await chart_on(pg)
        else: await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_timeout(3000)
        await pg.wait_for_function(READY, timeout=90000)
        views = [('harbor', z, c) for z, cs in AREA.items() for c in cs] + [(name, z, c) for name, c in PLACES.items() for z in ZOOMS]
        if len(sys.argv) > 2: views = views[int(sys.argv[2][0])::int(sys.argv[2][2])]  # 0/4 is the first of four parts that can run side by side
        for name, z, c in views:
            await jump(pg, c, z, 2500)
            await pg.evaluate(WATER + ';0')
            rows = await pg.evaluate(LOOK, 'std' if style == 'standard' else 'chart'); n[0] += sum(not r['model'] for r in rows); n[1] += sum(r['model'] for r in rows)
            dry = [r for r in rows if not r['wet']]; bad += [(name, z, r) for r in dry]; print(f"{style} · {name} · zoom {z}: {len(rows)} arrows, {len(dry)} on land", flush=True)
        await b.close()
    for q in bad: print('ON LAND', *q)
    print(f'{style}: {n[0]} station and {n[1]} harbor model arrows looked at in {len(views)} views, {len(bad)} on land; page errors: {errs or "none"}')
    return bool(bad or errs or min(n) < 15)

# every arrow in view, by its position on the ground, each 100 ms
TRACK = """()=>{const m=window.__mwt.getMap(),b=m.getContainer().getBoundingClientRect();window.__seen={};window.__first=null;const t0=performance.now();clearInterval(window.__tr);
  window.__tr=setInterval(()=>{for(const e of document.querySelectorAll('.mk.cur')){if(getComputedStyle(e).visibility==='hidden'||e.classList.contains('still')||!e.querySelector('.arw'))continue;const r=e.getBoundingClientRect(),x=r.left+r.width/2-b.left,y=r.top+r.height/2-b.top;if(x<4||y<4||x>b.width-4||y>b.height-4)continue;
    const k=e.dataset.mid||(e.getAttribute('aria-label')||'').split(':')[0],o=window.__seen[k]||=[];if(window.__first==null)window.__first=Math.round(performance.now()-t0);const l=o[o.length-1];if(!l||Math.hypot(l[0]-x,l[1]-y)>1.5)o.push([Math.round(x),Math.round(y),Math.round(performance.now()-t0),e.classList.contains('compact')])}},100)}"""

async def slow():
    """The street map takes 6 seconds to come after each move."""
    bad, errs, total, early_all = [], [], 0, 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_function(READY, timeout=90000); hold = {'on': False}
        async def late(route):
            if hold['on']: await asyncio.sleep(6)
            try: await route.continue_()
            except Exception: pass
        await ctx.route(lambda u: 'openfreemap' in u and u.endswith('.pbf') and '/fonts/' not in u, late)
        for name, c, z in [('Hoboken and the Hudson', (-74.0205, 40.75), 12.6), ('Edgewater', (-73.975, 40.825), 13.6), ('Newark Bay', (-74.14, 40.678), 12.6), ('Rockaway Inlet', (-73.92, 40.565), 12.6), ('Hell Gate', (-73.925, 40.779), 13.6), ('Arthur Kill', (-74.21, 40.62), 12.6)]:
            hold['on'] = True
            await pg.evaluate("([c,z])=>{window.__mwt.getMap().jumpTo({center:c,zoom:z,padding:{top:0,bottom:0,left:0,right:0}});(" + TRACK + ")()}", [c, z]); await pg.wait_for_timeout(5000)
            early = await pg.evaluate("Object.keys(window.__seen).length"); hold['on'] = False
            await jump(pg, c, z, 4000); first, seen = await pg.evaluate("[window.__first,window.__seen]"); await pg.evaluate(WATER + ';0'); rows = await pg.evaluate(LOOK, 'std'); total += len(rows)
            moved = {k: v for k, v in seen.items() if len({(q[0], q[1]) for q in v}) > 1 and len({q[3] for q in v}) == 1}; dry = [r for r in rows if not r['wet']]
            print(f'{name}: first arrow after {first} ms, {early} arrows before the street map came, {len(rows)} after; {len(moved)} moved, {len(dry)} on land', flush=True)
            for k, v in moved.items(): print('MOVED', k, v)
            for r in dry: print('ON LAND', name, r)
            bad += list(moved) + dry
            early_all += early
        await b.close()
    if not early_all: bad.append('late'); print('NO ARROW came before the street map')
    print(f'slow street map: {total} arrows, {early_all} of them before the street map, {len(bad)} problems; page errors: {errs or "none"}'); return bool(bad or errs)

if __name__ == '__main__': sys.exit(1 if asyncio.run(slow() if sys.argv[1] == 'slow' else look(sys.argv[1])) else 0)
