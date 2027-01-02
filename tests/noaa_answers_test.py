"""When NOAA's tides or currents don't come, one rule for both, in the chart and in the List (owner, Dec 31): "unavailable" only after NOAA was asked twice and didn't answer, with a
Refresh, and gone by itself once they come. Loading, no station and no predictions for the date keep their own words. Made-up answers. Usage: python3 tests/noaa_answers_test.py"""
import asyncio, json, re, sys, time
import fixtures as F
from playwright.async_api import async_playwright
H = {'Access-Control-Allow-Origin': '*'}
PRODUCT = {'tides': r'product=predictions', 'currents': r'product=currents_predictions'}; LIST = {'tides': r'type=tidepredictions', 'currents': r'type=currentpredictions'}
OUT = {'tides': 'NOAA tides unavailable', 'currents': 'NOAA currents unavailable', 'both': 'NOAA tides and currents unavailable'}
LOOK = """()=>{const T=q=>(document.querySelector(q)?.innerText||'').replace(/\\s+/g,' ').trim(),c=document.querySelector('#g-tidal'),n=(q)=>document.querySelectorAll(q).length;return {all:T('#g-tidal'),currents:T('#p-current'),tides:T('#p-tide'),charts:[n('#p-current svg.chart'),n('#p-tide svg.chart')],
 rows:{currents:[...document.querySelectorAll('.evlist tbody tr')].filter(r=>/kt$/.test(r.innerText.trim())).length,tides:[...document.querySelectorAll('.evlist tbody tr')].filter(r=>/ft$/.test(r.innerText.trim())).length},buttons:n('#g-tidal [data-again]'),busy:n('#g-tidal [aria-busy=true]'),
 above:!document.querySelector('.evlist')||!document.querySelector('#g-tidal .none')||document.querySelector('#g-tidal .none').getBoundingClientRect().top<document.querySelector('.evlist').getBoundingClientRect().top}}"""
bad = []
def ok(tag, name, good, d=''): print('PASS' if good else 'FAIL', tag + ':', name, '' if good else f'[{str(d)[:700]}]', flush=True); bad.extend([] if good else [tag + ': ' + name])
def body(u, how):  # NOAA says it has none, or sends a reply with nothing in it, as it does when it is busy
    if how == 'none': return {'error': {'message': 'No Predictions data was found. Please make sure the Datum input is valid.' if 'product=predictions' in u else 'No data was found. This product may not be offered at this station at the requested time.'}}
    return {'predictions': []} if 'product=predictions' in u else {'current_predictions': {'cp': []}}
class Page:
    """The full sheet with NOAA answering in a given way: how is None, 'fail', 'busy' (503), 'late' (12 seconds), 'none' (NOAA says it has none) or 'empty' (a reply with nothing in it)."""
    def __init__(self, b, what, how, view, part=PRODUCT, w=393): self.b, self.what, self.how, self.view, self.part, self.w, self.fails, self.first = b, what, how, view, part, w, {'tides': [], 'currents': []}, None
    async def __aenter__(self):
        self.ctx = await self.b.new_context(viewport={'width': self.w, 'height': 852}, timezone_id='America/New_York'); pg = self.pg = await self.ctx.new_page(); self.errs = []; pg.on('pageerror', lambda e: self.errs.append(str(e))); await F.install(pg)
        async def h(r):
            u = r.request.url; k = next((k for k in self.what if re.search(self.part[k], u)), None)
            if not k or not self.how: return await r.fallback()
            if self.how == 'late': await asyncio.sleep(12); return await r.fallback()
            if self.how in ('empty', 'none'): return await r.fulfill(status=200, content_type='application/json', headers=H, body=json.dumps(body(u, self.how)))
            self.fails[k].append((time.time(), re.search(r'station=(\w+)', u + '&station=list')[1])); await (r.abort() if self.how == 'fail' else r.fulfill(status=503, headers=H, body=''))
        await pg.route('https://api.tidesandcurrents.noaa.gov/**', h)
        await pg.goto(F.BASE + '#explore'); await pg.wait_for_function('window.__mwt', timeout=40000); await pg.evaluate("v=>window.__mwt.set({tideView:v,sheet:'expanded'})", 'charts' if self.view == 'Chart' else 'list'); return self
    async def __aexit__(self, *a): await self.ctx.close()
    async def look(self): return await self.pg.evaluate(LOOK)
    async def until(self, f, s=30):
        """Looks four times a second until f holds; keeps all it saw."""
        self.saw = []; end = time.time() + s
        while time.time() < end:
            x = await self.look(); self.saw.append(x)
            if f(x): return x
            await self.pg.wait_for_timeout(250)
        return self.saw[-1]
