"""The Hudson from the Yonkers line to Newburgh and Beacon, on the real map with live NOAA data, at phone width.
  arrows: every current station there has an arrow, and its speed and direction are NOAA's, on seven dates. The tide stations too.
  depths: at points along the river, the depth area the Nautical Chart paints is the one NOAA's own chart server gives there.
    Run by hand, not with every change: the server can show an older edition than NOAA's own download, which the chart file is made from. On Dec 31, 2026
    it did at the Tappan Zee (US5NYCIH and US5NYCII): sources up to 2021, against the download's edition 6 of September 2026.
With "sound" as the last word it looks at western Long Island Sound instead, from Mamaroneck to Stamford and Oyster Bay.
Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/hudson.py arrows|depths|names [part] [sound]   (needs network)"""
import asyncio, json, random, sys, time, urllib.parse, urllib.request
from playwright.async_api import async_playwright

# Where NOAA gives an Ebb speed and no direction, the app points the arrow the reverse of NOAA's Flood (src/data/noaa.js). These five were checked
# against the river's course on the chart. Any other station that comes to need it fails this check, so that a person checks it the same way.
CHECKED, NEW = {'ACT3681', 'ACT3691', 'ACT3696', 'ACT3711', 'ACT3726'}, set()
def ours(s, pub):
    if not pub: return pub
    fd = next((d for _, k, _, d in pub[0] if k == 'flood' and d is not None), None); lacks = any(k == 'ebb' and d is None for _, k, _, d in pub[0])
    if lacks and s['id'] not in CHECKED: NEW.add(s['name'])
    return [(x, k, v, (fd + 180) % 360 if k == 'ebb' and d is None and fd is not None else d) for x, k, v, d in pub[0]], pub[1]

ARGS = ['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']
SOUND = sys.argv[-1] == 'sound'
if SOUND: sys.argv.pop()
SOUTH, NORTH = 40.95, 41.55
HERE = 's.lat>40.8&&s.lat<41.1&&s.lon>-73.725&&s.lon<-73.425' if SOUND else 's.lat>40.95&&s.lon<-73.8'
# open water and harbors in the Sound: [lat, lon, what the sheet may call it]
SPOTS = [[40.87,-73.735,'Sound|Manhasset'],[40.835,-73.72,'Manhasset'],[40.86,-73.67,'Hempstead'],[40.835,-73.655,'Hempstead'],[40.92,-73.70,'Sound|Mamaroneck'],[40.94,-73.715,'Mamaroneck|Sound'],[40.945,-73.697,'Milton|Sound|Mamaroneck'],[40.93,-73.63,'Sound'],[40.965,-73.655,'Sound'],[40.985,-73.655,'Captain'],
  [41.0,-73.615,'Captain|Greenwich|Sound'],[41.012,-73.602,'Cos Cob|Captain|Greenwich|Sound'],[40.97,-73.60,'Sound'],[40.93,-73.56,'Sound'],[40.905,-73.51,'Oyster|Sound'],[40.879,-73.53,'Oyster'],[40.89,-73.478,'Cold Spring'],[40.985,-73.54,'Sound'],[41.02,-73.537,'Stamford'],[41.03,-73.51,'Westcott|Sound'],
  [41.0,-73.49,'Sound'],[41.03,-73.46,'Sound'],[40.97,-73.46,'Sound'],[40.93,-73.44,'Huntington|Lloyd'],[41.022,-73.495,'Sound'],[40.93,-73.475,'Sound|Lloyd'],[40.915,-73.60,'Sound'],[41.035,-73.485,'Sound|Cove|Goodwives']]
