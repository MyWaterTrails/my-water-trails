"""Pictures and measurements of the current arrows at the five review places (Next Round section 04, MWT-042) and on the Hudson, drawn
by the built app with the real street map and NOAA predictions, so results change with the time of day. It changes nothing
in the app: the "again" pictures try a fresh placement on the open page only. Usage: python3 tests/arrow_places.py   (needs network; writes tests/out/)"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright
from live import open_app

OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
PLACES = {  # map centres [longitude, latitude], on the water
    'brooklyn-bridge-park': [-74.0005, 40.6975], 'hell-gate': [-73.9235, 40.7790], 'roosevelt-island': [-73.9525, 40.7600],
    'harlem-river': [-73.9330, 40.8080], 'east-river': [-73.9720, 40.7300],
    'hudson': [-74.0205, 40.7500]}  # the Hudson off Hoboken (owner, Dec 27: an arrow stood on land there)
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
            await open_app(pg, 12000)
            if tag == 'phone': await pg.evaluate("window.__mwt.set({sheet:'map'})")
            for name, c in PLACES.items():
                rec = report.setdefault(name, {}).setdefault(tag, {})
                for z in ((12.2, 13.6, 15) if tag == 'phone' else (13.6,)):
                    await view(pg, c, z); rows = await pg.evaluate(AUDIT); rec[f'zoom {z}'] = line(rows)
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
            await ctx.close()
        await b.close()
    (OUT / 'arrows.json').write_text(json.dumps(report, indent=1))
    for name, r in report.items():
        for tag, rec in r.items():
            for k, v in rec.items():
                if isinstance(v, dict) and 'arrowTouchesLand' in v: print(f'{name} · {tag} · {k}: {json.dumps(v)}')
            print(f'{name} · {tag} · reference station: {json.dumps(rec.get("reference"))}')
    print('\n'.join('PROBLEM ' + x for x in bad) or 'all pictures taken')
    sys.exit(1 if bad else 0)

asyncio.run(main())