def says(x, view, what):
    """Everything named in what, and nothing else, is said to be unavailable, each once, with one Refresh for each message."""
    want = {OUT['both']} if view == 'List' and len(what) == 2 else {OUT[k] for k in what}
    return all(x['all'].count(m + ' Refresh') == 1 for m in want) and x['all'].count('unavailable') == len(want) == x['buttons'] and (view == 'List' or all((OUT[k] in x[k]) == (k in what) for k in OUT if k != 'both'))
there = lambda x, view, k: x['charts'][0 if k == 'currents' else 1] == 1 if view == 'Chart' else x['rows'][k] > 0
async def failed(b, what, how, view):
    tag = f"{view}, {' and '.join(what)} {'do not come' if how == 'fail' else 'answered 503'}"; rest = [k for k in OUT if k not in what and k != 'both']
    async with Page(b, what, how, view) as P:
        x = await P.until(lambda x: says(x, view, what)); early = [s['all'] for s in P.saw[:-1] if 'unavailable' in s['all'] and not any(OUT[k] in s['all'] for k in what)]
        twice = all(max([sum(1 for t, s in P.fails[k] if s == i) for i in {s for _, s in P.fails[k]}] or [0]) >= 2 for k in what)
        ok(tag, 'said in the short form, with a Refresh, after NOAA was asked twice', says(x, view, what) and twice and not early, (x, early, P.fails))
        ok(tag, 'before that it said Loading, never that there is none', any('Loading' in s['all'] for s in P.saw) and not any(re.search(r'No (station|predictions|tide|current)|Nearest', s['all']) for s in P.saw), [s['all'] for s in P.saw][:3])
        x = await P.until(lambda x: all(there(x, view, k) for k in rest), 8); ok(tag, 'what did come still shows' + (', under the message' if view == 'List' and rest else ''), all(there(x, view, k) for k in rest) and not any(there(x, view, k) for k in what) and x['above'] and ('currents' in rest or 'station, ' not in x['all']), x)
        await P.pg.click('#g-tidal [data-again]'); await P.pg.wait_for_timeout(80); busy = (await P.look())['busy']; x = await P.until(lambda x: 'Not refreshed' in x['all'] and not x['busy']); ok(tag, 'Refresh answers at once, says when it did not help, and the message never turns back into Loading', busy == 1 and 'Not refreshed' in x['all'] and not any('Loading' in s['all'] for s in P.saw), (busy, x))
        P.how = None  # one message after the other, as a finger would
        for _ in range(x['buttons']): await P.pg.locator('#g-tidal [data-again]:not([aria-busy])').first.click(); await P.pg.wait_for_timeout(900)
        x = await P.until(lambda x: 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT)); ok(tag, 'Refresh brings them, and the message goes', 'unavailable' not in x['all'] and 'Not refreshed' not in x['all'] and all(there(x, view, k) for k in PRODUCT) and not P.errs, (x, P.errs))
async def alone(b, what, view):
    tag = f"{view}, {' and '.join(what)} come back"
    async with Page(b, what, 'fail', view) as P:
        await P.until(lambda x: says(x, view, what)); P.how = None
        x = await P.until(lambda x: 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT), 75); ok(tag, 'the message goes by itself, with no tap', 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT), x)
