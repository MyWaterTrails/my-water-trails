"""An area first looked at on a later date, then Today again: what the loader does (look only)."""
import asyncio, collections, json, pathlib, time
from playwright.async_api import async_playwright
from live import open_app
from station_check import SETTLED
from day_arrows import COUNT
STATE = "()=>{const S=window.__mwt.S,c={};for(const k in S.dload)if(k[0]=='c'){const d=k.split('|')[1]==window.__mwt.dayStart(0)?'today':'later';c[d+' '+S.dload[k]]=(c[d+' '+S.dload[k]]||0)+1}return {pump:window.__pump(),dload:c,fail:Object.keys(S.cfail).length,noaa:S.net.noaa,day:S.day}}"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for k in range(2):
            for tag, d in (('before', '../base'), ('after', '.')):
                ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); out = {}; st = collections.Counter()
                def req(r):
                    if 'datagetter' in r.url: out[r] = time.time(); st['asked'] += 1
                def end(r, how):
                    if out.pop(r, None): st[how] += 1
                pg.on('request', req); pg.on('requestfinished', lambda r: end(r, 'done')); pg.on('requestfailed', lambda r: end(r, 'failed ' + str(r.failure)))
                pg.on('response', lambda r: st.update([f'http {r.status}']) if 'datagetter' in r.url and r.status != 200 else None)
                await open_app(pg, url=pathlib.Path(d, 'index.html').resolve().as_uri() + '#explore'); t0 = time.time()
                async def say(w): print(tag, k, w, round(time.time() - t0), 's', (await pg.evaluate(COUNT))['st'], 'arrows', json.dumps(await pg.evaluate(STATE)), dict(st), 'open', len(out), 'oldest', round(max([time.time() - x for x in out.values()], default=0)), flush=True)
                async def jump(c, z, wait):
                    await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z})", [c, z])
                    try: await pg.wait_for_function(SETTLED, timeout=15000)
                    except Exception: pass
                    await pg.wait_for_timeout(wait)
                async def pick(n):
                    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1000); await pg.locator(f'[data-day="{n}"]').first.click(); await pg.evaluate("window.__mwt.set({sheet:'map'})")
                await pg.evaluate("window.__mwt.set({sheet:'map'})"); await jump([-74.0, 40.70], 13, 5000); await say('close up'); await pick(3); await pg.wait_for_timeout(4000); await say('day 3'); await jump([-73.99, 40.70], 10, 20000); await say('day 3 wide'); await pg.wait_for_timeout(20000); await say('day 3 wide'); await pick(0)
                for _ in range(8): await pg.wait_for_timeout(7000); await say('today')
                await ctx.close()
        await b.close()
asyncio.run(main())
