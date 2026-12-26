"""Rain Now (MWT-045, corrected Dec 25): on today's Precipitation chart the top line says what is falling now.
Order: the radar estimate at the launch (radar first), with a recent station report alongside; then the station
report; then this hour's forecast, labelled as a forecast. The source and age sit below the chart. Fixture data only.
Run: python3 tests/rain_now_test.py"""
import asyncio, sys
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)

PIER4 = 'pier-4-beach'

async def open_rain(b, rain=None, obs=None, day=0):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, has_touch=True, timezone_id='America/New_York')
    pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await F.install(pg, rain=rain, obs=obs or {}); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(4500)
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(800)
    if day: await pg.evaluate(f"window.__mwt.set({{day:{day}}})"); await pg.wait_for_timeout(800)
    tab = pg.locator('button', has_text='Precipitation').first
    await tab.scroll_into_view_if_needed(); await tab.click(); await pg.wait_for_timeout(700)
    return ctx, pg, errs

async def read(pg):
    return await pg.evaluate("""(()=>{
      const ch=document.querySelector('#ch-rain'); if(!ch) return null;
      const sec=ch.closest('section'), ro=sec.querySelector('.readout'), src=sec.querySelector('.nowsrc'), wl=sec.querySelector('.wline');
      const ring=[...ch.querySelectorAll('svg circle')].find(c=>c.getAttribute('r')==='4.5');
      const late=new Date().getHours()>=23;
      return {late, head: ro&&ro.querySelector('strong')?ro.querySelector('strong').innerText:'', sub: ro&&ro.querySelector('span')?ro.querySelector('span').innerText:'',
              src: src?src.innerText:null, wline: wl?wl.innerText:null, ring: ring?{cy:+ring.getAttribute('cy'), title:(ring.querySelector('title')||{}).textContent||''}:null};
    })()""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])

        # 1. Radar current, light rain, no station report: radar leads
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.06}))
        r = await read(pg)
        check('radar leads: top line "Now · Light rain"', r and r['head'] == 'Now · Light rain', r)
        check('radar: source below the chart says radar and its time', r and r['src'] and r['src'].startswith('Now: radar '), r and r['src'])
        check('radar: ring at Now on the chart', r and r['ring'] is not None, r)
        check('radar: no second summary line repeating the forecast', r and r['wline'] is None, r and r['wline'])
        check('radar: the second top line is the forecast for the rest of the day (when hours remain)', r and (r['sub'] != '' or r['late']), r and r['sub'])
        check('no page errors (radar)', not errs, errs); await ctx.close()

        # 2. Radar current, no rain
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.0}))
        r = await read(pg)
        check('radar dry: "Now · No rain"', r and r['head'] == 'Now · No rain', r)
        check('radar dry: ring on the baseline', r and r['ring'] is not None, r); await ctx.close()

        # 3. Intensity words follow the official limits
        for rate, word in ((0.20, 'Moderate'), (0.50, 'Heavy'), (0.10, 'Light'), (0.11, 'Moderate'), (0.30, 'Moderate'), (0.31, 'Heavy')):
            ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: rate}))
            r = await read(pg)
            check(f'radar {rate:.2f} in/h reads "{word} rain"', r and r['head'] == f'Now · {word} rain', r and r['head']); await ctx.close()

        # 4. Radar current and a recent station report: the station is shown alongside
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.06}), obs={'KNYC': (20, 1.27)})
        r = await read(pg)
        check('radar still leads with a station report', r and r['head'] == 'Now · Light rain', r)
        check('station shown alongside: "Central Park ... 0.05 in past hour"', r and r['src'] and 'Central Park' in r['src'] and '0.05 in past hour' in r['src'] and r['src'].startswith('Now: radar '), r and r['src'])
        await ctx.close()

        # 5. Radar too old (45 min): the station report leads
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.40}, age_min=45), obs={'KNYC': (20, 2.54)})
        r = await read(pg)
        check('old radar is not used: station leads with "Now · Light rain"', r and r['head'] == 'Now · Light rain', r)
        check('station lead: source names the station, its time and amount', r and r['src'] and r['src'].startswith('Now: Central Park ') and '0.10 in past hour' in r['src'], r and r['src'])
        check('station lead: ring at Now', r and r['ring'] is not None, r); await ctx.close()

        # 6. Radar missing for this launch, nearest station down, second nearest reporting
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({'some-other-launch': 0.2}), obs={'KLGA': (10, 0.0)})
        r = await read(pg)
        check('launch not in radar file: next station leads, "Now · No rain"', r and r['head'] == 'Now · No rain', r)
        check('second station named, "no rain in the past hour"', r and r['src'] and 'LaGuardia' in r['src'] and 'no rain in the past hour' in r['src'], r and r['src'])
        await ctx.close()

        # 7. Nothing observed in time: this hour's forecast, labelled, never empty
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.2}, age_min=40), obs={'KNYC': (50, 3.0), 'KLGA': (55, 3.0)})
        r = await read(pg)
        check('forecast fallback: top line starts "This hour · "', r and r['head'].startswith('This hour · '), r)
        check('forecast fallback: second line labelled "Forecast"', r and r['sub'].startswith('Forecast'), r and r['sub'])
        check('forecast fallback: source says Forecast', r and r['src'] and r['src'].startswith('Forecast: '), r and r['src'])
        check('forecast fallback: no ring (nothing observed)', r and r['ring'] is None, r)
        check('forecast fallback: rest-of-day summary kept below (when hours remain)', r and (r['wline'] or r['late']), r and r['wline'])
        check('no page errors (forecast)', not errs, errs); await ctx.close()

        # 8. No radar file at all and no stations: still never empty
        ctx, pg, errs = await open_rain(b, rain=None, obs={})
        r = await read(pg)
        check('no radar, no station: top line still shown', r and r['head'].startswith('This hour · '), r); await ctx.close()

        # 9. Another day: no Now, the day summary as before
        ctx, pg, errs = await open_rain(b, rain=F.rain_now_fixture({PIER4: 0.2}), day=1)
        r = await read(pg)
        check('tomorrow: no Now line or source line', r and r['head'] == '' and r['src'] is None, r)
        check('tomorrow: day summary shown', r and r['wline'], r and r['wline'])
        check('no page errors (tomorrow)', not errs, errs); await ctx.close()
        await b.close()
    print('\nall checks passed' if not FAILS else f'\n{len(FAILS)} failed')
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