# the river's middle, south to north: [lat, lon, half its width in degrees of longitude]
RIVER = [[40.952,-73.9084,0.0086], [40.9669,-73.9005,0.0095], [40.9818,-73.8963,0.0097], [40.9967,-73.8939,0.0087], [41.0116,-73.8921,0.011], [41.0265,-73.8903,0.0135], [41.0414,-73.8895,0.0157], [41.0563,-73.8948,0.0247], [41.0712,-73.9027,0.0176], [41.0861,-73.8953,0.0224], [41.101,-73.8918,0.0223], [41.1159,-73.8907,0.0219], [41.1308,-73.8872,0.0196], [41.1457,-73.8891,0.0206], [41.1606,-73.8955,0.0247], [41.1755,-73.9193,0.0196], [41.1904,-73.9233,0.0324], [41.2053,-73.9282,0.0342], [41.2202,-73.9399,0.0243], [41.2351,-73.9595,0.0159], [41.25,-73.9718,0.0061], [41.2649,-73.9698,0.0078], [41.2798,-73.9503,0.0137], [41.2947,-73.9534,0.0102], [41.3096,-73.974,0.0037], [41.3245,-73.9815,0.0032], [41.3394,-73.9691,0.0043], [41.3543,-73.9605,0.0039], [41.3692,-73.9578,0.0035], [41.3841,-73.952,0.0041], [41.399,-73.9536,0.0083], [41.4139,-73.9638,0.0067], [41.4288,-73.9751,0.0061], [41.4437,-73.9891,0.01], [41.4586,-73.9993,0.0142], [41.4735,-73.9988,0.0136], [41.4884,-73.998,0.0096], [41.5033,-73.9969,0.008], [41.5182,-73.9957,0.0102], [41.5331,-73.9914,0.0099], [41.548,-73.9848,0.0115]]

def middle(lat):
    for a, b in zip(RIVER, RIVER[1:]):
        if a[0] <= lat <= b[0]: f = (lat - a[0]) / (b[0] - a[0]); return a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])
    return RIVER[0][1:] if lat < RIVER[0][0] else RIVER[-1][1:]

