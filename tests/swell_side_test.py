"""Swell & Waves, three things the owner asked for on Jan 1, 2027, in the page itself: the waves measured at the harbor entrance are shown only on the ocean
side, no line under the table says again what the table says, and a number or a dash in the Energy row is level with its label. Which places are on the
ocean side: tests/ocean_waters_test.mjs. Made-up waves and a made-up reading at a fixed time. Usage: python3 tests/swell_side_test.py"""
import os
os.environ['MWT_TEST_NOW'] = '2027-01-01T23:10:00Z'  # 6:10 PM in New York
import asyncio, json, sys
import fixtures as F
from playwright.async_api import async_playwright
N = None
ROW = dict(mixed=([0, 0, 1, 2, N, 3, 12, 25], [3, 4, 8, 9, N, 12, 13, 14]), dashes=([0] * 8, [3] * 8), small=([.4, .1, 9, 12, 20, 25, 25, 25], [3, 2, 11, 12, 13, 14, 14, 14]))
BUOY = dict(ago=20, hFt=2.62, dpd=13, **{'from': 124})
SET = """([p,[H,T],b,day])=>{const M=window.__mwt,S=M.S;M.set({ref:p,focus:null,view:null,day:0,t:null});const d=M.dayStart(0),k=p.lat.toFixed(3)+','+p.lon.toFixed(3),g={waveH:new Map(),waveP:new Map(),waveD:new Map(),swellH:new Map(),swellP:new Map(),swellD:new Map(),windH:new Map()};
 for(let i=0;i<48;i++){const j=Math.floor(i/3)%8;if(H[j]!==null){g.waveH.set(d+i*36e5,H[j]);g.waveP.set(d+i*36e5,T[j])}}S.waves[k]={src:'nws',g,at:{here:true}};S.wavesAt[k]=Date.now()+1e9;
 S.buoy=b&&b.hFt?{t:Date.now()-b.ago*6e4,hFt:b.hFt,dpd:b.dpd,from:b.from,lat:40.369,lon:-73.703}:b;M.set({sheet:'map'});M.set({sheet:'expanded',day})}"""
READ = """()=>{const c=document.querySelector('#g-swell'),mid=(e)=>{const r=document.createRange();r.selectNodeContents(e.firstChild);const b=r.getBoundingClientRect();return {y:(b.top+b.bottom)/2,foot:b.bottom,n:r.getClientRects().length}},
 row=(k)=>{const th=c.querySelectorAll('.swth tr')[k].querySelector('th'),td=[...c.querySelectorAll('.swtd tr')[k].children],y=mid(th).y;return td.map(e=>({off:mid(e).y-y,n:mid(e).n}))},last=[...c.querySelectorAll('.swtd tr:last-child td')];
 return {buoy:[...c.querySelectorAll('.swbuoy:not(.mline)')].map(e=>[...e.children].map(x=>x.textContent.replace(/\\u202f/g,' '))),line:c.querySelectorAll('.wline').length,all:c.textContent,sources:document.querySelector('#exp .srcacc').textContent.replace(/\\u202f/g,' '),
  rows:last.length?[1,2,c.querySelectorAll('.swtd tr').length-1].map(row):null,cells:last.map(e=>e.textContent),
  bars:last.map(e=>{const b=e.querySelector('.eb').getBoundingClientRect(),t=e.getBoundingClientRect();return {gap:b.top-mid(e).y,foot:t.bottom-b.bottom,h:b.height,w:b.width/t.width}}),tall:last.length?last[0].getBoundingClientRect().height:0,wide:document.documentElement.scrollWidth-innerWidth}}"""
PLACES = {p['id']: p for p in json.load(open('src/data/places.json'))}
def place(i): p = PLACES[i]; return dict(kind='place', id=i, name=p['name'], sub=p['waterway'], lat=p['lat'], lon=p['lon'])
def spot(name, lat, lon): return dict(kind='water', id='w' + name, name=name, sub='', lat=lat, lon=lon)
BRIDGE = dict(kind='station', id='NYH1920', name='Brooklyn Bridge', sub='NOAA current station NYH1920', lat=40.7060, lon=-73.9977); ROCK = place('rockaway-point-kayak-launch')
bad = []; count = 0
def ok(name, good, got=''):
    global count; count += 1; print('PASS' if good else 'FAIL', name, '' if good else f'[{str(got)[:500]}]', flush=True); bad.extend([] if good else [name])
