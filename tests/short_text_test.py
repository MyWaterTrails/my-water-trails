"""The full sheet stays light: facts, not sentences (owner, Jan 1, 2027: "the app is light and scannable"). Every line of text it writes itself is at most
LONGEST characters and has no full stop at its end, so that longer wording can't come back unnoticed. Not read: Data, Sources & Glossary, which may have more
depth, the words of NWS and the Coast Guard, and names of places. Made-up answers. Usage: python3 tests/short_text_test.py"""
import asyncio, re, sys
import fixtures as F
from playwright.async_api import async_playwright
LONGEST = 60  # one line on a phone, or just over. To allow a longer one, ask the owner first
OPEN = ['.srcdiff']  # the two-source note (Copy Matrix, Text review Jan 1, line 25): its wording waits on the owner
LINES = """(open)=>{const skip='svg,details#srcacc .srclist,details#srcacc .gloss,.mline>span:not(.sub),.evlist,.across,.swt,.hstrip,[data-place],h1,#x-sub'+open.map(x=>','+x).join('');
  return [...document.querySelectorAll('#exp p,#exp .ks,#exp .kv,#exp .sub,#exp .swsub,#exp .sec .s,#exp .none strong,#exp .none span,#exp .datectx,#exp .readout2,#exp .curmod span,#exp .oneline,#exp .swbuoy>span,#exp .mctx,#exp .counts span,#exp .linkrow>span,#exp summary,#exp h2,#exp h3,#exp td:only-child')]
    .filter(e=>!e.closest(skip)).flatMap(e=>(e.getClientRects().length?e.innerText:e.textContent).split('\\n')).map(s=>s.replace(/\\s+/g,' ').trim()).filter(Boolean)}"""
FAR = {'kind': 'water', 'id': 'far', 'name': 'Off Shinnecock', 'sub': '', 'lat': 40.80, 'lon': -72.45}; OPEN_SEA = {'kind': 'water', 'id': 'sea', 'name': 'Atlantic Ocean', 'sub': '', 'lat': 40.25, 'lon': -73.2}
async def down(pg):  # NOAA, NWS and the wave model all fail
    for u in ('https://api.tidesandcurrents.noaa.gov/**', 'https://api.weather.gov/**', '**/marine-api.open-meteo.com/**'): await pg.route(u, lambda r: r.abort())
VIEWS = [{'day': d, 'atmoTab': t, 'tideView': v, 'weatherView': 'charts'} for d, t, v in ((0, 'wind', 'charts'), (0, 'weather', 'list'), (0, 'precip', 'charts'), (1, 'wind', 'list'), (1, 'weather', 'charts'), (4, 'precip', 'charts'), (40, 'wind', 'charts'))]
CASES = [('the first place', None, None), ('a station with Slack and Max only', None, 'SUB0001'), ('nothing near', None, FAR), ('the open sea', None, OPEN_SEA), ('no answers', down, None)]
async def main():
    bad = []; seen = set()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for name, add, where in CASES:
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await F.install(pg)
            if add: await add(pg)
            await pg.goto(F.BASE + '#explore'); await pg.wait_for_function('window.__mwt', timeout=40000); await pg.wait_for_timeout(3000)
            await pg.evaluate("w=>{const M=window.__mwt,s=typeof w==='string'&&M.S.cst.find(x=>x.id===w);M.set({...(s?{focus:{kind:'station',id:s.id,name:s.name,sub:'',lat:s.lat,lon:s.lon}}:w?{focus:w}:{}),sheet:'expanded'})}", where); await pg.wait_for_timeout(9000 if add else 2500); mine = set()
            for v in VIEWS: await pg.evaluate('v=>window.__mwt.set(v)', v); await pg.wait_for_timeout(1200); mine |= set(await pg.evaluate(LINES, OPEN))
            long = [s for s in mine if len(s) > LONGEST]; stop = [s for s in mine if s.endswith('.')]; seen |= mine
            good = not long and not stop and len(mine) > 15; print('PASS' if good else 'FAIL', f'{name}: {len(mine)} lines, none over {LONGEST} characters or ending in a full stop', '' if good else f'[too long: {long}; full stop: {stop}]', flush=True); bad.extend([] if good else [name]); await ctx.close()
        await b.close()
    for s in sorted(seen, key=len)[-12:]: print(len(s), s)
    print(f'{len(CASES) - len(bad)} of {len(CASES)} passed'); sys.exit(bool(bad))
if __name__ == '__main__': asyncio.run(main())
