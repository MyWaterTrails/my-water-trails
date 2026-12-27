"""Can a browser read NOAA's own speed and direction (vel_type speed_dir), and do its times match the flood and ebb series?
Asks from inside the built app's page, the way the app does, and prints what came back. Fails when no direction can be joined.
Usage: python3 tests/noaa_direction_test.py   (needs network)"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright

ASK = """async(o)=>{const u='https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'+new URLSearchParams({units:'english',time_zone:'gmt',format:'json',application:'MyWaterTrails',product:'currents_predictions',station:o.id,begin_date:o.d,range:'60',interval:'6',...(o.bin!=null?{bin:o.bin}:{}),...(o.dir?{vel_type:'speed_dir'}:{})}),t0=Date.now();
  let r;try{r=await fetch(u)}catch(e){return {error:'fetch: '+e,ms:Date.now()-t0}}
  const s=await r.text(),out={status:r.status,type:r.headers.get('content-type'),ms:Date.now()-t0,length:s.length,start:s.slice(0,330)};
  try{const cp=JSON.parse(s).current_predictions?.cp||[];out.rows=cp.length;out.times=cp.map(e=>e.Time);out.keys=Object.keys(cp[0]||{})}catch(e){out.error='parse: '+e;const k=s.search(/NaN|Infinity/);out.near=k<0?'':s.slice(Math.max(0,k-120),k+60)}
  return out}"""

async def main():
    bad = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(); pg.on('console', lambda m: print('  console:', m.text[:300]) if m.type in ('error', 'warning') else None)
        await pg.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await pg.wait_for_timeout(12000)
        sts = [s for s in await pg.evaluate("window.__mwt.S.cst||[]") if s['type'] == 'H'][:4]
        d = await pg.evaluate("new Date().toISOString().slice(0,10).replace(/-/g,'')")
        for s in sts:
            a, c = [await pg.evaluate(ASK, {'id': s['id'], 'bin': s.get('bin'), 'd': d, 'dir': x}) for x in (False, True)]
            ta, tc = set(a.pop('times', [])), set(c.pop('times', []))
            print(f"{s['name']} ({s['id']}, bin {s.get('bin')})\n  series: {json.dumps(a)}\n  direction: {json.dumps(c)}\n  same times: {len(ta & tc)} of {len(ta)}; first {sorted(ta)[:2]} and {sorted(tc)[:2]}"); bad += not (ta & tc)
        print('app rows with a direction:', await pg.evaluate("Object.entries(window.__mwt.S.cser||{}).slice(0,6).map(([k,v])=>[k,(v||[]).length,(v||[]).filter(e=>e.sp!=null).length])"))
        await b.close()
    sys.exit(1 if bad or not sts else 0)

asyncio.run(main())
