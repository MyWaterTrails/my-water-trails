"""Pictures and measurements of the current arrows at the five review places (Next Round section 04, MWT-042), and of the
Nautical Chart where NOAA gives no depths. Uses the built app with the real street map, NOAA predictions and chart file,
so results change with the time of day. It changes nothing in the app: the "recheck" and "color" pictures try an idea on
the open page only. Usage: python3 tests/arrow_places.py   (needs network; writes tests/out/)"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright

OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
PLACES = {  # map centres [longitude, latitude], on the water
    'brooklyn-bridge-park': [-74.0005, 40.6975], 'hell-gate': [-73.9235, 40.7790], 'roosevelt-island': [-73.9525, 40.7600],
    'harlem-river': [-73.9330, 40.8080], 'east-river': [-73.9720, 40.7300]}
NO_DEPTH = {'gowanus-canal': [-73.9935, 40.6735], 'harlem-river': [-73.9330, 40.8080], 'newtown-creek': [-73.9450, 40.7330]}
AUDIT = "window.__mwt.arrowAudit()"
SETTLED = "(()=>{const m=window.__mwt.getMap();return !!m && m.loaded() && m.areTilesLoaded()})()"
# the next Max Flood, Slack and Max Ebb at the current station nearest a point
EVENTS = """([lon,lat])=>{const S=window.__mwt.S,now=Date.now();let best=null;
  for(const s of S.cst||[]){const e=S.cev[s.id];if(!e||!e.length)continue;const d=Math.hypot((s.lon-lon)*0.758,s.lat-lat);if(!best||d<best.d)best={d,s,e};}
  if(!best)return null;const f=(ty)=>(best.e.find(x=>x.ty===ty&&x.t>now)||{}).t||null;
  return {station:best.s.name,id:best.s.id,flood:f('flood'),slack:f('slack'),ebb:f('ebb')};}"""
AT = """(t)=>{const M=window.__mwt;if(t==null){M.set({t:null,day:0,exact:false});return}let day=0;for(let d=0;d<8;d++)if(t>=M.dayStart(d)&&t<M.dayStart(d+1)){day=d;break}M.set({day,t,exact:false})}"""
# forget the kept placement, so every arrow on screen is placed again at this zoom
RECHECK = """()=>{document.querySelectorAll('.mk.cur').forEach(e=>{delete e.dataset.wz;delete e.dataset.ws});window.__mwt.getMap().fire('idle')}"""

def line(rows):
    n = len(rows); b = [r for r in rows if r['badge']]
    return {'arrows': n, 'crossedLand': sum(r['crossed'] for r in rows), 'arrowMostlyOffWater': sum(r['arrowDry'] > r['arrowPts'] / 2 for r in rows),
            'arrowTouchesLand': sum(r['arrowDry'] > 0 for r in rows), 'badges': len(b), 'badgeMostlyOffWater': sum(r['badgeDry'] > r['badgePts'] / 2 for r in b),
            'farthestMoveMetres': max([r['movedM'] for r in rows] or [0])}

async def settle(pg, ms=1600):
    try: await pg.wait_for_function(SETTLED, timeout=25000)
    except Exception: print('  (map still loading after 25 s)')
    await pg.wait_for_timeout(ms)

async def view(pg, c, z, bearing=0):
    await pg.evaluate("([c,z,b])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:b,padding:{top:0,bottom:0,left:0,right:0}})", [c, z, bearing]); await settle(pg, 2600)

async def main():
    report, bad = {}, []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for tag, w, h in (('phone', 393, 852), ('desktop', 1280, 900)):
            ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if tag == 'phone' else 1, timezone_id='America/New_York')
            pg = await ctx.new_page(); pg.on('pageerror', lambda e: bad.append('page error: ' + str(e)))
            await pg.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await pg.wait_for_timeout(12000)
            if tag == 'phone': await pg.evaluate("window.__mwt.set({sheet:'map'})")
            for name, c in PLACES.items():
                rec = report.setdefault(name, {}).setdefault(tag, {})
                for z in ((12.2, 13.6, 15) if tag == 'phone' else (13.6,)):
                    await view(pg, c, z); rows = await pg.evaluate(AUDIT); rec[f'zoom {z}'] = line(rows)
                    if not rows: bad.append(f'{tag} {name} zoom {z}: no arrows drawn')
                    if z == 13.6: rec['arrows'] = [{k: r[k] for k in ('kind', 'id', 'name', 'movedM', 'crossed', 'arrowDry', 'badgeDry', 'badgePts', 'side', 'tier')} for r in rows]
                    await pg.screenshot(path=OUT / f'{name}-{tag}-z{z}-now.png')
                if tag != 'phone': continue
                await view(pg, c, 13.6); ev = await pg.evaluate(EVENTS, c); rec['reference'] = ev
                for ph in ('flood', 'slack', 'ebb'):
                    if not ev or not ev[ph]: continue
                    await pg.evaluate(AT, ev[ph]); await pg.wait_for_timeout(3000); rec['at ' + ph] = line(await pg.evaluate(AUDIT)); await pg.screenshot(path=OUT / f'{name}-{tag}-z13.6-{ph}.png')
                await pg.evaluate(AT, None); await view(pg, c, 13.6, 45); rec['turned 45 degrees'] = line(await pg.evaluate(AUDIT)); await pg.screenshot(path=OUT / f'{name}-{tag}-z13.6-turned.png')
                # zooming in by less than 0.75 keeps the old placement: compare it with placing again at this zoom
                await view(pg, c, 13.6); await view(pg, c, 14.3); rec['zoom 14.3, placement kept'] = line(await pg.evaluate(AUDIT)); await pg.screenshot(path=OUT / f'{name}-{tag}-z14.3-kept.png')
                await pg.evaluate(RECHECK); await pg.wait_for_timeout(2500); rec['zoom 14.3, placed again'] = line(await pg.evaluate(AUDIT)); await pg.screenshot(path=OUT / f'{name}-{tag}-z14.3-again.png')
            if tag == 'phone':
                await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(5000)
                st = await pg.evaluate("window.__mwt.chartStatus()"); report['chart'] = {'status': st}
                if st != 'ok': bad.append(f'chart: {st}')
                ids = await pg.evaluate("window.__mwt.getMap().getStyle().layers.filter(l=>l.id.startsWith('hc-osm-')&&l.type==='fill'&&l['source-layer']==='water').map(l=>l.id)")
                for name, c in NO_DEPTH.items():
                    await view(pg, c, 14.4); await pg.screenshot(path=OUT / f'chart-{name}-today.png')
                    report['chart'][name] = await pg.evaluate("""()=>{const m=window.__mwt.getMap(),d=(l)=>[...new Set(m.querySourceFeatures('hc-pmt',{sourceLayer:l}).map(f=>f.properties.DRVAL1))].slice(0,12);return {depthAreas:d('depth_area'),dredged:d('dredged'),unsurveyed:m.querySourceFeatures('hc-pmt',{sourceLayer:'unsurveyed'}).length}}""")
                    for key, col in (('gray', '#C5CDD1'),):
                        for i in ids + ['hc-pmt-unsurv']: await pg.evaluate("([i,c])=>window.__mwt.getMap().setPaintProperty(i,'fill-color',c)", [i, col])
                        await pg.wait_for_timeout(1500); await pg.screenshot(path=OUT / f'chart-{name}-{key}.png')
                    for i in ids: await pg.evaluate("([i,c])=>window.__mwt.getMap().setPaintProperty(i,'fill-color',c)", [i, '#D3E8F6'])
                    await pg.evaluate("window.__mwt.getMap().setPaintProperty('hc-pmt-unsurv','fill-color','#D3DFE7')")
            await ctx.close()
        await b.close()
    (OUT / 'arrows.json').write_text(json.dumps(report, indent=1))
    for name, r in report.items():
        for tag, rec in r.items() if name != 'chart' else []:
            for k, v in rec.items():
                if isinstance(v, dict) and 'arrowTouchesLand' in v: print(f'{name} · {tag} · {k}: {json.dumps(v)}')
            print(f'{name} · {tag} · reference station: {json.dumps(rec.get("reference"))}')
    print('chart:', json.dumps(report.get('chart')))
    print('\n'.join('PROBLEM ' + x for x in bad) or 'all pictures taken')
    sys.exit(1 if bad else 0)

asyncio.run(main())
