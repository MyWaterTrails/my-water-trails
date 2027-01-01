"""The name on the sheet at every NOAA current station, every launch and landing, and some points between, on the real map. It reads the built app in the folder it is run
from, so it can be run in two versions and the names compared. With raw as the last word it also lists what the street map calls the water there.
Usage: python3 tests/water_names_live.py <points.json> <out.json> [raw]   (needs network); points.json is [[what, lat, lon], ...]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from live import open_app
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('idle',()=>r());setTimeout(r,6000);m.jumpTo({center:c,zoom:z,padding:{top:0,left:0,right:0,bottom:0}},{originalEvent:{}})})"
RAW = """(p)=>{const m=window.__mwt.getMap(),s=m.getStyle().sources,src=Object.keys(s).find(k=>s[k].type==='vector'),n=(f)=>f.properties['name:en']||f.properties['name:latin']||f.properties.name,out=[];
  for(const f of m.querySourceFeatures(src,{sourceLayer:'waterway'})){const N=n(f);if(!N)continue;for(const l of f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates)for(const c of l){const d=Math.hypot((c[1]-p[0])*60,(c[0]-p[1])*60*Math.cos(p[0]*Math.PI/180));if(d<.5)out.push([N,f.properties.class,+d.toFixed(2)])}}
  out.sort((a,b)=>a[2]-b[2]);const seen=new Set();return out.filter(x=>!seen.has(x[0])&&seen.add(x[0])).slice(0,4)}"""
async def main():
    P, out = json.load(open(sys.argv[1])), []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, place=False)
        await pg.evaluate("window.__mwt.set({sheet:'map',focus:null})")
        for what, lat, lon in P:
            await pg.evaluate(MOVE, [[lon, lat], 13.8])
            for _ in range(12):  # the sheet follows once the map has stood still
                await pg.wait_for_timeout(400); v = await pg.evaluate("()=>{const v=window.__mwt.S.view;return v&&[v.name,v.sub,v.lat,v.lon]}")
                if v and abs(v[2] - lat) < .004 and abs(v[3] - lon) < .005: break
            out.append([what, lat, lon, v and v[0], v and v[1], await pg.evaluate(RAW, [lat, lon]) if sys.argv[-1] == 'raw' else None])
        await b.close()
    json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=0); print(len(out), 'points read,', sum(1 for o in out if not o[3]), 'without a name')
asyncio.run(main())