async def arrows():
    sys.argv = sys.argv[:1]
    from day_arrows import HOURS, READ, SET, SETTLED, judge, published, utc
    from live import open_app
    wrong, errs, n, skipped, slow = [], [], 0, 0, 3
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 1000 if SOUND else 393, 'height': 1700}, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await open_app(pg); await pg.evaluate("window.__mwt.set({sheet:'map'})")
        await pg.wait_for_timeout(1500)
        # moved as a finger moves it: until then the app itself brings the map back to where it opened
        await pg.evaluate("window.__mwt.getMap().easeTo({center:__C__,zoom:__Z__,duration:200,padding:{top:0,bottom:0,left:0,right:0}},{originalEvent:{}})".replace('__C__', '[-73.575,40.95]' if SOUND else '[-73.95,41.25]').replace('__Z__', '11' if SOUND else '10')); await pg.wait_for_timeout(1500)
        lat = await pg.evaluate("(()=>{const b=window.__mwt.getMap().getBounds();return [b.getSouth(),b.getNorth()]})()"); print('the map shows', lat)
        if lat[0] > (40.8 if SOUND else 40.95) or lat[1] < (41.1 if SOUND else 41.55): print('the water is not all on the map: nothing is tested'); return True
        try: await pg.wait_for_function(SETTLED, timeout=20000)
        except Exception: pass
        await pg.wait_for_timeout(15000); nodir = {}
        def rated(s, pub, seen, t):
            """judge(), but where NOAA publishes a speed and no direction there is nothing to hold the arrow against: it is counted by itself."""
            if pub[1] is None:
                a = [e for e in pub[0] if e[0] <= t][-1:]; z = [e for e in pub[0] if e[0] > t][:1]; peak = next((e for e in a + z if e[1] != 'slack'), None)
                if peak and peak[3] is None and not any(e[1] == 'slack' and abs(e[0] - t) < 450000 for e in a + z): nodir.setdefault((s['name'], peak[1]), set()).add(bool(seen.get(s['id']))); return 'skip'
            return judge(s, seen.get(s['id']), pub, t)
        st = [s for s in await pg.evaluate("()=>(window.__mwt.S.cst||[]).filter(s=>"+HERE+").map(s=>({id:s.id,bin:s.bin,type:s.type,name:s.name,lat:s.lat,depth:s.depth}))")]
        tide = await pg.evaluate("()=>(window.__mwt.S.tst||[]).filter(s=>"+HERE+").map(s=>s.id+' '+s.name)"); weak = [s['name'] for s in st if s['type'] == 'W']; st = [s for s in st if s['type'] != 'W']; print('NOAA calls these weak and variable and gives no prediction:', weak); print(len(st), 'current stations,', len(tide), 'tide stations:', tide)
        for d in (0, 1, 2, 3, 4, 12, 45):
            t0 = await pg.evaluate("d=>window.__mwt.dayStart(d)", d); pubs = [ours(s, x) for s, x in zip(st, await asyncio.gather(*[asyncio.to_thread(published, s, t0, 1) for s in st]))]; await pg.evaluate(SET, [d, None]); ok = m = 0
            for _ in range(25):  # NOAA is asked for the day when it is picked: read the map once every station has its answer
                await pg.wait_for_timeout(1500)
                if await pg.evaluate("([ids,d])=>{const S=window.__mwt.S,f=window.__mwt.dayStart(d);return ids.every(i=>['ok','error'].includes(S.dload['c'+i+'|'+f]))}", [[s['id'] for s in st], d]): break
            else: print(f'  day {d}: some stations had no answer after 37 s', await pg.evaluate("([ids,d])=>{const S=window.__mwt.S,f=window.__mwt.dayStart(d),b=window.__mwt.getMap().getBounds();return [ids.map(i=>i+' '+S.dload['c'+i+'|'+f]),[b.getSouth(),b.getNorth()]]}", [[s['id'] for s in st], d]))
            for h in HOURS:
                t = int(t0 + h * 3600000) if d else int(time.time() * 1000) // 900000 * 900000 + int(h * 3600000)
                if not d and t > t0 + 86400000: continue
                await pg.evaluate(SET, [d, t]); await pg.wait_for_timeout(500); seen = {r['id']: r for r in await pg.evaluate(READ)}
                for s, pub in zip(st, pubs):
                    if not pub: wrong.append(f"{s['name']}: NOAA did not answer this test"); continue
                    v = rated(s, pub, seen, t)
                    if v and v != 'skip' and slow: slow -= 1; await pg.wait_for_timeout(50000); seen = {r['id']: r for r in await pg.evaluate(READ)}; v = rated(s, pub, seen, t)
                    if v == 'skip': skipped += 1; continue
                    n += 1; m += 1; ok += v is None
                    if v: wrong.append(f"day {d}, {utc(t - 5 * 3600000):%b %d %H:%M} EST, {s['name']}: {v}")
            print(f'DAY {d}: {ok} of {m} right', flush=True)
            if d == 1: print('\n'.join(f"  {s['id']} {s['name']} ({s['type']}, {s['depth']} ft): {[(round(e[2], 2), e[1], e[3]) for e in pub[0][:6]]}" for s, pub in zip(st, pubs) if pub))
        await pg.evaluate("window.__mwt.set({day:0,t:null})"); print('could not load:', {k: v for k, v in (await pg.evaluate("window.__mwt.S.cfail")).items() if k in [s['id'] for s in st]}); await b.close()
    print('NOAA GIVES A SPEED BUT NO DIRECTION for', {k: ('arrow' if True in v else 'no arrow') for k, v in nodir.items()})
    print(f'COMPARED {n} readings with NOAA: {len(wrong)} differ. {skipped} have no published basis. Page errors: {errs or "none"}'); print('\n'.join('  DIFFERS ' + w for w in wrong[:60]))
    if NEW: print('NEW: an Ebb without a direction from NOAA, to be checked against the water\'s course:', NEW)
    return bool(NEW or wrong or errs or any(False in v for v in nodir.values()) or len(st) < (18 if SOUND else 11) or n < 400)

