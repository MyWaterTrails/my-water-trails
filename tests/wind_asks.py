"""Look only: opens the page afresh ten times and writes down what NOAA answered when the page asked for measured wind, and which station the page then used."""
import asyncio, json, sys
from playwright.async_api import async_playwright
from live import open_app
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for i in range(10):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); got, n = [], [0, 0]
            async def seen(r):
                if 'datagetter' not in r.url: return
                n[0] += 1; n[1] += r.status != 200
                if 'product=wind' in r.url:
                    try: t = await r.text()
                    except Exception as e: t = str(e)
                    got.append((r.url.split('station=')[1].split('&')[0], r.status, len(t), t[:110] if len(t) < 400 else 'readings'))
            pg.on('response', lambda r: asyncio.ensure_future(seen(r))); pg.on('requestfailed', lambda r: 'product=wind' in r.url and got.append(('failed', r.failure)))
            await open_app(pg, place=False); await pg.wait_for_timeout(25000)
            print(i, 'NOAA answers', n[0], 'refused', n[1], '| wind:', got, '| used:', await pg.evaluate("Object.entries(window.__mwt.S.measured.wind).map(([k,v])=>k+(v.ok?' ok':' no'))")); await ctx.close()
        await b.close()
    return 0
if __name__ == '__main__': sys.exit(asyncio.run(main()))
