"""The time and value labels on the Current and Tide Height charts never overlap, at any hour of the day.

The Explore test checks this once, at the hour it happens to run. Whether two labels meet depends on where the day's
events sit, and so on the clock: on Dec 29 a value stacked over its own time touched it at six hours out of 24 and
passed at the rest. This test walks the clock through those hours and a few others.

    python3 tests/chart_labels_test.py
"""
import asyncio, importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.async_api import async_playwright

HOURS = [0, 1, 2, 5, 8, 11, 12, 13, 17, 21]  # UTC; 0 to 2 and 11 to 13 are the hours that failed
TOUCH = """(()=>{const out=[];for(const svg of document.querySelectorAll('#p-current svg.chart,#p-tide svg.chart')){const ts=[...svg.querySelectorAll('text.evt,text.evv')],bs=ts.map(t=>t.getBBox());
 for(let i=0;i<bs.length;i++)for(let j=i+1;j<bs.length;j++){const a=bs[i],c=bs[j];if(a.x<c.x+c.width&&a.x+a.width>c.x&&a.y<c.y+c.height&&a.y+a.height>c.y)out.push(svg.closest('[id^=p-]').id.slice(2)+': '+ts[i].textContent+' / '+ts[j].textContent)}}
 return {out,n:document.querySelectorAll('#p-current svg.chart text.evt,#p-tide svg.chart text.evt').length}})()"""


async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for h in HOURS:
            os.environ['MWT_TEST_NOW'] = f'2026-12-30T{h:02d}:12:00Z'
            import fixtures as F
            importlib.reload(F)
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, has_touch=True, is_mobile=True, timezone_id='America/New_York')
            pg = await ctx.new_page(); await F.install(pg); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(2500)
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1200)
            r = await pg.evaluate(TOUCH)
            good = r['n'] > 0 and not r['out']
            print(('PASS' if good else 'FAIL'), f'{h:02d}:12 UTC: {r["n"]} event times drawn, none touching', '' if good else r['out'])
            if not good: bad.append(h)
            await ctx.close()
        await b.close()
    print('all passed' if not bad else f'FAILED at hours {bad}')
    sys.exit(1 if bad else 0)

asyncio.run(main())
