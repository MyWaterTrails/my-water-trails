"""Is every current arrow what NOAA publishes? (MWT-042). Reads speed, direction and position off the arrows the built app
draws, at Now and at the next Max Flood, Slack and Max Ebb at Brooklyn Bridge, and compares them with a separate request to
NOAA (vel_type speed_dir) and with NOAA's harbor model at the nearest cell. Changes nothing in the app.
NOAA gives speed and direction at its main (harmonic) stations for any minute. They are asked for by the minute, so an arrow is held
against NOAA's own value for that very minute: near a Slack the direction turns 20 degrees in 3 minutes, and the closest of the
6-minute rows is then not the value for the time shown (Hell Gate, Dec 28, 1:15 PM). At the others it publishes only Slack and Max,
so this script works out the time between them itself, by NOAA's Table 3 method, from its own request. Any difference fails.
Where NOAA does not answer, a reading is NOT CHECKED: neither right nor wrong. It is asked for again first, and named in the run's summary. A main station is
never held against a speed worked out between Slack and Max: its real curve is no sine, so that differs by tenths of a knot from NOAA's own (Dec 30).
Usage: python3 tests/station_check.py   (needs network)"""
import asyncio, base64, datetime as dt, json, math, os, pathlib, re, sys, time, urllib.parse, urllib.request
from playwright.async_api import async_playwright
from live import open_app

API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'
MODEL = 'https://raw.githubusercontent.com/MyWaterTrails/my-water-trails-data/model-data/nyofs.json'
SETTLED = "(()=>{const m=window.__mwt.getMap();return !!m && m.loaded() && m.areTilesLoaded()})()"
AT = """(t)=>{const M=window.__mwt;if(t==null){M.set({t:null,day:0,exact:false});return}let day=0;for(let d=0;d<8;d++)if(t>=M.dayStart(d)&&t<M.dayStart(d+1)){day=d;break}M.set({day,t,exact:false})}"""
# each arrow as drawn: its label, speed, direction, and how far (metres) it sits from the NOAA position it belongs to. The whole name first: zoomed out, an
# arrow moved off the shore can be nearer to a neighbour with the same first word (Throgs Neck Bridge and Throgs Neck, Dec 28)
# With all of NOAA's stations in, four around Roosevelt Island share a first name, so each arrow carries its station's own number (Dec 29)
READ = """()=>{const M=window.__mwt,m=M.getMap(),box=m.getContainer().getBoundingClientRect(),mpp=40075016.686*Math.cos(40.72*Math.PI/180)/(512*2**m.getZoom());
  const st=(M.S.cst||[]).map(s=>({s,p:m.project([s.lon,s.lat])}));
  return [...document.querySelectorAll('.mk.cur:not(.model)')].map(e=>{const a=e.querySelector('.arw'),l=e.querySelector('.lbl'),r=e.getBoundingClientRect(),x=r.left+r.width/2-box.left,y=r.top+r.height/2-box.top,label=e.getAttribute('aria-label')||'';
    if(!a)return null;const own=label.split(':')[0];let c=e.dataset.id?st.filter(o=>o.s.id===e.dataset.id):[];if(!c.length)c=st.filter(o=>o.s.name.split(',')[0]===own);if(!c.length)c=st.filter(o=>label.startsWith(o.s.name.split(',')[0].slice(0,6)));if(!c.length)c=st;
    const o=c.sort((p,q)=>Math.hypot(p.p.x-x,p.p.y-y)-Math.hypot(q.p.x-x,q.p.y-y))[0];if(!o)return null;
    return {id:o.s.id,label,dir:+a.dataset.dir,turn:+(/rotate.([-0-9.]+)deg/.exec(a.style.transform)||[0,NaN])[1],shape:a.dataset.shape,text:l?l.textContent:'',on:x>0&&y>0&&x<box.width&&y<box.height,movedM:Math.round(Math.hypot(o.p.x-x,o.p.y-y)*mpp)}}).filter(Boolean)}"""
