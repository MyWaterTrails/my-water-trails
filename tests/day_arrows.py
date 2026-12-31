"""Is every station arrow there, and right, on every date? (MWT-042) Opens the built app with the live NOAA service at phone size, taps
each date in the row and picks two from the calendar, and at several hours of each compares every station arrow with a separate
request to NOAA: none missing, speed within 0.1 kt, direction within 5 degrees. Added Dec 27, when later dates showed 1 arrow of 56.
Where NOAA does not answer the app or this test, a reading is NOT CHECKED: neither right nor wrong, and named in the run's summary (Dec 30).
Usage: python3 tests/day_arrows.py [path to index.html]   (needs network)"""
import asyncio, datetime as dt, math, pathlib, sys, time, urllib.parse
from playwright.async_api import async_playwright
from live import open_app
from station_check import API, ERROR, READ, SETTLED, Answers, between, get, misdated, summary, turn

PAGE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'index.html').resolve().as_uri() + '#explore'
OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
STATIONS = "()=>(window.__mwt.S.cst||[]).filter(s=>window.__mwt.S.cev[s.id]).map(s=>({id:s.id,bin:s.bin,type:s.type,name:s.name}))"
VIEW = "()=>{const M=window.__mwt,b=M.getMap().getBounds();return (M.S.cst||[]).filter(s=>b.contains([s.lon,s.lat])).map(s=>s.id)}"
COUNT = "()=>({st:document.querySelectorAll('.mk.cur:not(.model)').length,model:document.querySelectorAll('.mk.cur.model:not(.still)').length})"
SET = "([day,t])=>window.__mwt.set({day,t,exact:false})"
HOURS = (0.25, 3, 6, 9, 12, 15, 18, 21, 23.75); CALENDAR = (12, 45)
utc = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)
ms = lambda s: int(dt.datetime.fromisoformat(s.replace(' ', 'T') + '+00:00').timestamp() * 1000)

def ask(s, t0, hours, **more):
    q = {'product': 'currents_predictions', 'station': s['id'], 'begin_date': utc(t0).strftime('%Y%m%d'), 'range': str(hours), 'units': 'english', 'time_zone': 'gmt', 'format': 'json', **more}
    if s['bin'] is not None: q['bin'] = s['bin']
    cp = ((get(API + urllib.parse.urlencode(q)) or {}).get('current_predictions') or {}).get('cp')
    return cp if isinstance(cp, list) else None

ODD = []
def same(a, b, t0, days):
    cut = lambda l: [(x, k) for x, k, _, _ in l if t0 - 43200000 < x < t0 + (days + 1) * 86400000 + 43200000]; a, b = cut(a), cut(b)
    return len(a) == len(b) and all(p[1] == q[1] and abs(p[0] - q[0]) <= 420000 for p, q in zip(a, b))

def published(s, t0, days):
    """What NOAA publishes from t0: every Slack and Max, and for its main stations speed and direction every 6 minutes."""
    lists, ser = [], None  # asked with two lengths, and a third time when they differ: once in a few thousand replies every time is hours off
    for more in (72, 73, 74):
        ev = ask(s, t0 - 86400000, 24 * days + more, interval='MAX_SLACK')
        if ev: lists.append(sorted((ms(e['Time']), e['Type'].lower(), abs(float(e['Velocity_Major'])), e['meanFloodDir'] if e['Type'].lower() == 'flood' else e['meanEbbDir']) for e in ev))
        if len(lists) > 1 and any(same(lists[-1], l, t0, days) for l in lists[:-1]): break
    if len(lists) > 1 and not all(same(lists[0], l, t0, days) for l in lists):
        ODD.append(s['name']); print(f"  NOAA SENT DIFFERENT TIMES for {s['name']}:"); print('\n'.join('    ' + ' '.join(f'{utc(x):%d %H:%M} {k} {v:.2f}' for x, k, v, _ in l[:9]) for l in lists))
    if not lists: return None
    ev = lists[-1]
    if s['type'] == 'H':  # its speeds are NOAA's own or none: worked out between Slack and Max they differ by tenths of a knot
        for extra in (13, 14, 15):  # lengths nobody else asks for: NOAA hands a kept reply of either kind to the next request of that length
            cp = ask(s, t0, 24 * days + extra, interval='6', vel_type='speed_dir')
            if cp and 'Speed' in cp[0]: ser = {ms(e['Time']): (float(e['Speed']), float(e['Direction'])) for e in cp if e.get('Speed') not in (None, '')}
            if ser and misdated(ser, ev): print(f"NOAA'S REPLIES DIFFER for {s['name']}: its speeds do not run with its Slack and Max times, so they are asked for again"); ser = None
            if ser: break
    return ev, ser

