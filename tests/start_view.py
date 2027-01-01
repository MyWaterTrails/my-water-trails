"""Where the app starts, on the real map with live NOAA and NWS data. With the intro screen not answered (owner, Dec 28: "Give users the choice"):
the harbor, and a sheet that asks. Skipped before, with no place chosen: the Brooklyn Bridge current station (owner, Dec 28). With one, here Pier 4 Beach: it is a starting view only (owner, Dec 27), the sheet follows the water in the middle of the map, a quick look around asks for one place and not for every place passed, no place's readings show under another's name, land
and water beyond the app's range are handled, and something tapped stays. Usage: python3 tests/start_view.py (needs network)"""
import asyncio, base64, json, pathlib, sys, time, urllib.request
from playwright.async_api import async_playwright
from live import APP, open_app

HUDSON, PARK, LAKE, SEA, UPRIVER = [-74.0060, 40.7690], [-73.9665, 40.7812], [-73.9680, 40.6590], [-73.55, 40.35], [-73.9450, 41.7300]
FAR_SEA = [-73.55, 40.25]  # south of our water picture, which ends at 40.30 N: no name is known there
OUT = pathlib.Path('tests/out/arrows')
bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + (f'  [{seen}]' if seen != '' else ''), flush=True)
    if not good: bad.append(name)
SHEET = """()=>{const M=window.__mwt,S=M.S,p=S.focus||S.view||S.ref,k=p.lat.toFixed(3)+','+p.lon.toFixed(3),v=(g)=>{const e=document.querySelector('#readings [data-go='+g+']');return e?e.innerText.replace(/\\s+/g,' ').trim():''};
  return {name:document.querySelector('#loc-name').textContent,sub:document.querySelector('#loc-sub').textContent,ret:document.querySelector('#c-ret').dataset.state,at:[p.lat,p.lon],kind:S.focus?S.focus.kind:S.view?'view':'start',wx:!!S.wx[k],current:v('current'),wind:v('wind'),tide:v('tide'),weather:v('weather'),t:S.t,day:S.day}}"""
# as a finger does it: the move says that it came from the person
MOVE = "([c,z,ms])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:ms,essential:true},{originalEvent:{}})})"
# every change of the sheet, with whether the new place's own forecast was in when it showed
WATCH = """()=>{const M=window.__mwt,look=()=>{const S=M.S,p=S.focus||S.view||S.ref,k=p.lat.toFixed(3)+','+p.lon.toFixed(3),q=(s)=>(document.querySelector(s)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),o={name:q('#loc-name'),want:p.name,sub:q('#loc-sub'),wantSub:p.sub||'',wx:!!S.wx[k],wind:q('#readings [data-go=wind]')},s=JSON.stringify(o);if(s!==window.__last){window.__last=s;window.__seen.push(o)}requestAnimationFrame(look)};window.__seen=[];if(!window.__on){window.__on=1;look()}}"""

async def shot(pg, name):
    """A picture for the run's files, and a small copy in the log, as text, for a reviewer who can open only the log."""
    OUT.mkdir(parents=True, exist_ok=True); await pg.screenshot(path=OUT / (name + '.png')); t = base64.b64encode(await pg.screenshot(type='jpeg', quality=45, scale='css')).decode()
    for i in range(0, len(t), 4000): print(f'PICTURE {name} {i // 4000:03d} {t[i:i + 4000]}')

ASKS = "()=>{const S=window.__mwt.S,on=(s)=>{const e=document.querySelector(s);return !!e&&e.getClientRects().length>0};return {asks:on('#loc-ask')&&on('#ask-loc')&&on('#ask-enter')&&!on('#readings'),ret:on('#c-ret'),ref:S.ref.id,zoom:window.__mwt.getMap().getZoom(),alerts:Array.isArray(S.alerts)?S.alerts.map(a=>a.event):S.alerts,whole:!!S.alertsAt&&!S.alertsMissed,banner:on('#net')?document.querySelector('#net').innerText:'',gone:Object.keys(S.cgone).map(k=>k+' '+(S.cfail[k]||'')),arrows:document.querySelectorAll('.mk.cur:not(.off)').length}}"

