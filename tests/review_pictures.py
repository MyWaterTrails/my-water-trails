"""Pictures for the arrow review, and what the sheet says at three Harlem River launches (look only). Usage: review_pictures.py <tag> [lon lat zoom name]..."""
import asyncio, base64, json, sys
from playwright.async_api import async_playwright
from live import open_app
from water import jump
ARGS = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']
tag, a = (sys.argv + ['x'])[1], sys.argv[2:]; VIEWS = [(float(a[i]), float(a[i + 1]), float(a[i + 2]), a[i + 3]) for i in range(0, len(a), 4)]
async def send(name, raw):
    d = base64.b64encode(raw).decode(); print(f'P|START {tag}-{name}')
    for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(0.06)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 393, 'height': 560}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000)
        for x, y, z, n in VIEWS:
            await jump(pg, [x, y], z, 14000)
            r = await pg.evaluate("()=>{const m=window.__mwt.getMap(),c=m.getContainer();return {t:window.__mwt.S.t,rows:window.__arrows().filter(a=>a.k==='cur').filter(a=>{const p=m.project(a.at);return p.x>0&&p.y>0&&p.x<c.clientWidth&&p.y<c.clientHeight}).map(a=>[a.id,a.name,a.dir,a.compact,a.orig,a.at])}}")
            print(tag, n, z, json.dumps(r)[:3000], flush=True)
            await pg.evaluate("()=>{for(const a of window.__arrows())0;const m=window.__mwt.getMap(),s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.id='rv';s.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:9999';for(const a of window.__arrows()){if(a.k!=='cur')continue;const p=m.project(a.orig),q=m.project(a.at),k=document.createElementNS('http://www.w3.org/2000/svg','line');k.setAttribute('x1',p.x);k.setAttribute('y1',p.y);k.setAttribute('x2',q.x);k.setAttribute('y2',q.y);k.setAttribute('stroke','#E5007D');k.setAttribute('stroke-width',2);s.append(k);const c=document.createElementNS('http://www.w3.org/2000/svg','circle');c.setAttribute('cx',p.x);c.setAttribute('cy',p.y);c.setAttribute('r',4);c.setAttribute('fill','#E5007D');c.setAttribute('stroke','#fff');c.setAttribute('stroke-width','1.5');s.append(c)}m.getContainer().append(s)}")
            await send(n + '-dots', await pg.screenshot(type='jpeg', quality=72)); await pg.evaluate("document.querySelector('#rv').remove()"); await send(n, await pg.screenshot(type='jpeg', quality=72))
        if tag == 'places':
            for i in ('muscota-marsh-dock', 'west-202nd-st-kayak-launch', 'swindler-cove-park-boat-landing', 'rock-dock-landing', 'randalls-island-beach'):
                ok = await pg.evaluate("i=>{try{window.__mwt.openPlace(i);window.__mwt.set({sheet:'expanded'});return true}catch(e){return String(e)}}", i); await pg.wait_for_timeout(9000)
                print('PLACE', i, ok, json.dumps(await pg.evaluate("()=>document.querySelector('#sheet').innerText.replace(/\\s+/g,' ').slice(0,2600)")), flush=True)
        await b.close()
if __name__ == '__main__': asyncio.run(main())