def judge(s, r, pub, t):
    """None where the arrow is right, a sentence where it is not, 'skip' where NOAA gives no basis for a speed."""
    ev, ser = pub; near = [x for x, k, _, _ in ev if k == 'slack' and abs(x - t) < 450000]
    def flow(x):  # between two of NOAA's 6-minute values, as an arrow: the app does the same
        a, z = (max((k for k in ser if k <= x), default=None), min((k for k in ser if k >= x), default=None)) if ser else (None, None)
        if a is None or z is None or z - a > 361000: return None
        f = (x - a) / (z - a) if z > a else 0; u, v = [(1 - f) * ser[a][0] * g(math.radians(ser[a][1])) + f * ser[z][0] * g(math.radians(ser[z][1])) for g in (math.sin, math.cos)]
        return round(math.hypot(u, v), 3), round(math.degrees(math.atan2(u, v)) % 360, 1)
    if s['type'] == 'H' and ser is None: return 'unanswered'
    want = flow(t) or between(ev, t)
    if want is None: return 'skip'
    if not r: return 'no arrow'
    bar = r['shape'] == 'bar'; kt = 0.0 if bar else float(r['text'].replace('<', '').split()[0])
    if near and (not flow(near[0]) or flow(near[0])[0] <= 0.25): return None if bar else f'says {kt} kt, NOAA publishes Slack'
    if want == 'slack': return None
    if bar: return None if want[0] <= 0.3 else f'says Slack, NOAA {want}'
    return None if abs(kt - want[0]) <= 0.1 and (want[0] < 0.3 or turn(r['dir'], want[1]) <= 5) else f"says {kt} kt toward {r['dir']:.0f}, NOAA {want}"