async def nobody_chose(b):
    """The intro screen not answered, after a link to another screen: nothing is read for one, alerts are NWS's own for all the zones, and the sheet follows only once zoomed in."""
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); pg.on('pageerror', lambda e: ok(f'no page error: {e}', False))
    asked = []; pg.on('request', lambda r: asked.append(r.url)); await open_app(pg, 6000, url=APP.replace('#explore', '#settings'), place=False, seen=False); await pg.evaluate("location.hash='#explore'"); await pg.wait_for_timeout(12000); s = await pg.evaluate(ASKS); print(s); OUT.mkdir(parents=True, exist_ok=True); await pg.screenshot(path=OUT / 'start-harbor.png')
    ok('the intro screen not answered: the harbor, with current arrows, and the sheet asks', s['asks'] and s['ref'] == 'harbor' and s['zoom'] == 10 and not s['ret'] and s['arrows'] >= 15, f"{s['arrows']} arrows")
    pts = {u.split('/points/')[1] for u in asked if '/points/' in u}; ok('NWS is asked for no launch', not any('40.7' in x for x in pts) and not [u for u in asked if 'point=' in u and '/alerts/' in u], sorted(pts))
    # the one request for every zone, against NWS asked zone by zone
    one = next(u for u in asked if '/alerts/active' in u); zones = one.split('zone=')[1].split('&')[0].replace('%2C', ',').split(',')
    def nws(z):
        for k in range(3):
            try: return {f['properties']['id'] for f in json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.weather.gov/alerts/active?zone={z}&status=actual', headers={'User-Agent': 'app-test', 'Accept': 'application/geo+json'}), timeout=30))['features']}
            except Exception as e: err = e; time.sleep(3)
        raise err
    try: each = set().union(*[nws(z) for z in zones]); every = nws(','.join(zones))
    except Exception as e: ok('NWS answers this test', False, e); each, every = 0, set()
    app = await pg.evaluate("window.__mwt.S.alerts&&window.__mwt.S.alerts.length")
    s = await pg.evaluate(ASKS); print(s); ok('a notice shows only when something on screen did not load', not s['banner'] or 'Weather alerts' in s['banner'] or 'Coast Guard' in s['banner'] or 'didn’t load' in s['banner'] and bool(s['gone']), [s['banner'], s['gone']])
    ok(f'the alerts for {len(zones)} zones in one request are those of each zone asked by itself', every == each and s['whole'] and app is not None, f'{len(every)} now, {app} in the app: {s["alerts"]}')
    await pg.evaluate(MOVE, [[-73.99, 40.73], 11.2, 400]); await pg.wait_for_timeout(6000); s = await pg.evaluate(ASKS); ok('a look around the whole harbor picks nothing', s['asks'] and s['ref'] == 'harbor', s['zoom'])
    await pg.evaluate(MOVE, [HUDSON, 13.1, 600]); await pg.wait_for_timeout(9000); await loaded(pg); s = await pg.evaluate(SHEET); a = await pg.evaluate(ASKS); print(s); await pg.screenshot(path=OUT / 'start-zoomed-in.png')
    ok('zoomed in, the sheet reads the water there', not a['asks'] and s['name'] == 'Hudson River' and s['wx'] and 'kt' in s['current'] and 'ft' in s['tide'] and not a['ret'], s['name'] + ' · ' + s['sub'])
    await pg.evaluate(MOVE, [HUDSON, 10.6, 600]); await pg.wait_for_timeout(6000); s = await pg.evaluate(ASKS); ok('zoomed out, it asks again', s['asks'], s); await ctx.close()

async def loaded(pg):
    """NOAA now and then answers late: the readings are judged once none of them says Loading, or after 60 seconds."""
    try: await pg.wait_for_function("!/Loading/.test(document.querySelector('#readings').innerText)", timeout=60000)
    except Exception: print('STILL LOADING after 60 s more')

async def skipped_before(b):
    """A later visit with no place chosen: the Brooklyn Bridge current station, with its own readings, no question and no launch marked."""
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); pg.on('pageerror', lambda e: ok(f'no page error: {e}', False))
    await pg.add_init_script("try{localStorage.setItem('mwt14-ref','\"pier-4-beach\"')}catch(e){}")  # a launch kept by an older version: it must not come back
    await open_app(pg, 15000, place=False)
    try: await pg.wait_for_function("!/Loading/.test(document.querySelector('#readings').innerText)", timeout=80000)
    except Exception: print('STILL LOADING after 80 s more')
    s, a = await pg.evaluate(SHEET), await pg.evaluate(ASKS); print(s); await shot(pg, 'start-later-visit')
    ok('a later visit with no place chosen opens at the Brooklyn Bridge current station', s['name'] == 'Brooklyn Bridge' and s['sub'] == 'NOAA current station NYH1920' and s['ret'] == 'at' and a['ref'] == 'NYH1920' and not a['asks'], s['sub'])
    ok('with its four readings', all(any(c.isdigit() for c in s[k]) for k in ('current', 'wind', 'tide', 'weather')), ' | '.join(s[k] for k in ('current', 'wind', 'tide', 'weather')))
    ok('and nothing selected: no launch marked, no ring', await pg.evaluate("document.querySelectorAll('.mk.place.ref,.mk.sel').length") == 0); await ctx.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); await nobody_chose(b); await skipped_before(b); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); pg.on('pageerror', lambda e: bad.append('page error ' + str(e)) or print('FAIL page error', e))
        asked = []; pg.on('request', lambda r: asked.append(r.url) if any(h in r.url for h in ('api.weather.gov', 'tidesandcurrents.noaa.gov', 'open-meteo.com')) else None)
        await open_app(pg, 9000); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(2500); s = await pg.evaluate(SHEET); print(s)
        ok('with Pier 4 Beach chosen the app opens there, with the arrow button off', s['name'] == 'Pier 4 Beach' and s['ret'] == 'at', s['name'])
        await pg.evaluate(WATCH); await pg.evaluate("window.__mwt.set({t:Math.ceil(Date.now()/9e5)*9e5+36e5*3})"); t0 = await pg.evaluate("window.__mwt.S.t")
        await pg.evaluate(MOVE, [HUDSON, 13.1, 600]); await pg.wait_for_timeout(9000); await loaded(pg); s = await pg.evaluate(SHEET); print(s); hud = s
        ok('on the Hudson the sheet reads Hudson River, near a launch', s['name'] == 'Hudson River' and s['sub'].startswith('Near ') and s['ret'] == 'away', s['name'] + ' · ' + s['sub'])
        ok('its own readings came', s['wx'] and 'kt' in s['current'] and 'kt' in s['wind'] and 'ft' in s['tide'], ' | '.join(s[k] for k in ('current', 'wind', 'tide', 'weather')))
        ok('the time you had picked stays', s['t'] == t0)
        ok('no ring or mark is drawn in the middle', await pg.evaluate("document.querySelectorAll('.mk.water,.mk.sel').length") == 0)
        ok('the Pier 4 Beach pin stays on its spot', await pg.evaluate("[...document.querySelectorAll('.mk.place.ref')].length") == 1)
        # a quick look around: 14 moves in about 5 seconds
        n = len(asked); path = [[-74.02 + .012 * i, 40.70 + .008 * i] for i in range(14)]
        for c in path: await pg.evaluate(MOVE, [c, 13.1, 250]); await pg.wait_for_timeout(100)
        mid = asked[n:]; await pg.wait_for_timeout(9000); new = asked[n:]; pts = {u.split('/points/')[1].split('/')[0] for u in new if '/points/' in u}; waves = [u for u in new if 'open-meteo' in u]
        nws, noaa = [u for u in new if '/points/' in u or '/gridpoints/' in u], [u for u in new if 'tidesandcurrents' in u]; print(f'{len(mid)} requests while moving, {len(new)} in all: {len(nws)} to NWS for {len(pts)} place(s) and {sum('weather.gov' in u for u in new) - len(nws)} for alerts and readings by the clock, {len(noaa)} to NOAA, {len(waves)} for waves')
        ok('14 quick moves ask NWS about one place at most', len(pts) <= 1 and len(waves) <= 1 and len(nws) <= 12, f'{len(nws)} NWS requests, places {sorted(pts)}')
        ok('and NOAA only about the stations passed', len(noaa) <= 100, f'{len(noaa)} requests'); s = await pg.evaluate(SHEET); print(s)
        # land in the middle
        await pg.evaluate(MOVE, [PARK, 12.6, 400]); await pg.wait_for_timeout(6000); s = await pg.evaluate(SHEET); print(s)
        ok('with Central Park in the middle, the sheet reads the nearest river, not the lake', s['name'] in ('Hudson River', 'East River', 'Harlem River & Spuyten Duyvil', 'Harlem River'), s['name'] + ' · ' + s['sub']); before = s
        await pg.evaluate(MOVE, [LAKE, 15.6, 400]); await pg.wait_for_timeout(6000); s = await pg.evaluate(SHEET); print(s)
        ok('with no river or bay on screen, the sheet keeps the last water, name and readings together, and says it is not in view', (s['name'], s['sub'], s['at']) == (before['name'], 'Not in view · ' + before['sub'], before['at']), s['name'] + ' · ' + s['sub'])
        for where, c in (('the sea off Long Island', SEA), ('the sea south of our water picture', FAR_SEA), ('the Hudson above the app\'s stations', UPRIVER)):
            await pg.evaluate(MOVE, [c, 12, 400]); await pg.wait_for_timeout(9000); s = await pg.evaluate(SHEET); print(s)
            d = await pg.evaluate("()=>{const S=window.__mwt.S,p=S.view||S.ref;return Math.min(...S.cst.map(s=>Math.hypot((s.lon-p.lon)*45.5,(s.lat-p.lat)*60)))}")
            ok(f'{where}: it has the right name', s['name'] == ('Hudson River' if c is UPRIVER else 'Open water' if c is FAR_SEA else 'Atlantic Ocean'), s['name'])
            ok(f'{where}: the sheet moves there', s['kind'] == 'view' and abs(s['at'][0] - c[1]) < .05, s['name'] + ' · ' + s['sub'])
            ok(f'{where}: no current is borrowed from a far station', d <= 1.5 or not any(ch.isdigit() for ch in s['current']), f"nearest station {d:.1f} nmi, Current reads: {s['current']}")
        seen = await pg.evaluate('window.__seen'); mix = [q for q in seen if (q['name'], q['sub']) == (q['want'], q['wantSub']) and not q['wx'] and any(ch.isdigit() for ch in q['wind'])]; wrong = [q for q in seen if q['name'] != q['want']]
        ok('no place showed a wind reading before its own had come', not mix, f'{len(seen)} changes watched' if not mix else mix[:3])
        # something tapped stays
        await pg.evaluate(MOVE, [HUDSON, 13.6, 400]); await pg.wait_for_timeout(5000); box = await pg.evaluate("(()=>{for(const y of [180,220,260,300,340])for(const x of [90,120,150,180,60]){const e=document.elementFromPoint(x,y);if(e&&e.tagName==='CANVAS')return [x,y]}return null})()")
        await pg.touchscreen.tap(*box); await pg.wait_for_timeout(2500); s = await pg.evaluate(SHEET); print(s); tap = s; ok('a tapped spot on the water is selected, with its ring', s['kind'] == 'water' and await pg.evaluate("document.querySelectorAll('.mk.water,.mk.sel').length") == 1, s['name'])
        await pg.evaluate(MOVE, [[-73.93, 40.60], 12.6, 400]); await pg.wait_for_timeout(5000); s = await pg.evaluate(SHEET); ok('it stays selected while the map moves away', (s['name'], s['at']) == (tap['name'], tap['at']), s['name'])
        await pg.evaluate("document.querySelector('#c-ret').click()"); await pg.wait_for_timeout(4500); s = await pg.evaluate(SHEET); print(s)
        ok('the arrow button returns to Pier 4 Beach, at the same time and day', s['name'] == 'Pier 4 Beach' and s['ret'] == 'at' and s['t'] == t0 and s['day'] == 0, s['name'])
        c = await pg.evaluate("(()=>{const c=window.__mwt.getMap().getCenter();return [c.lng,c.lat]})()"); ok('and so does the map', abs(c[0] + 73.999053) < .002 and abs(c[1] - 40.696713) < .002)
        # a real drag with the mouse
        await pg.mouse.move(120, 420); await pg.mouse.down()
        for i in range(10): await pg.mouse.move(120 + 14 * i, 420 - 30 * i); await pg.wait_for_timeout(30)
        await pg.mouse.up(); await pg.wait_for_timeout(6000); s = await pg.evaluate(SHEET); print(s); ok('dragging the map with a finger or mouse does the same', s['kind'] == 'view' and s['ret'] == 'away', s['name'] + ' · ' + s['sub'])
        await b.close()
    print(f'{len(bad)} failed' if bad else 'all checks passed'); sys.exit(1 if bad else 0)

asyncio.run(main())
