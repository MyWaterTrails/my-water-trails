"""New readings never interrupt someone who is reading the full sheet: what is open, scrolled, chosen, touched or focused stays (owner, Dec 30).
Another place still starts fresh. Made-up data. Usage: python3 tests/keep_open_test.py"""
import asyncio, sys
import fixtures as F
from playwright.async_api import async_playwright
LOOK = """()=>{const q=s=>document.querySelector(s),p=innerWidth>=900?q('#sheet'):q('#exp'),a=document.activeElement,h=q('.hstrip')||q('.across');return {types:q('#m-toggle').getAttribute('aria-expanded')+q('#m-toggle span').textContent+!q('#m-types').hidden,
 src:q('#srcacc').open,top:Math.round(p.scrollTop),focus:a===document.body?'':a.id||a.dataset.swtab||a.dataset.tab||a.getAttribute('aria-label')||a.localName,strip:h?Math.round(h.scrollLeft):null,wt:[...document.querySelectorAll('.sec>div')].at(-1).innerText.replace(/\\s+/g,' '),
 tab:q('[role=tab][data-tab][aria-selected=true]')?.dataset.tab||'list',swell:q('[data-swtab][aria-selected=true]')?.dataset.swtab,tide:q('[data-group=tidal][aria-pressed=true]').dataset.mode,tip:q('#p-current .ctip')&&!q('#p-current .ctip').hidden?q('#p-current .ctip').innerText.replace(/\\s+/g,' '):'',ptr:a.classList.contains('ptr'),n:window.__n=(window.__n||0)}}"""
async def run(b, w, h, bad):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); await F.install(pg)
    def ok(name, good, d=''): print('PASS' if good else 'FAIL', f'{w}px', name, '' if good else f'[{d}]', flush=True); bad.extend([] if good else [name])
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst&&window.__mwt.S.water", timeout=40000); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(4000)
    look = lambda: pg.evaluate(LOOK); mark = "document.querySelector('#g-tidal').dataset.old='1'"
    async def arrives(f):
        """A new water temperature comes in: the sheet is drawn again, as with any new reading."""
        await pg.evaluate(mark); await pg.evaluate("window.__mwt.S.water=false;window.__mwt.set({})"); await pg.wait_for_timeout(250); 
        for _ in range(4):  # the made-up sensor's own answer may come in after ours; the reading we look for is ours
            await pg.evaluate("f=>{window.__mwt.S.water={f,t:Date.now(),id:'8518750',name:'The Battery'};window.__mwt.set({})}", f); await pg.wait_for_timeout(350)
            if f'{f}°F' in (await look())['wt']: break
        return await pg.evaluate("!document.querySelector('#g-tidal').dataset.old")  # it was really drawn again
    await pg.click('#m-toggle'); await pg.evaluate("document.querySelector('#srcacc').open=true"); await pg.evaluate("document.querySelector('#srcacc').scrollIntoView({block:'start'})"); await pg.wait_for_timeout(300)
    a = await look(); drawn = await arrives(51); c = await look()
    ok('View details and Data, Sources & Glossary stay open, the new reading is in', drawn and a['types'] == c['types'] == 'trueHide detailstrue' and c['src'] and '51°F' in c['wt'], c); ok('the page has not moved', abs(a['top'] - c['top']) <= 1 and c['top'] > 500, (a['top'], c['top'])); ok('the keyboard is still on View details', c['focus'] == 'm-toggle', c['focus'])
    await pg.focus('#srcacc summary'); await arrives(52); ok('and on the glossary, when it was there', (await look())['focus'] == 'summary', (await look())['focus'])
    await pg.keyboard.press('Enter'); await pg.click('#m-toggle'); await arrives(53); c = await look(); ok('closed by the reader, they stay closed', c['types'] == 'falseView detailsfalse' and not c['src'], c)
    await pg.click('[data-tab=weather]'); await pg.click('[data-swtab=out]'); await pg.click('[data-group=tidal][data-mode=list]'); await pg.wait_for_timeout(400); css = await pg.add_style_tag(content='.hstrip{max-width:90px}'); left = await pg.evaluate("(e=>{e.scrollLeft=170;return Math.round(e.scrollLeft)})(document.querySelector('.hstrip'))"); await pg.focus('[data-swtab=out]'); await arrives(54); c = await look()
    ok('the chosen tabs and List stay, and the keyboard with them', (c['tab'], c['swell'], c['tide'], c['focus']) == ('weather', 'out', 'list', 'out'), c); ok('the hourly strip stays where it was scrolled', left >= 8 and c['strip'] == left, (left, c['strip'])); await css.evaluate('e=>e.remove()')  # only the hours left today are in it, so late in the day it can't go to 170
    await pg.click('[data-group=tidal][data-mode=charts]'); await pg.wait_for_timeout(400); await pg.focus('#p-current svg.chart'); await pg.keyboard.press('Home'); [await pg.keyboard.press('ArrowRight') for _ in range(5)]; a = await look(); await arrives(55); c = await look()
    ok('a time picked on a chart by keyboard stays, with the keyboard on it', a['tip'] and a['tip'] == c['tip'] and c['focus'] == a['focus'] and not c['ptr'], (a, c)); await pg.keyboard.press('ArrowRight'); d = await look(); ok('and the next key goes on from there', d['tip'] and d['tip'] != c['tip'] and d['tip'].startswith('6'), (c['tip'], d['tip']))
    box = await pg.evaluate("(()=>{const e=document.querySelector('#p-current svg.chart');e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return [r.x+r.width*.6,r.y+r.height/2]})()"); await pg.mouse.click(*box); a = await look(); await arrives(56); c = await look()
    ok('a time touched on a chart stays, without the keyboard outline', a['tip'] and a['tip'] == c['tip'] and a['ptr'] == c['ptr'] == True, (a['tip'], c['tip'], a['ptr'], c['ptr']))
    # another day: the sections stay, the chart and the strip are that day's own
    await pg.click('#m-toggle'); await pg.evaluate("document.querySelector('#g-tidal').dataset.old='1';document.querySelector('[data-day=\"1\"]').click()"); await pg.wait_for_function("!document.querySelector('#g-tidal').dataset.old", timeout=15000); await pg.wait_for_timeout(700); c = await look(); ok('another day: what is open stays, the chart and the strip start fresh', c['types'].startswith('true') and not c['tip'] and c['strip'] == 0, c)
    await pg.evaluate("window.__mwt.set({day:0})"); await pg.wait_for_timeout(500)
    # another place starts fresh, and so does the way back
    await pg.evaluate("document.querySelector('#srcacc').open=true;document.querySelector('.hstrip').scrollLeft=120;window.__mwt.set({focus:{kind:'water',id:'w1',name:'Upper Bay',sub:'',lat:40.67,lon:-74.04}})"); await pg.wait_for_timeout(900); c = await look()
    ok('another place starts fresh: closed, from the start, no control picked for you', c['types'] == 'falseView detailsfalse' and not c['src'] and not c['strip'], c)
    await pg.click('#m-toggle'); await pg.evaluate("document.querySelector('#x-ret').click()"); await pg.wait_for_timeout(900); c = await look(); ok('and so does the way back', c['types'] == 'falseView detailsfalse' and not c['src'], c)
    ok('no page errors', not errs, errs); await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); await asyncio.gather(run(b, 393, 852, bad), run(b, 1280, 860, bad)); await b.close()
    print('all passed' if not bad else f'{len(bad)} failed'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
