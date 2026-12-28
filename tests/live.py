"""Opens the built app for the live tests. The map library comes from a public host and now and then does not arrive on the test
machine; the app then says "Map unavailable" and has no map to measure, so the page is opened again, up to five times."""
import pathlib, sys

APP = pathlib.Path('index.html').resolve().as_uri() + '#explore'

async def open_app(pg, wait=12000, url=APP):
    for k in range(5):
        await pg.goto('about:blank'); await pg.goto(url); await pg.wait_for_timeout(wait)
        if await pg.evaluate("!!(window.__mwt&&window.__mwt.getMap())"): return pg
        print(f'  (map library did not arrive, try {k + 1})')
    sys.exit('the map library did not load in five tries')
