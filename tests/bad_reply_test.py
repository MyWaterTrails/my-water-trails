"""One of NOAA's replies has every time three hours off (seen live: Macombs Dam Bridge, Dec 27; Rockaway Inlet Entrance, Dec 30). The app must show what it shows
when all replies are right, or nothing. Made-up data. Usage: python3 tests/bad_reply_test.py"""
import asyncio, datetime as dt, json, sys, urllib.parse as up
import fixtures as F
from playwright.async_api import async_playwright
LATE = lambda t: F.fmt(dt.datetime.strptime(t, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc) + dt.timedelta(hours=3))
# the shown current and tide at Now and every hour ahead
READ = """()=>{const M=window.__mwt,out=[];const S=M.S,s=S.cst.find(x=>x.id==='NYH1920');return {n:(S.cser['NYH1920']||[]).length,arrow:(e=>e?(e.getAttribute('aria-label')||''):'')([...document.querySelectorAll('.mk.cur:not(.model)')].find(e=>/Brooklyn Bridge/.test(e.getAttribute('aria-label')||''))),tide:document.querySelector('#readings [data-go=tide]').innerText.replace(/\\s+/g,' '),current:document.querySelector('#readings [data-go=current]').innerText.replace(/\\s+/g,' ')}}"""
async def look(b, late):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); await F.install(pg)
    async def h(r):
        q = dict(up.parse_qsl(up.urlparse(r.request.url).query)); await r.fallback() if not late(q) else await shifted(r, q)
    async def shifted(r, q):
        start = dt.datetime.strptime(q['begin_date'], '%Y%m%d').replace(tzinfo=dt.timezone.utc); n = int(q['range'])
        if q['product'] == 'predictions': body = {'predictions': [{**e, 't': LATE(e['t'])} for e in (F.tide_hilo(start) if q['interval'] == 'hilo' else F.tide_series(start))]}
        elif q['interval'] == 'MAX_SLACK': body = {'current_predictions': {'cp': [{**e, 'Time': LATE(e['Time'])} for e in F.cur_events(q['station'], start, n)]}}
        else:
            cp = [{**e, 'Time': LATE(e['Time'])} for e in F.cur_series(q['station'], start, n)]
            if q.get('vel_type'): cp = [{'Time': e['Time'], 'Speed': str(abs(e['Velocity_Major'])), 'Direction': e['meanFloodDir'] if e['Velocity_Major'] > 0 else e['meanEbbDir'], 'Bin': '1'} for e in cp]
            body = {'current_predictions': {'cp': cp}}
        await r.fulfill(status=200, content_type='application/json', body=json.dumps(body), headers={'Access-Control-Allow-Origin': '*'})
    await pg.route('**/datagetter?**', h)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000)
    await pg.evaluate("window.__mwt.set({focus:{kind:'station',id:'NYH1920',name:'Brooklyn Bridge',sub:'',lat:40.706,lon:-73.9977}})"); await pg.wait_for_timeout(5000)
    out = []
    for k in range(0, 13, 2):
        await pg.evaluate("k=>window.__mwt.set({t:Math.round(Date.now()/9e5)*9e5+k*36e5,exact:false})", k); await pg.wait_for_timeout(250); r = await pg.evaluate(READ); out.append((r['current'], r['tide'], r['arrow']))
    await ctx.close(); return out, errs
CUR = lambda q: q.get('product') == 'currents_predictions' and q.get('station') == 'NYH1920'
CASES = [('the 6-minute speeds and directions', lambda q: CUR(q) and q.get('interval') == '6' and q.get('range') in ('60', '61')), ('the speeds only', lambda q: CUR(q) and q.get('interval') == '6' and q.get('range') == '60'),
         ('the directions only', lambda q: CUR(q) and q.get('interval') == '6' and q.get('range') == '61'), ('the Slack and Max times', lambda q: CUR(q) and q.get('interval') == 'MAX_SLACK' and q.get('range') not in ('97',)),
         ('the tide heights', lambda q: q.get('product') == 'predictions' and q.get('interval') == '6' and q.get('range') == '60'), ('the high and low tides', lambda q: q.get('product') == 'predictions' and q.get('interval') == 'hilo' and q.get('range') != '97')]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); bad = 0; right, errs = await look(b, lambda q: False); print('RIGHT', right[0], errs or '')
        for name, late in CASES:
            got, errs = await look(b, late); diff = [(i * 2, a[:2], c[:2]) for i, (a, c) in enumerate(zip(right, got)) if a != c]; good = not diff and not errs; bad += not good
            print('PASS' if good else 'FAIL', f'{name} three hours off: every arrow and reading of the next 12 hours is right', '' if good else f'[{len(diff)} of {len(right)} hours wrong, e.g. {diff[:2]} {errs}]', flush=True)
        await b.close(); print(f'{len(CASES) - bad} of {len(CASES)} passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