def level(r): return all(abs(x['off']) <= 1 and x['n'] == 1 for row in r['rows'] for x in row)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for w in (393, 360):
            ctx = await b.new_context(viewport={'width': w, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); await F.install(pg); ev = pg.evaluate
            await pg.goto(F.BASE + '#explore'); await pg.wait_for_function('window.__mwt&&Object.keys(window.__mwt.S.waves).length', timeout=40000); await ev("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(2000)
            async def read(at, row='mixed', buoy=BUOY, day=0): await ev(SET, [at, ROW[row], buoy, day]); await pg.wait_for_timeout(900); return await ev(READ)
            for row in ROW:
                r = await read(ROCK, row); ok(f'{w}: {row}: every number and dash is level with its label, on one line', level(r) and len(r['cells']) == 8 and r['tall'] == 32 and r['wide'] <= 0, [r['rows'], r['tall']])
                ok(f'{w}: {row}: the colored line stays inside its cell, clear of the number', all(x['gap'] >= 7 and 0 <= x['foot'] <= 4 and x['h'] == 5 and x['w'] > .7 for x in r['bars']), r['bars'])
            ok(f'{w}: the mixed row did hold dashes and numbers', '–' in (await read(ROCK))['cells'] and any('kJ' in c for c in (await read(ROCK))['cells']))
            r = await read(ROCK); ok(f'{w}: Rockaway Point shows what was measured at the harbor entrance, and when', r['buoy'] == [['Waves at the harbor entrance · 5:50 PM', '2.6 ft, 13 s, SE 124°']] and 'NDBC buoy 44065' in r['sources'], r['buoy'])
            r = await read(BRIDGE); ok(f'{w}: Brooklyn Bridge does not, and keeps the reading in Data & Sources', not r['buoy'] and 'harbor entrance' not in r['all'] and 'NDBC buoy 44065' in r['sources'] and 'last reading 5:50 PM' in r['sources'], r['buoy'])
            ok(f'{w}: no line under the table', r['line'] == 0 and 'under 1 ft' not in r['all'] and level(r), r['all'][-300:])
            if w != 393: await ctx.close(); continue
            r = await read(ROCK, day=1); ok('another day has no such reading, and no line under the table', not r['buoy'] and r['line'] == 0, r['buoy'])
            r = await read(ROCK, buoy=dict(BUOY, dpd=None, **{'from': None})); ok('no period and no direction from the buoy: only the height, nothing made up', r['buoy'] == [['Waves at the harbor entrance · 5:50 PM', '2.6 ft']], r['buoy'])
            for what, by in (('the buoy did not answer', False), ('the buoy sent nothing', None), ('the reading is over 3 hours old', dict(BUOY, ago=181))):
                r = await read(ROCK, buoy=by); ok(f'{what}: no line, and the card stays', not r['buoy'] and 'harbor entrance' not in r['all'] and len(r['cells']) == 8, r['buoy'])
            for name, lat, lon in (('Ditch Plains, Montauk', 41.0350, -71.9170), ('Lake Montauk', 41.0650, -71.9300), ('the ocean off Shinnecock', 40.8300, -72.4000)):
                r = await read(spot(name, lat, lon)); ok(f'{name}: another coast gets no New York reading', not r['buoy'] and 'harbor entrance' not in r['all'], r['buoy'])
            await ev(SET, [ROCK, [[N] * 8, [N] * 8], BUOY, 0]); await pg.wait_for_timeout(900); r = await ev(READ); ok('no forecast for the water: the card says so, and the measured line is still there', not r['cells'] and len(r['buoy']) == 1, r['all'][:200])
            ok('no page errors', not errs, errs); await ctx.close()
        await b.close()
    print(f'\n{count - len(bad)} of {count} passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