turn = lambda a, b: abs((a - b + 180) % 360 - 180)
iso = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)

def get(url, tries=3):
    for k in range(tries):
        try: return json.load(urllib.request.urlopen(url, timeout=40))
        except Exception as e:
            if k == tries - 1: return {'error': str(e)}
            time.sleep(3)

def misdated(own, events):
    """Does a list of NOAA's speeds {ms: (speed, direction)} not run with its Max times? Now and then every time in one reply is about three hours off
    (Macombs Dam Bridge, Dec 27; Rockaway Inlet Entrance, Dec 30, where it was this test's own reply and the app was right)."""
    n = bad = 0
    for x, kind, v, mean in events or []:
        k = next((x + d for d in (0, 60000, -60000, 120000, -120000, 180000, -180000) if x + d in own), None)
        if kind == 'slack' or v < 0.3 or k is None: continue
        n += 1; bad += abs(own[k][0] - v) > max(0.3, 0.4 * v) or math.cos(math.radians(own[k][1] - float(mean))) <= 0
    return bad > n / 2

RUNS_WITH = {}  # station -> the Slack and Max times that its speeds were held against
def noaa(s, t0):
    """NOAA's own speed and direction for every minute, or None where NOAA only publishes Slack and Max. Held against its Max times first."""
    evs = noaa_events(s, t0)
    q = {'product': 'currents_predictions', 'station': s['id'], 'begin_date': iso(t0).strftime('%Y%m%d'), 'range': '39', 'interval': '1', 'vel_type': 'speed_dir', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
    if s.get('bin') is not None: q['bin'] = s['bin']
    for q['range'] in ('39', '40', '41'):  # a length nobody else asks for: NOAA hands a kept reply of either kind to the next request of that length
        cp = ((get(API + urllib.parse.urlencode(q)) or {}).get('current_predictions') or {}).get('cp')
        if not isinstance(cp, list): return None
        out = {}
        for e in cp:
            try: out[int(dt.datetime.fromisoformat(e['Time'].replace(' ', 'T') + '+00:00').timestamp() * 1000)] = (float(e['Speed']), float(e['Direction']))
            except (KeyError, ValueError, TypeError): pass
        if out and not misdated(out, evs): RUNS_WITH[s['id']] = evs; return out
        if out: print(f"NOAA'S REPLIES DIFFER for {s['name']}: its speeds do not run with its Slack and Max times, so both are asked for again"); evs = noaa_events(s, t0, '97') or evs
    return None

def noaa_events(s, t0, hours='96'):
    """[(ms, kind, speed, direction)] as NOAA publishes them, from a day before t0."""
    q = {'product': 'currents_predictions', 'station': s['id'], 'begin_date': iso(t0 - 86400000).strftime('%Y%m%d'), 'range': hours, 'interval': 'MAX_SLACK', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
    if s.get('bin') is not None: q['bin'] = s['bin']
    cp = ((get(API + urllib.parse.urlencode(q)) or {}).get('current_predictions') or {}).get('cp')
    if not isinstance(cp, list): return None
    return sorted((int(dt.datetime.fromisoformat(e['Time'].replace(' ', 'T') + '+00:00').timestamp() * 1000), e['Type'].lower(), abs(float(e['Velocity_Major'])), e['meanFloodDir'] if e['Type'].lower() == 'flood' else e['meanEbbDir']) for e in cp)

class Answers:
    """What NOAA answered the app itself, from the browser's own traffic. The app's word that a request failed is not enough to call a reading not checked."""
    def __init__(self, pg):
        self.bad = {}; self.tasks = set()
        sid = lambda u: (urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get('station') or [None])[0] if 'datagetter' in u and 'currents_predictions' in u else None
        async def look(r, i, at):
            try: cp = ((await r.json()).get('current_predictions') or {}).get('cp') if r.status < 400 else None
            except Exception: cp = None
            if not cp: self.bad.setdefault(i, []).append(at)
        def answer(r):
            if i := sid(r.url): t = asyncio.ensure_future(look(r, i, time.time())); self.tasks.add(t); t.add_done_callback(self.tasks.discard)
        pg.on('response', answer); pg.on('requestfailed', lambda q: (i := sid(q.url)) and self.bad.setdefault(i, []).append(time.time()))
    def missing(self, i, since): return any(t >= since for t in self.bad.get(i, []))

# stations whose answers for the shown day the app does not have
ERROR = "()=>{const M=window.__mwt,f=M.dayStart(M.S.day);return M.S.cst.filter(s=>['error','loading'].includes(M.S.dload['c'+s.id+'|'+f])).map(s=>s.id)}"

def summary(title, lines):
    """Says in the run's own summary what could not be checked, so a run that passed never reads as if everything was compared."""
    if not lines: return
    print(f'::warning title={title}::{len(lines)} not checked because NOAA did not answer. They are named in the summary.')
    if f := os.environ.get('GITHUB_STEP_SUMMARY'): open(f, 'a').write(f'### {title}: not checked, because NOAA did not answer\n\n' + ''.join(f'- {x}\n' for x in lines[:80]) + '\n')

def between(ev, t):
    """Speed and direction at t between a Slack and a Max (sine curve), 'slack' within 7.5 minutes of one, None if NOAA gives no basis."""
    if any(k == 'slack' and abs(x - t) < 450000 for x, k, _, _ in ev): return 'slack'
    a = [e for e in ev if e[0] <= t]; b = [e for e in ev if e[0] > t]
    if not a or not b: return None
    a, b = a[-1], b[0]; span = b[0] - a[0]
    if (a[1] == 'slack') == (b[1] == 'slack') or span > 9 * 3600000: return None
    peak, part = (b, t - a[0]) if a[1] == 'slack' else (a, b[0] - t)
    return peak[2] * math.sin(math.pi / 2 * part / span), float(peak[3])

def model(M, s, t):
    g, best = M['meta']['grid'], None
    for i, (r, c) in enumerate(M['cells']):
        d = math.hypot((g['ox'] + c * g['dx'] - s['lon']) * 0.758, g['oy'] + r * g['dy'] - s['lat']) * 60
        if best is None or d < best[0]: best = (d, i)
    T = [dt.datetime.strptime(x, '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc).timestamp() * 1000 for x in M['meta']['times']]
    if best[0] > 0.5 or not T[0] <= t <= T[-1]: return None
    k = max(j for j in range(len(T)) if T[j] <= t); k = min(k, len(T) - 2); f = (t - T[k]) / (T[k + 1] - T[k])
    def uv(j): b = M['raw'][j]; return [((b[2 * best[1] + n] + 128) % 256 - 128) * 0.05 for n in (0, 1)]
    a, b = uv(k), uv(k + 1); u, v = [(1 - f) * a[n] + f * b[n] for n in (0, 1)]
    return round(math.hypot(u, v), 2), round(math.degrees(math.atan2(u, v)) % 360), round(best[0], 2)

# stations whose request for the shown day failed, but for those NOAA says it has no predictions for
# stations NOAA did not answer for. Not those it lists as weak and variable (W): it has no predictions for them, so nothing is missing and the app says nothing
FAILED = "()=>{const M=window.__mwt,S=M.S,f=M.dayStart(S.day);return S.cst.filter(s=>s.type!=='W'&&S.dload['c'+s.id+'|'+f]==='error'&&!/not available from the requested station/.test(S.cfail[s.id]||'')).map(s=>s.id+' '+s.name+': '+S.cfail[s.id])}"
# every station the test finds without an arrow: what the app holds for it, and every arrow whose name starts the same way
WHY = """(ids)=>{const M=window.__mwt,S=M.S,m=M.getMap(),box=m.getContainer().getBoundingClientRect(),T=M.S.t??Date.now();return ids.map(id=>{const s=S.cst.find(x=>x.id===id),q=m.project([s.lon,s.lat]),ser=S.cser[id]||[],six=s.name.split(',')[0].slice(0,6);
  return {id,name:s.name,at:[Math.round(q.x),Math.round(q.y)],state:Object.fromEntries(Object.entries(S.dload).filter(([k])=>k.startsWith('c'+id+'|'))),fail:S.cfail[id]||null,gone:S.cgone[id]||null,events:(S.cev[id]||[]).length,series:ser.length,first:ser.length?new Date(ser[0].t).toISOString():null,last:ser.length?new Date(ser[ser.length-1].t).toISOString():null,shown:new Date(T).toISOString(),
    arrows:[...document.querySelectorAll('.mk.cur:not(.model)')].filter(e=>(e.getAttribute('aria-label')||'').startsWith(six)).map(e=>{const r=e.getBoundingClientRect();return [e.getAttribute('aria-label'),e.className.replace(/maplibregl\\S*/g,'').trim(),Math.round(r.left+r.width/2-box.left),Math.round(r.top+r.height/2-box.top)]})}})}"""

async def start(times):
    """Only the first look at the map, on fresh pages: every station has its arrow. Usage: station_check.py start 5"""
    lost = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for n in range(times):
            ctx = await b.new_context(viewport={'width': 900, 'height': 900}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, 12000)
            await pg.evaluate("window.__mwt.set({sheet:'map'})")
            for k in range(6): await pg.evaluate("(c)=>window.__mwt.getMap().jumpTo({center:c,zoom:10,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [-73.97 + k * 0.01, 40.72]); await pg.wait_for_timeout(6000)
            await pg.evaluate(AT, int(time.time() * 1000) // 360000 * 360000); await pg.wait_for_timeout(3500)
            have = {r['id'] for r in await pg.evaluate(READ)}; ids = await pg.evaluate("window.__mwt.S.cst.map(s=>s.id)"); why = await pg.evaluate(WHY, [i for i in ids if i not in have])
            print(f'PAGE {n + 1}: {len(have)} of {len(ids)} stations have an arrow'); [print('  WITHOUT', json.dumps(w)) for w in why]
            await pg.wait_for_timeout(15000); later = {r['id'] for r in await pg.evaluate(READ)}; print('  15 s later:', len(later), 'back:', sorted(later - have), 'gone:', sorted(have - later)); lost += len(later - have); await ctx.close()
        await b.close()
    sys.exit(1 if lost else 0)

async def main():
    errs, unsaid = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 900, 'height': 900}, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); got = Answers(pg); begun, silent, lost = time.time(), {}, {}
        await open_app(pg, 12000)
        async def jump(c, z, ms):
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
            try: await pg.wait_for_function(SETTLED, timeout=15000)
            except Exception: pass
            await pg.wait_for_timeout(ms)
        await pg.evaluate("window.__mwt.set({sheet:'map'})")
        for k in range(6): await jump([-73.97 + k * 0.01, 40.72], 10, 6000)  # each move asks NOAA for up to 30 more stations
        st = {s['id']: s for s in await pg.evaluate("window.__mwt.S.cst||[]")}
        ev = await pg.evaluate("(id)=>{const e=window.__mwt.S.cev[id]||[],n=Date.now(),f=t=>(e.find(x=>x.ty===t&&x.t>n)||{}).t||null;return {flood:f('flood'),slack:f('slack'),ebb:f('ebb')}}", next(i for i, s in st.items() if s['name'].startswith('Brooklyn Bridge')))
        now = int(time.time() * 1000) // 360000 * 360000; times = {'now': now, **{k: v for k, v in ev.items() if v}}
        print('TIMES (UTC):', {k: iso(v).strftime('%b %d %H:%M') for k, v in times.items()})
        seen = {}
        for k, t in times.items():
            await pg.evaluate(AT, t); await pg.wait_for_timeout(3500); t1 = time.time()
            # NOAA can take a while for one station: read the map once every station has its answer. A station still without an arrow then is a fault
            try: await pg.wait_for_function("!Object.values(window.__mwt.S.dload).includes('loading')", timeout=60000)
            except Exception: print('STILL LOADING after a minute:', await pg.evaluate("Object.entries(window.__mwt.S.dload).filter(x=>x[1]==='loading').map(x=>x[0])"))
            # a request NOAA did not answer: the app must say that a station is missing, and asks again after 45 seconds. Its arrow is judged after that
            late = await pg.evaluate(FAILED)
            if late:
                says = await pg.evaluate("(()=>{const e=document.querySelector('#net');return e.hidden?'':e.innerText})()"); print(f'NOT ANSWERED BY NOAA, {k}:', late, '| the app says:', says)
                if 'didn’t load' not in says: unsaid.append(f'{k}: {len(late)} stations failed to load and the app does not say so')
                try: await pg.wait_for_function(f'!({FAILED})().length', timeout=75000)
                except Exception: print('  still not answered:', await pg.evaluate(FAILED))
            if time.time() - t1 > .5: print(f'WAITED {time.time() - t1:.0f} s more for NOAA before reading {k}')
            # an answer is drawn a moment after it comes, longer on a slow machine: read once the number of arrows has stood still for 6 seconds
            count, still = -1, 0
            for _ in range(20):
                await pg.wait_for_timeout(1500); c = len(await pg.evaluate(READ)); still = still + 1 if c == count else 0; count = c
                if still >= 4 and not await pg.evaluate("Object.values(window.__mwt.S.dload).includes('loading')"): break
            print(f'ARROWS {k}: {count}')
            for r in await pg.evaluate(READ): seen.setdefault(r['id'], {})[k] = r
            lost[k] = {i for i in await pg.evaluate(ERROR) if not re.search('not available from the requested station', (await pg.evaluate('i=>window.__mwt.S.cfail[i]', i)) or '')}; silent[k] = {i for i in lost[k] if got.missing(i, begun)}
            for i in lost[k]: seen.setdefault(i, {})  # a station that never got an arrow is judged too: NOAA did not answer the app, or the app is at fault
        await pg.evaluate(AT, None); moved, far = {}, {}
        for z in (10, 11, 12):
            await jump([-73.97, 40.72], z, 4000); d = sorted(r['movedM'] for r in await pg.evaluate(READ) if r['on']); far[z] = d
            print(f'ZOOM {z}: {len(d)} station arrows on the map, drawn {d[len(d) // 2] if d else None} m (middle) and {d[-1] if d else None} m (farthest) from the NOAA position')
        await pg.set_viewport_size({'width': 393, 'height': 600})
        for i in seen:
            await jump([st[i]['lon'], st[i]['lat']], 13.6, 1200)
            moved[i] = next((r for r in await pg.evaluate(READ) if r['id'] == i), None)
        await b.close()
    M = get(MODEL); M['raw'] = [base64.b64decode(x) for x in M['frames']]
    n = slacks = none = 0; dv, dd = [], []; wrong = unsaid; unchecked = []; first = min(times.values()); refs = {i: noaa(st[i], first) for i in seen}
    for wait in (30, 60):  # a main station always has NOAA's own speeds, so none means no answer: asked again
        gone = [i for i in seen if st[i]['type'] == 'H' and not refs[i]]
        if not gone: break
        print(f'NOAA did not answer this test for {len(gone)} main stations, asked again after {wait} s:', gone); time.sleep(wait); refs.update({i: noaa(st[i], first) for i in gone})
    for i, rec in sorted(seen.items(), key=lambda x: st[x[0]]['name']):
        s = st[i]; ref = refs[i]; hevs = RUNS_WITH.get(i) or noaa_events(s, first) or noaa_events(s, first); evs = None if ref or s['type'] == 'H' else hevs; row = []
        for k, t in times.items():
            r = rec.get(k); a = None if not r else (0.0 if r.get('shape') == 'bar' else float(r['text'].replace('<', '').split()[0]), r.get('dir'), r.get('shape'))
            o = None
            if ref: j = min(ref, key=lambda x: abs(x - t)); o = ref[j] if abs(j - t) <= 30000 else None
            m = model(M, s, t); row.append(f'{k}: app {a and (a[0], a[1])} NOAA {o} model {m}')
            if a and a[2] != 'bar' and not turn(r['turn'], a[1]) <= 0.5: wrong.append(f"{s['name']} {k}: drawn at {r['turn']} degrees, label says {a[1]}")
            if not a and i in silent.get(k, ()): unchecked.append(f"{s['name']} {k}: NOAA did not answer the app, which says that a station didn't load"); continue
            if not a and (ref or evs and i in lost.get(k, ())): wrong.append(f"{s['name']} {k}: no arrow, though NOAA publishes a speed")
            if a and not ref and evs: o = between(evs, t)
            if ref and a and a[2] == 'bar':  # within 7.5 minutes of a published Slack the app says Slack, if NOAA's flow at the Slack itself is a quarter knot or less
                near = [x for x, k2, _, _ in (hevs or []) if k2 == 'slack' and abs(x - t) < 450000]
                if near: o = ref[min(ref, key=lambda x: abs(x - near[0]))]
            if ref and a and a[2] != 'bar' and k == 'slack' and any(k2 == 'slack' and abs(x - t) < 450000 for x, k2, _, _ in (hevs or [])): print(f"MOVING AT SLACK {s['name']}: {r['label']} | NOAA {o}")
            if a and o == 'slack': n += 1; slacks += 1; wrong += [f"{s['name']} {k}: app {a[:2]}, NOAA publishes Slack"] if a[2] != 'bar' else []; o = None
            elif a and o:
                n += 1; bar = a[2] == 'bar'
                if (bar and o[0] > 0.3) or (not bar and (abs(a[0] - o[0]) > 0.1 or (o[0] >= 0.3 and turn(a[1], o[1]) > 5))): wrong.append(f"{s['name']} {k}: app {'Slack' if bar else a[:2]}, NOAA {o}")
            elif a and (not ref and s['type'] == 'H' or hevs is None): unchecked.append(f"{s['name']} {k}: NOAA did not answer this test")
            elif a: none += 1; print(f"NOT COMPARED {s['name']} ({i}, {s['type']}) {k}: NOAA gave this test {'no list' if hevs is None else 'nothing near this time'}")
            if not ref: o = None
            if o and m and o[0] >= 0.5: dv.append(m[0] - o[0]); dd.append(turn(m[1], o[1]))
        q = moved.get(i) or {}
        print(f"STATION {i} | {s['name']} | {s['type']} | {s['lat']:.4f},{s['lon']:.4f} | drawn {q.get('movedM')} m from NOAA's position at zoom 13.6 | " + ' | '.join(row))
    print(f'COMPARED {n} readings with NOAA: {len(wrong)} differ. {slacks} are a published Slack. {none} have no published basis. {len(unchecked)} NOT CHECKED, because NOAA did not answer.'); print('\n'.join('  DIFFERS ' + x for x in wrong)); print('\n'.join('  NOT CHECKED ' + x for x in unchecked)); summary('Station arrows beside NOAA', unchecked)
    if n < 100: print(f'TOO LITTLE CHECKED: only {n} readings could be compared, so this run says nothing about the app')
    if dv: dv.sort(); dd.sort(); print(f'MODEL beside stations (NOAA 0.5 kt and over, {len(dv)} readings): middle speed difference {dv[len(dv) // 2]:+.2f} kt, middle direction difference {dd[len(dd) // 2]:.0f} degrees, {sum(x > 45 for x in dd)} over 45 degrees')
    print('page errors:', errs or 'none'); sys.exit(1 if errs or wrong or n < 100 else 0)

if __name__ == "__main__": asyncio.run(start(int((sys.argv[2:] or ['5'])[0])) if sys.argv[1:2] == ['start'] else main())