async def late(b, what, view):
    tag = f"{view}, {' and '.join(what)} come after 12 seconds"
    async with Page(b, what, 'late', view) as P:
        x = await P.until(lambda x: all(there(x, view, k) for k in PRODUCT), 45); wait = [s['all'] for s in P.saw[:-1]]
        ok(tag, 'Loading until then, never unavailable', all(there(x, view, k) for k in PRODUCT) and not any(re.search('unavailable|No (station|predictions|tide|current)|Nearest', s) for s in wait) and sum('Loading' in s for s in wait) > 20, (x, wait[:2]))
        ok(tag, 'and nothing of it is left', 'Loading' not in x['all'], x)
async def nothing(b, view):
    tag = f'{view}, a reply with nothing in it'
    async with Page(b, ['tides', 'currents'], 'empty', view) as P:
        x = await P.until(lambda x: says(x, view, P.what)); ok(tag, 'counts as no answer', says(x, view, P.what), x)
async def empty(b, k, view):
    tag = f'{view}, NOAA has no {k} for the date'
    async with Page(b, [k], 'none', view) as P:
        says_it = lambda x: 'No predictions for this date' in x[k] if view == 'Chart' else {'tides': 'Tide Height', 'currents': 'Current'}[k] + ' · No predictions for this date' in x['all']; x = await P.until(says_it, 25)  # under its own title, or named in the List
        ok(tag, 'says that, and not that NOAA is unavailable', says_it(x) and x['all'].count('No predictions') == 1 and not any('unavailable' in s['all'] for s in P.saw) and not x['buttons'], x)
async def lists(b, what, view):
    tag = f"{view}, NOAA's list of {' and '.join(what)} stations does not come"
    async with Page(b, what, 'fail', view, LIST) as P:
        x = await P.until(lambda x: says(x, view, what)); ok(tag, 'the same words', says(x, view, what), x); P.how = None; await P.pg.click('#g-tidal [data-again]')
        x = await P.until(lambda x: 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT)); ok(tag, 'Refresh brings them', 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT), x)
async def far(b, view):
    tag = f'{view}, no station near'
    async with Page(b, [], None, view) as P:
        await P.pg.wait_for_function('window.__mwt.S.cst&&window.__mwt.S.tst'); await P.pg.evaluate("window.__mwt.set({focus:{kind:'water',id:'f',name:'Off Shinnecock',sub:'',lat:40.8,lon:-72.45}})")
        own = lambda x: ('Current · ' if view == 'List' else '') + 'No station near' in x['all'] and 'Nearest tide station too far' in x['all']
        x = await P.until(own); ok(tag, 'keeps its own words', own(x) and 'unavailable' not in x['all'], x)
async def date(b, view):
    """Tomorrow's own request fails: today still shows, and each date says its own."""
    tag = f'{view}, a date far ahead that does not come'
    async with Page(b, [], None, view) as P:
        await P.until(lambda x: all(there(x, view, k) for k in PRODUCT)); P.what, P.how = ['tides', 'currents'], 'fail'; await P.pg.evaluate('window.__mwt.set({day:40})'); x = await P.until(lambda x: says(x, view, P.what)); ok(tag, 'says so for that date', says(x, view, P.what), x)
        await P.pg.evaluate('window.__mwt.set({day:0})'); x = await P.until(lambda x: all(there(x, view, k) for k in PRODUCT)); ok(tag, 'and today is still there', 'unavailable' not in x['all'] and all(there(x, view, k) for k in PRODUCT), x)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); gate = asyncio.Semaphore(4); T, C, B = ['tides'], ['currents'], ['tides', 'currents']
        async def one(c):
            async with gate: await c
        await asyncio.gather(*[one(c) for v in ('Chart', 'List') for c in [*(failed(b, w, 'fail', v) for w in (T, C, B)), failed(b, B, 'busy', v), *(late(b, w, v) for w in (T, C, B)), empty(b, 'tides', v), empty(b, 'currents', v), nothing(b, v), *(lists(b, w, v) for w in (T, C, B)), alone(b, B, v), far(b, v), date(b, v)]]); await b.close()
    print("NOAA's answers:", 'all pass' if not bad else f'{len(bad)} failed'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
