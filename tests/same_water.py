"""The sheet and the arrow say the same (MWT-042): the map is moved over a stretch of water, and the sheet's current must be the one the
station's own arrow shows there, never a station's on the other side of land. The name on the sheet must be that water's too, as NOAA's charts have it: until
Dec 31 this check passed while the sheet said "Brooks Lake" at Bayonne Bridge and "Bridge Creek" at Elizabethport.
Real street map, live NOAA times. Usage: python3 tests/same_water.py   (needs network)"""
import asyncio, re, sys
from playwright.async_api import async_playwright
from live import open_app
WATERS = {'West 207th Street Bridge': (-73.9152, 40.8625), 'Broadway Bridge': (-73.9117, 40.8740), 'Henry Hudson Bridge': (-73.9217, 40.8767), 'High Bridge': (-73.9308, 40.8417), 'Macombs Dam Bridge': (-73.9341, 40.8287),
          'Madison Ave. Bridge': (-73.9350, 40.8133), 'Harlem River': (-73.9369, 40.7861), 'Roosevelt Island': (-73.9455, 40.7636), 'Roosevelt Is.': (-73.9499, 40.7667), 'Bayonne Bridge': (-74.1433, 40.6417), 'Beach Channel': (-73.8206, 40.5905),
          'Elizabethport': (-74.1850, 40.6467), 'Statue of Liberty': (-74.0300, 40.6900), 'Manhattan': (-73.9695, 40.7397), 'Riverdale': (-73.9192, 40.8996)}
# the water each of them is in, by NOAA's charts
NAMES = {**dict.fromkeys(['West 207th Street Bridge', 'Broadway Bridge', 'Henry Hudson Bridge', 'High Bridge', 'Macombs Dam Bridge', 'Madison Ave. Bridge', 'Harlem River'], 'Harlem River'), **dict.fromkeys(['Roosevelt Island', 'Roosevelt Is.', 'Manhattan'], 'East River'),
         'Bayonne Bridge': 'Kill Van Kull', 'Beach Channel': 'Jamaica Bay', 'Elizabethport': 'Arthur Kill', 'Statue of Liberty': 'Upper Bay', 'Riverdale': 'Hudson River'}
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:300,essential:true,padding:{top:0,left:0,right:0,bottom:380}},{originalEvent:{}})})"
READ = """()=>{const t=(s)=>(document.querySelector(s)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),m=window.__mwt.getMap(),q=m.project(m.getCenter()),b=m.getContainer().getBoundingClientRect();
  const near=[...document.querySelectorAll('.mk.cur:not(.model)')].map(e=>{const r=e.getBoundingClientRect(),l=e.querySelector('.lbl');return {label:e.getAttribute('aria-label')||'',text:l?l.textContent.trim():'',d:Math.hypot(r.left+r.width/2-b.left-q.x,r.top+r.height/2-b.top-q.y)}}).sort((a,b)=>a.d-b.d)[0];
  return {title:t('#loc-name'),tile:t('#readings [data-go=current]'),near}}"""
async def main():
    bad = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, place=False)
        await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000); await pg.evaluate("window.__mwt.set({sheet:'partial'})")
        for name, c in WATERS.items():
            await pg.evaluate(MOVE, [c, 14.2])
            for _ in range(12):
                await pg.wait_for_timeout(2500); r = await pg.evaluate(READ); n = r['near'] or {'label': '', 'text': '', 'd': 999}; kt = re.search(r'([\d.]+) ?kt', r['tile']); arrow = re.search(r'([\d.]+)', n['text'])
                slack = 'lack' in n['label'] + n['text']; same = ('lack' in r['tile']) if slack else bool(kt and arrow and abs(float(kt[1]) - float(arrow[1])) < 0.11 and 'model' not in r['tile'])
                if same and n['label'].startswith(name) and n['d'] < 100: break
            good = same and n['label'].startswith(name) and n['d'] < 100 and r['title'] == NAMES[name]; bad += not good; print('PASS' if good else 'FAIL', name, '| sheet:', r['title'], '(NOAA: ' + NAMES[name] + ')', '·', r['tile'], '| arrow:', n['label'], n['text'], round(n['d']), 'px from the middle', flush=True)
        await b.close()
    print(bad, 'of', len(WATERS), 'differ'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