async def main():
    errs, wrong, late, unchecked, waits, n, skipped = [], [], [], [], 6, 0, 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def page():
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            return await open_app(pg, url=PAGE)
        async def jump(pg, c, z, wait):
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z})", [c, z])
            try: await pg.wait_for_function(SETTLED, timeout=15000)
            except Exception: pass
            await pg.wait_for_timeout(wait)
        async def pick(pg, d):  # the date button itself for the row, what the calendar does for a date further out; then how long the arrows take
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1000); t0 = time.time()
            if d < 5: await pg.locator(f'[data-day="{d}"]').first.click()
            else: await pg.evaluate(SET, [d, None])
            await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(150); first = (await pg.evaluate(COUNT))['st']; best, at = first, 0
            while time.time() - t0 < 40:
                c = (await pg.evaluate(COUNT))['st']
                if c > best: best, at = c, time.time() - t0
                if time.time() - t0 - at > 9: break
                await pg.wait_for_timeout(250)
            return first, best, round(at, 1)

        # one look at the whole harbor, without moving the map: all its stations load, 30 at a time
        pg = await page(); got_from = Answers(pg); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await jump(pg, [-73.99, 40.70], 10.6, 45000); v = await pg.evaluate(VIEW); got = {s['id'] for s in await pg.evaluate(STATIONS)}; still = f'{len([i for i in v if i in got])} of the {len(v)} in view'
        wrong += [f'{len(set(v) - got)} stations in view never loaded'] if set(v) - got else []
        for k in range(8): await jump(pg, [-74.03 + (k % 4) * 0.03, 40.66 + (k // 4) * 0.1], 10, 5000)
        await jump(pg, [-73.99, 40.70], 10, 8000); st = await pg.evaluate(STATIONS); print(f"STATIONS: {still} loaded without moving the map, {len(st)} after moving around, {sum(s['type'] == 'H' for s in st)} main")
        mdl = await pg.evaluate("()=>{const m=window.__mwt.S.model;return m?m.tt.at(-1):null}"); print('HARBOR MODEL ends (UTC):', mdl and utc(mdl).strftime('%b %d %H:%M'))
        base = await pg.evaluate("window.__mwt.dayStart(0)"); pubs = {}
        for d0, days, group in ((0, 6, 'row'), *((c, 1, c) for c in CALENDAR)):
            t0 = await pg.evaluate("d=>window.__mwt.dayStart(d)", d0)
            for s in st: pubs[(s['id'], group)] = published(s, t0, days)
        for wait in (30, 60):  # NOAA now and then answers nothing for a minute: that says nothing about the app, so it is asked again
            gone = [k for k, v in pubs.items() if v is None or (v[1] is None and next(s for s in st if s['id'] == k[0])['type'] == 'H')]
            if not gone: break
            print(f'  NOAA gave no full answer for {len(gone)} of {len(pubs)} questions, asked again after {wait} s'); await pg.wait_for_timeout(wait * 1000)
            for sid, g in gone: s = next(x for x in st if x['id'] == sid); pubs[(sid, g)] = published(s, await pg.evaluate("d=>window.__mwt.dayStart(d)", 0 if g == 'row' else g), 6 if g == 'row' else 1) or pubs[(sid, g)]
        lost = [s['name'] for s in st if any(pubs[(s['id'], g)] is None for g in ('row', *CALENDAR))]; print('NOAA did not answer the comparison for', len(lost), lost)
        view = await pg.evaluate(VIEW); every = st; st = [s for s in st if s['id'] in view]; print(f'IN VIEW at zoom 10: {len(st)} stations; the others load when the map moves to them')
        for d in (*range(5), *CALENDAR):
            since = time.time(); first, best, sec = await pick(pg, d); start = await pg.evaluate("d=>window.__mwt.dayStart(d)", d); line = []
            try: await pg.wait_for_function("!Object.values(window.__mwt.S.dload).includes('loading')", timeout=60000)  # an answer still on its way is no missing arrow
            except Exception: print('  STILL LOADING after a minute')
            await pg.screenshot(path=str(OUT / f'day-{d}.png'))
            times = [int(start + h * 3600000) for h in HOURS] if d else [int(time.time() * 1000) // 900000 * 900000 + k * 3 * 3600000 for k in range(1, 9)]
            for t in times:
                await pg.evaluate(SET, [d, t]); await pg.wait_for_timeout(350); c = await pg.evaluate(COUNT); fell = set(await pg.evaluate(ERROR)); seen = {r['id']: r for r in await pg.evaluate(READ)}; ok = m = 0
                for s in st:
                    pub = pubs[(s['id'], d if d > 4 else 'row')]
                    v = judge(s, seen.get(s['id']), pub, t) if pub else 'unanswered'
                    if v and v not in ('skip', 'unanswered') and waits:  # the app shows an average direction, or nothing, until NOAA answers, and asks again after 30 to 45 s
                        waits -= 1; await pg.wait_for_timeout(50000); seen = {r['id']: r for r in await pg.evaluate(READ)}; fell = set(await pg.evaluate(ERROR)); was, v = v, judge(s, seen.get(s['id']), pub, t)
                        if v is None: late.append(f"day {d}, {s['name']}: {was}; right within 50 seconds")
                    if v == 'skip': skipped += 1; continue
                    if v == 'unanswered' or v == 'no arrow' and s['id'] in fell and got_from.missing(s['id'], since):
                        unchecked.append(f"day {d}, {utc(t - 5 * 3600000):%b %d %H:%M} EST, {s['name']}: NOAA did not answer {'this test' if v == 'unanswered' else 'the app'}"); continue
                    n += 1; m += 1; ok += v is None
                    if v: wrong.append(f"day {d}, {utc(t - 5 * 3600000):%b %d %H:%M} EST, {s['name']}: {v}")
                line.append(f"{utc(t - 5 * 3600000):%a %H:%M} {ok}/{m} (model {c['model']})")
            print(f'DAY {d}: {first} arrows at once, {best} after {sec} s |', ' | '.join(line))
        print('stations the app could not load, and why:', await pg.evaluate("window.__mwt.S.cfail"))
        print('NOAA sent the app different replies for', await pg.evaluate("window.__mwt.S.codd||[]"), 'and this test for', ODD)
        # where they differ, both sides in full, and NOAA asked twice more: is it the app, or two different replies from NOAA?
        for name in sorted({w.split(' EST, ')[1].split(':')[0] + '|' + w.split(',')[0].split()[1] for w in wrong if ' EST, ' in w})[:4]:
            s = next(x for x in st if x['name'] == name.split('|')[0]); d = int(name.split('|')[1]); t0 = await pg.evaluate("d=>window.__mwt.dayStart(d)", d); show = lambda ev: ' '.join(f'{utc(x):%d %H:%M} {k} {v:.2f}' for x, k, v in ev if t0 - 43200000 < x < t0 + 129600000)
            print(f'  {s["name"]} {s["id"]}, day {d}, UTC'); print('    app :', show(await pg.evaluate("i=>(window.__mwt.S.cev[i]||[]).map(e=>[e.t,e.ty,Math.abs(e.v??0)])", s['id'])))
            for who, pub in (('NOAA', pubs[(s['id'], d if d > 4 else 'row')]), ('again', published(s, t0, 1 if d > 4 else 6)), ('again', published(s, t0, 2))): print(f'    {who}:', show([(x, k, v) for x, k, v, _ in pub[0]]) if pub else 'no reply')
        # the other way round: an area first looked at on a later date, then Today again
        # by now this test has asked NOAA for some thousands of replies, and NOAA then answers it nothing for a while (Dec 29, with 140 stations): a pause
        # first, and as long as the app itself goes on asking (after 8 seconds, 45 seconds and 3 minutes). The reasons are printed
        await asyncio.sleep(90); pg = await page(); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await jump(pg, [-74.0, 40.70], 13, 5000); await pick(pg, 3); await jump(pg, [-73.99, 40.70], 10, 45000)
        c3 = (await pg.evaluate(COUNT))['st']; _, c0, sec = await pick(pg, 0)
        for k in range(50):  # NOAA now and then answers nothing for some seconds: the arrows then come late, and a fault is that they never come
            if c0 >= c3 > 5: break
            if k % 10 == 0: print('  waiting:', c0, 'of', c3, await pg.evaluate("()=>{const o={};for(const v of Object.values(window.__mwt.S.cfail))o[v]=(o[v]||0)+1;return o}"))
            await pg.wait_for_timeout(5000); c0, sec = (await pg.evaluate(COUNT))['st'], sec + 5
        print(f'FIRST SEEN ON DAY 3: {c3} arrows there, {c0} back on Today after {sec} s')
        if c0 < c3 or c3 < 6: wrong.append(f'back on Today {c0} arrows, {c3} on day 3')
        await b.close()
    print(f'COMPARED {n} readings with NOAA: {len(wrong)} differ or are missing. {skipped} have no published basis. {len(unchecked)} NOT CHECKED, because NOAA did not answer.'); print('\n'.join('  DIFFERS ' + x for x in wrong[:60])); print('\n'.join('  NOT CHECKED ' + x for x in unchecked[:80])); summary('Arrows on every date beside NOAA', unchecked)
    if n < 1500: print(f'TOO LITTLE CHECKED: only {n} readings could be compared, so this run says nothing about the app')
    print(f'{len(late)} were waiting for NOAA and came right by themselves', *late, sep='\n    '); print('page errors:', errs or 'none')
    sys.exit(1 if wrong or errs or len(every) < 40 or n < 1500 else 0)

if __name__ == '__main__': asyncio.run(main())