async def names():
    """In the middle of the river the sheet says Hudson River, or the bay's own name, never a creek or pond beside it."""
    from live import open_app
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        for lat, lon, ok in SPOTS if SOUND else []:
            await pg.evaluate("c=>window.__mwt.getMap().easeTo({center:c,zoom:12.5,duration:100},{originalEvent:{}})", [lon, lat]); await pg.wait_for_timeout(1500)
            try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=9000)
            except Exception: pass
            await pg.wait_for_timeout(900); n = await pg.evaluate("[document.querySelector('#loc-name').innerText,document.querySelector('#loc-sub').innerText]"); print(lat, lon, n)
            if not any(k in n[0] for k in ok.split('|')): bad.append((lat, lon, ok, n))
        for lat, lon, w in [] if SOUND else RIVER[int((sys.argv + ['0'])[2])::4]:  # names 0 to names 3: four parts that can run side by side
            for side in (0, -.6, .6):
                await pg.evaluate("c=>window.__mwt.getMap().easeTo({center:c,zoom:12.5,duration:100},{originalEvent:{}})", [lon + side * w, lat]); await pg.wait_for_timeout(1500)
                try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=9000)
                except Exception: pass
                await pg.wait_for_timeout(900); n = await pg.evaluate("[document.querySelector('#loc-name').innerText,document.querySelector('#loc-sub').innerText]"); print(lat, side, n)
                if n[0] not in ('Hudson River', 'Haverstraw Bay', 'Tappan Zee', 'Peekskill Bay', 'Newburgh Bay', 'Cornwall Bay', 'Croton Bay', 'Stony Point Bay', 'Foundry Cove'): bad.append((lat, side, n))
        await b.close()
    print(len(bad), 'wrong', bad); return bool(bad)

ENC = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer'
def ask(path, **q):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(f"{ENC}{path}?{urllib.parse.urlencode({'f': 'json', **q})}", timeout=40))
        except Exception as e: last = e; time.sleep(2)
    return {'error': str(last)}

async def depths():
    from chart_depth_places import page
    from water import jump
    layers = {l['name'].split('.')[-1]: l['id'] for l in ask('')['layers']}; ids = {k: layers[k] for k in ('Depth_Area', 'Dredged_Area') if k in layers} or layers; ids = {k: v for k, v in layers.items() if k.startswith(('Depth_Area', 'Dredged')) and not k.endswith('_line')}; print('NOAA layers', ids)
    def noaa(lon, lat):
        out = []
        for k, i in ids.items():
            j = ask(f'/{i}/query', geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='*', returnGeometry='false')
            if 'features' not in j: return None
            out += [(k, next((v for a, v in f['attributes'].items() if a.upper().endswith('DRVAL1')), None)) for f in j['features']]
        return out
    random.seed(4155); pts = []
    for i in range(24): lat = SOUTH + .004 + (NORTH - SOUTH - .008) * i / 23; c, w = middle(lat); pts.append((round(c + random.uniform(-.95, .95) * w, 6), round(lat, 6)))
    if SOUND: pts = [(round(lon + random.uniform(-.012, .012), 6), round(lat + random.uniform(-.008, .008), 6)) for lat, lon, _ in SPOTS for _ in '12']
    truth = await asyncio.gather(*[asyncio.to_thread(noaa, *q) for q in pts]); print('sample of NOAA:', truth[:3]); wrong, same, dry = [], 0, 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx, pg = await page(b, True)
        for (lon, lat), t in zip(pts, truth):
            await jump(pg, [lon, lat], 15.5, 250)
            r = await pg.evaluate("([lo,la])=>{const m=window.__mwt.getMap(),q=m.project([lo,la]),f=m.queryRenderedFeatures([q.x,q.y]).filter(x=>x.layer.type==='fill'&&/^hc-(pmt|nodepth)/.test(x.layer.id));return f.map(x=>[x.layer.id,x.properties.DRVAL1??null])}", [lon, lat])
            app = [v for k, v in r if k in ('hc-pmt-depth', 'hc-pmt-dredged')]
            if t is None: wrong.append((lat, lon, 'NOAA did not answer')); continue
            ref = [v for _, v in t]
            if not ref and not app: dry += 1; continue
            if app and ref and any(x is not None and y is not None and abs(float(x) - float(y)) < .051 for x in app[:1] for y in ref): same += 1
            else: wrong.append((lat, lon, 'app', r, 'NOAA', t))
        await b.close()
    print(f'{len(pts)} points: {same} show NOAA\'s own depth area, {dry} are land in both, {len(wrong)} differ'); [print('  DIFFERS', w) for w in wrong]; return bool(wrong or same < 12)

if __name__ == '__main__': sys.exit(1 if asyncio.run({'arrows': arrows, 'depths': depths, 'names': names}[sys.argv[1]]()) else 0)
