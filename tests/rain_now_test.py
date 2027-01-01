"""Rain Now (MWT-045, corrected Dec 25; summary standard and bar-chart rule, owner Dec 26): today's Precipitation
summary, one regular block below the chart, starts with what is falling now. Order: the radar estimate at the launch
(its own type: rain, snow or hail), with a recent station report in the source line; then the station's past-hour
amount; then this hour's forecast. No "Now" or "This hour" heading, no ring on the bars. Fixture data only.
Run: python3 tests/rain_now_test.py"""
import re, asyncio, sys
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
      const rings=[...ch.querySelectorAll('svg circle')].filter(c=>getComputedStyle(c).visibility!=='hidden' && c.closest('g')?.getAttribute('visibility')!=='hidden');
      const late=new Date().getHours()>=23;
      return {late, top: ro?ro.innerText.trim():'', src: src?src.innerText:null, wline: wl?wl.innerText:null, rings: rings.length,
              wfs: wl?getComputedStyle(wl).fontSize:null, lfs: getComputedStyle(sec.querySelector('.legend')).fontSize,
              sfs: src?getComputedStyle(src).fontSize:null, nfs: '11px'};
    })()""")

def first(r): return (r and r['wline'] or '').split('. ')[0].rstrip('.')  # after 11 PM the line stands alone

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        R = F.rain_now_fixture

        # 1. Radar current, light rain: radar leads the summary below the chart
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.06}))
        r = await read(pg)
        check('radar: summary starts "Light rain now"', first(r) == 'Light rain now', r)
        check('header above the chart: chance of precipitation through midnight leads (Copy Matrix rain.summary; decision, Dec 27 and 28)', r and '%' in r['top'] and re.search(r'% ?chance Through midnight', r['top'].replace('\n', ' ')), r and r['top'])
        check('radar: no "Now ·" or "This hour ·" anywhere', r and 'Now ·' not in (r['wline'] or '') and 'This hour ·' not in (r['wline'] or ''), r)
        check('radar: the summary does not repeat the amount or chance from the header', r and 'chance' not in (r['wline'] or '') and ' in through' not in (r['wline'] or ''), r and r['wline'])
        check('radar: source line "Radar {time} · Forecast from {time}" (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Radar \d{1,2}:\d\d\s[AP]M · Forecast from \d{1,2}:\d\d\s[AP]M( [A-Z][a-z]{2})?', r['src'] or ''), r and r['src'])
        check('bar chart: no ring at rest', r and r['rings'] == 0, r and r['rings'])
        check('summary text matches the legend size ("Expected precipitation")', r and r['wfs'] == r['lfs'], r and (r['wfs'], r['lfs']))
        check('source line is 11 px (MWT-065)', r and r['sfs'] == r['nfs'], r and (r['sfs'], r['nfs']))
        svg = pg.locator('#ch-rain svg').first; bb = await svg.bounding_box()
        await pg.mouse.click(bb['x'] + bb['width'] * 0.7, bb['y'] + bb['height'] * 0.5); await pg.wait_for_timeout(400)
        r2 = await read(pg)
        dot = await pg.evaluate("(()=>{const c=[...document.querySelectorAll('#ch-rain svg g circle')].pop(); return c?c.getAttribute('visibility'):null})()")
        check('bar chart: tapping shows the label but no ring', dot == 'hidden', dot)
        check('no page errors (radar)', not errs, errs); await ctx.close()

        # 2. Radar current, dry
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.0}))
        r = await read(pg); check('radar dry: no sentence under the chart'+' (Copy Matrix rain.now.observed; decision, Dec 27 and 28)', r and not r['wline'] and r['src'].startswith('Radar '), r); await ctx.close()

        # 3. Intensity words follow the official limits; light trace
        for rate, word in ((0.004, 'No rain'), (0.01, 'Light rain'), (0.10, 'Light rain'), (0.11, 'Moderate rain'), (0.30, 'Moderate rain'), (0.31, 'Heavy rain'), (0.50, 'Heavy rain')):
            ctx, pg, errs = await open_rain(b, rain=R({PIER4: rate}))
            r = await read(pg); want = '' if word.startswith('No ') else word + ' now'  # a dry radar adds no sentence (decision, Dec 27 and 28)
            check(f'radar {rate:.3f} in/h reads "{want}"', (first(r) or '') == want, first(r)); await ctx.close()

        # 4. Radar type (NOAA MRMS PrecipFlag): snow, hail, other rain codes, unknown code, no coverage
        for flag, rate, word in ((3, 0.20, 'Snow'), (3, 0.0, 'No precipitation'), (7, 0.20, 'Rain with hail'), (6, 0.20, 'Moderate rain'),
                                 (10, 0.05, 'Light rain'), (91, 0.4, 'Heavy rain'), (96, 0.2, 'Moderate rain'), (2, 0.2, 'Moderate precipitation')):
            ctx, pg, errs = await open_rain(b, rain=R({PIER4: [rate, flag]}))
            r = await read(pg); want = '' if word.startswith('No ') else word + ' now'  # a dry radar adds no sentence (decision, Dec 27 and 28)
            check(f'radar flag {flag} at {rate} in/h reads "{want}"', (first(r) or '') == want, first(r)); await ctx.close()
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: [0.0, -3]}), obs={'KNYC': (20, 0.0)})
        r = await read(pg); check('radar flag -3 (no coverage) is not used: "Radar unavailable" (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Radar unavailable · Forecast from \d{1,2}:\d\d\s[AP]M( [A-Z][a-z]{2})?', r['src'] or ''), r); await ctx.close()

        # 4b. A negative or missing radar value is unknown, never dry (MWT-032): the station or forecast leads
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: [-0.04, -1]}), obs={'KNYC': (20, 1.27)})
        r = await read(pg)
        check('negative radar value: no sentence, and no station reading in the summary'+' (Copy Matrix rain.now.observed; decision, Dec 27 and 28)', r and not r['wline'], r and (first(r), r['src']))
        await ctx.close()

        # 4c. Switching place quickly: each place shows its own radar reading
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.40, 'pier-2-kayak-dock': 0.0}))
        P2 = "{kind:'place',id:'pier-2-kayak-dock',name:'Pier 2 Kayak dock',sub:'East River · Brooklyn',lat:40.699963,lon:-73.997871}"
        await pg.evaluate("window.__mwt.set({focus:%s})" % P2); await pg.wait_for_timeout(150)
        await pg.evaluate("window.__mwt.set({focus:null})"); await pg.wait_for_timeout(150)
        await pg.evaluate("window.__mwt.set({focus:%s})" % P2); await pg.wait_for_timeout(2500)
        r = await read(pg)
        check('after quick switches, Pier 2 (dry radar) shows no sentence', not first(r), first(r))
        await pg.evaluate("window.__mwt.set({focus:null})"); await pg.wait_for_timeout(2500)
        r = await read(pg)
        check('back at Pier 4 Beach: its own reading ("Heavy rain now")', first(r) == 'Heavy rain now', first(r))
        check('no page errors (place switch)', not errs, errs)
        await ctx.close()

        # 5. Radar current and a recent station report: the station is in the source line
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.06}), obs={'KNYC': (20, 1.27)})
        r = await read(pg)
        check('radar still leads with a station report', first(r) == 'Light rain now', r)
        check('no station reading in the source line (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Radar \d{1,2}:\d\d\s[AP]M · Forecast from \d{1,2}:\d\d\s[AP]M( [A-Z][a-z]{2})?', r['src'] or ''), r and r['src'])
        await ctx.close()

        # 6. Radar too old: the station's past-hour amount leads, as a past amount (review, Dec 26)
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.40}, age_min=45), obs={'KNYC': (20, 12.7)})
        r = await read(pg)
        check('old radar not used, and no station reading takes its place'+' (Copy Matrix rain.now.observed; decision, Dec 27 and 28)', not first(r), first(r))
        check('station lead: never "Heavy rain" now', 'Heavy' not in (r and r['wline'] or '').split('. ')[0], r and r['wline'])
        check('old radar: source line "Radar unavailable · Forecast from {time}" (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Radar unavailable · Forecast from \d{1,2}:\d\d\s[AP]M( [A-Z][a-z]{2})?', r['src'] or ''), r and r['src'])
        check('station lead: no ring', r and r['rings'] == 0, r); await ctx.close()

        # 7. Launch missing from the radar file, nearest station down, second nearest reporting
        ctx, pg, errs = await open_rain(b, rain=R({'some-other-launch': 0.2}), obs={'KLGA': (10, 0.0)})
        r = await read(pg)
        check('launch not in radar file: no sentence, no station reading'+' (Copy Matrix rain.now.observed; decision, Dec 27 and 28)', not first(r), first(r)); await ctx.close()

        # 8. Nothing observed in time: this hour's forecast, described as forecast in the source line
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.2}, age_min=40), obs={'KNYC': (50, 3.0), 'KLGA': (55, 3.0)})
        r = await read(pg)
        check('forecast fallback: no sentence under the chart without radar, header carries the day (decision, Dec 27 and 28)', r and not r['wline'] and re.search(r'% ?chance Through midnight', r['top'].replace('\n', ' ')), r)
        check('late radar: source line "Radar unavailable · Forecast from {time}" (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Radar unavailable · Forecast from \d{1,2}:\d\d\s[AP]M( [A-Z][a-z]{2})?', r['src'] or ''), r and r['src'])
        check('forecast fallback: no ring', r and r['rings'] == 0, r)
        check('no page errors (forecast)', not errs, errs); await ctx.close()

        # 9. No radar file, no stations: still never empty
        ctx, pg, errs = await open_rain(b, rain=None, obs={})
        r = await read(pg); check('no radar, no station: header still shown', r and r['top'].strip(), r); await ctx.close()

        # 10. Another day: the forecast's own time in the source line, and the day summary
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.2}), day=1)
        r = await read(pg)
        check('another day: source line "Forecast from {time} today" (Copy Matrix rain.now.source.radar; decision, Dec 27)', r and re.fullmatch(r'Forecast from \d{1,2}:\d\d\s[AP]M( today| [A-Z][a-z]{2})', r['src'] or ''), r)
        check('tomorrow: header shows the chance of precipitation for the named day', r and re.search(r'% ?chance [A-Z][a-z]+day', r['top'].replace('\n', ' ')), r and r['top'])
        check('no page errors (tomorrow)', not errs, errs); await ctx.close()

        # 11. Line charts: the ring rests at Now (decision, Dec 26)
        ctx, pg, errs = await open_rain(b, rain=R({PIER4: 0.06}))
        t = pg.locator('[role=tablist][aria-label=Weather] button', has_text='Wind').first; await t.click(); await pg.wait_for_timeout(700)
        ring = await pg.evaluate("""(()=>{const s=document.querySelector('#ch-wind svg'); if(!s) return null; const g=[...s.querySelectorAll(':scope > g')].pop();
          const c=g&&g.querySelector('circle'), l=g&&g.querySelector('line'), now=s.querySelector('.nowline');
          return {g:g&&g.getAttribute('visibility'), c:c&&c.getAttribute('visibility'), cx:c&&+c.getAttribute('cx'), nx: now&&+now.getAttribute('x1'), rule:l&&l.getAttribute('visibility')}})()""")
        check('wind line chart: ring visible at rest', ring and ring['g'] == 'visible' and ring['c'] == 'visible', ring)
        check('wind line chart: ring on the Now line, no cursor rule', ring and abs((ring['cx'] or 0) - (ring['nx'] or -99)) < 1 and ring['rule'] == 'hidden', ring)
        check('no page errors (wind)', not errs, errs); await ctx.close()
        await b.close()
    print('\nall checks passed' if not FAILS else f'\n{len(FAILS)} failed')
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
