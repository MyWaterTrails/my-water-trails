"""Does the sheet follow a quick flick as often as before? Today's app beside the new one, on the same computer, in turn. Usage: flick.py <name> <rounds>"""
import asyncio, pathlib, sys
sys.path.insert(0, 'tests'); exec(pathlib.Path('tests/full_map_test.py').read_text().replace('asyncio.run(main())', ''))
async def go():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for w, h, bar in ((375, 667, 0), (402, 874, 34)):
            pg = await page(b, w, h, bar); got = {}; look = lambda: pg.evaluate(LOOK)
            await pg.evaluate("()=>{window.__lt=[];new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lt.push(Math.round(e.duration))}).observe({entryTypes:['longtask']})}")
            for k in range(int(sys.argv[2])):
                for dy in (100, -100):
                    await size(pg, 'partial' if dy > 0 else 'map'); g = (await look())['grab']; await pg.mouse.move(w / 2, g['m']); await pg.mouse.down()
                    for i in range(1, 4): await pg.mouse.move(w / 2, g['m'] + dy * i / 3); await pg.wait_for_timeout(1)
                    await pg.mouse.up(); await still(pg); s = (await look())['state']; k2 = f"{'down' if dy > 0 else 'up'} {'ok' if s == ('map' if dy > 0 else 'partial') else 'MISSED'}"; got[k2] = got.get(k2, 0) + 1
            lt = await pg.evaluate('window.__lt'); print('FLICK', sys.argv[1], w, h, got, 'long tasks', len(lt), 'sum', sum(lt), 'max', max(lt or [0]), flush=True); await pg.context.close()
        await b.close()
asyncio.run(go())
