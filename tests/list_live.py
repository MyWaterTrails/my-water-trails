"""Look only: today's Tidal List and charts at every place, against NOAA's own list for the stations shown, asked for here. python list_live.py '<New York time>' <day> [part/of] [pic]"""
import asyncio, base64, datetime as dt, json, os, re, sys, time, urllib.request
from playwright.async_api import async_playwright
NY = dt.timezone(dt.timedelta(hours=-5)); now = dt.datetime.fromisoformat(sys.argv[1]).replace(tzinfo=NY); DAY = int(sys.argv[2]); I, N = map(int, sys.argv[3].split('/')); PIC = len(sys.argv) > 4
B = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?units=english&time_zone=lst_ldt&format=json&begin_date=20261229&end_date=20270106'
kept = {}
def get(q):
    if q in kept: return kept[q]
    for i in range(8):
        try:
            d = json.load(urllib.request.urlopen(B + q, timeout=30))
            if 'error' not in d: kept[q] = d; return d
            if i > 2 and 'not available from the requested station' in str(d): kept[q] = {}; return {}
            print('  NOAA said', q[-40:], str(d)[:120])
        except Exception as e: print('  again', e)
        time.sleep(6)
    return {}
T = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=NY); clock = lambda t: t.strftime('%-I:%M %p')
def currents(i, b): return [(T(e['Time']), e['Type'][0], abs(float(e['Velocity_Major'])) if e['Type'] != 'slack' else 0) for e in get(f'&product=currents_predictions&interval=MAX_SLACK&station={i}' + (f'&bin={b}' if b else '')).get('current_predictions', {}).get('cp', []) if e['Type'] in ('slack', 'flood', 'ebb')]
def tides(i): return [(T(e['t']), e['type'], float(e['v'])) for e in get(f'&product=predictions&datum=MLLW&interval=hilo&station={i}').get('predictions', [])]
def wanted(cur, tide):
    d0 = now.replace(hour=0, minute=0) + dt.timedelta(days=DAY); d1 = d0 + dt.timedelta(days=1); every = sorted(cur + tide, key=lambda e: (e[0], e[1] in "HL"))
    if DAY: return [e for e in every if d0 <= e[0] < d1]
    past = [e for e in cur or tide if e[0] <= now][-1][0]; end = max([[e for e in l if e[0] > now][1][0] for l in (cur, tide) if l]); return [e for e in every if past <= e[0] and (e[0] < d1 or e[0] <= end)]
W = {'s': 'Slack', 'f': 'Max Flood', 'e': 'Max Ebb', 'H': 'High', 'L': 'Low'}
def same(rows, want):
    if len(rows) != len(want): return False
    for r, (t, k, v) in zip(rows, want):
        m = re.fullmatch(r'(?:Yesterday )?(\d+:\d\d [AP]M) (Slack|Max Flood|Max Ebb|High|Low)(?: before \w+)? (-?[\d.]+) (?:kt|ft)', r)
        if not m or m[1] != clock(t) or m[2] != W[k] or abs(float(m[3]) - v) > .0501: return False
    return True
ROWS = "[...document.querySelectorAll('#g-tidal .evlist tbody tr')].map(r=>{const td=[...r.children];return (td.length>1?[td[0],td[1],td[3]]:td).map(x=>x.innerText.trim()).join(' ').replace(/\\s+/g,' ')})"
DOTS = "[...document.querySelectorAll('#p-current svg.chart circle title,#p-tide svg.chart circle title')].map(x=>x.textContent)"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); ctx = await b.new_context(viewport={'width': 393, 'height': 1000}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page()
        await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.clock.set_fixed_time(now)
        await pg.goto('file://' + os.getcwd() + '/index.html#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=90000)
        ids = (await pg.evaluate("window.__mwt.placeIds()"))[I::N]; n = ok = okc = none = 0; kinds = {}
        waters = [{'kind': 'water', 'id': f'w{i}', 'name': x, 'sub': '', 'lat': a, 'lon': o} for i, (x, a, o) in enumerate((('Fort Pond Bay', 41.05, -71.96), ('Lake Montauk Inlet', 41.075, -71.935), ('Alpine', 40.95, -73.905), ('Off Shinnecock', 40.8, -72.45)))] if I == 0 else []
        for ref in ids + waters:
            name = ref if isinstance(ref, str) else ref['name']
            await pg.evaluate("([r,d])=>{const M=window.__mwt;typeof r==='string'?M.pick(r):M.set({focus:r});M.set({sheet:'expanded',tideView:'list',day:d,t:null})}", [ref, DAY]); await pg.wait_for_timeout(500)
            s = await pg.evaluate("window.__shown()"); cur = await asyncio.to_thread(currents, *s['cur'][:2]) if s['cur'] else []; tide = await asyncio.to_thread(tides, s['tide'][0]) if s['tide'] else []
            k = ('current' if s['cur'] else 'no current') + ', ' + ('tide' if s['tide'] else 'no tide'); kinds[k] = kinds.get(k, 0) + 1
            if not cur and not tide: none += 1; print('NOTHING FROM NOAA', name, s, (await pg.evaluate("document.querySelector('#g-tidal').innerText")).replace('\n', ' ')[:150]); continue
            want = wanted(cur, tide); good = False
            for _ in range(80):
                all_ = await pg.evaluate(ROWS); rows = [r for r in all_ if not r.startswith(('Now ·', 'Tomorrow ·'))]; good = same(rows, want)
                if good: break
                await pg.wait_for_timeout(500)
            n += 1; ok += good
            if PIC and name in ('pier-4-beach',):
                await pg.wait_for_timeout(600); d = base64.b64encode(await (await pg.query_selector('#g-tidal')).screenshot(type='png')).decode(); print('P|START ' + name)
                for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.05)
            await pg.evaluate("window.__mwt.set({tideView:'charts'})"); await pg.wait_for_timeout(500); d0 = now.replace(hour=0, minute=0) + dt.timedelta(days=DAY)
            dots = sorted(re.sub(r' -?[\d.]+ ft', '', d) for d in await pg.evaluate(DOTS)); on = sorted(f'{W[k]} {clock(t)}' if k in 'HL' else f"{clock(t)} {dict(s='slack', f='flood', e='ebb')[k]}" for t, k, v in cur + tide if d0 <= t < d0 + dt.timedelta(days=1)); c = dots == on; okc += c
            print('same' if good else 'DIFFERENT', '| chart', 'same' if c else 'DIFFERENT', '|', name, '|', (s['cur'] or ['none'])[0], (s['tide'] or ['none'])[0], '|', len(rows), 'rows', '' if good else (all_, [(clock(t), k, v) for t, k, v in want]), '' if c else (dots, on), flush=True)
        print(f"TOTAL {sys.argv[1]} day {DAY}: List as NOAA's at {ok} of {n} places, chart the same events at {okc} of {n}, nothing from NOAA at {none}; {kinds}"); await b.close()
asyncio.run(main())
