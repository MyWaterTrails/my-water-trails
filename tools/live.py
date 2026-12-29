"""The test page as a phone opens it: from a web address, with the chart file read from its real one."""
import asyncio, os, pathlib, subprocess, sys
from playwright.async_api import async_playwright
KEEP = pathlib.Path('tests/out/keep').resolve(); KEEP.mkdir(parents=True, exist_ok=True)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8123', '--bind', '127.0.0.1'], cwd=os.environ['CHART'] + '/preview', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); R = []; pg.on('pageerror', lambda e: print('PAGE ERROR', e))
        pg.on('response', lambda r: R.append((r.status, r.url.split('/')[2], int(r.headers.get('content-length', 0)))) if 'pmtiles' in r.url else None); pg.on('requestfailed', lambda r: print('FAILED', r.url[:120], r.failure) if 'pmtiles' in r.url else None)
        await pg.goto('http://127.0.0.1:8123/index.html?' + sys.argv[-1]); await pg.wait_for_timeout(45000); await pg.screenshot(path=str(KEEP / f'live-{sys.argv[-1]}.jpg'), type='jpeg', quality=85)
        st = await pg.evaluate("[window.__mwt.chartStatus(),window.__mwt.getMap().queryRenderedFeatures({layers:window.__mwt.getMap().getStyle().layers.filter(l=>l.source==='hc-pmt').map(l=>l.id)}).length,document.querySelector('#loc-name').innerText,document.querySelector('#readings').innerText.replace(/\\s+/g,' ')]")
        print(st, 'chart answers', len(R), {s for s, _, _ in R}, {h for _, h, _ in R}, sum(n for _, _, n in R) // 1024, 'KB'); await b.close(); return st[0] == 'ok' and st[1] > 20
ok = asyncio.run(main()); srv.terminate(); print('ok' if ok else 'FAILED'); sys.exit(not ok)
