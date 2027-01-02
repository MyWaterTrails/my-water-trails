# Look only: a drawing of wave markers on the running app, with the real street map and live currents. Changes nothing in the app.
import asyncio,json,base64,pathlib
from playwright.async_api import async_playwright
MK=json.load(open('tools/look/marks.json'))
DRAW="""(MK)=>{const m=window.__mwt.getMap(),box=m.getCanvasContainer();document.querySelectorAll('.wvx').forEach(e=>e.remove());
 if(!document.getElementById('wvs')){const s=document.createElement('style');s.id='wvs';s.textContent='.wvx{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;display:grid;place-items:center;border:0;background:none;padding:0;z-index:5}.wvx svg{width:28px;height:28px;padding:5px;box-sizing:border-box;border-radius:50%;background:#0B2230;color:#79D1FF;box-shadow:0 0 0 2px #fff,0 1px 4px #0006}';document.head.append(s)}
 const wid=(m.getStyle().layers||[]).filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id),out=[];
 for(const k of MK){let p=m.project([k.lo,k.la]);const r=m.getContainer().getBoundingClientRect();let w=null;try{w=m.queryRenderedFeatures([p.x,p.y],{layers:wid}).length>0}catch(e){}
  const el=document.createElement('button');el.className='wvx';el.style.left=p.x+'px';el.style.top=p.y+'px';el.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M2 9.5q4-7 8 0t8 0 4 0M2 16.5q4-7 8 0t8 0 4 0"/></svg>';box.append(el);
  const near=[...document.querySelectorAll('.mk')].filter(e=>getComputedStyle(e).visibility!=='hidden').map(e=>{const b=e.getBoundingClientRect(),l=e.querySelector('.lbl:not([hidden])');const lb=l?l.getBoundingClientRect():null;const cx=p.x+r.left,cy=p.y+r.top;const gap=(q)=>Math.hypot(Math.max(q.left-cx,0,cx-q.right),Math.max(q.top-cy,0,cy-q.bottom));return [e.className.replace('maplibregl-marker','').replace(/maplibregl\\S+/g,'').trim(),e.getAttribute('aria-label').slice(0,40),Math.round(Math.hypot((b.left+b.right)/2-cx,(b.top+b.bottom)/2-cy)),lb&&lb.width?Math.round(gap(lb)):null]}).filter(x=>x[2]<46||(x[3]!=null&&x[3]<16)).slice(0,5);
  if(p.x>-20&&p.y>-20&&p.x<r.width+20&&p.y<r.height+20)out.push([k.n,Math.round(p.x),Math.round(p.y),w,near])}
 return out}"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox','--use-gl=swiftshader','--enable-unsafe-swiftshader'])
        c=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=3,timezone_id='America/New_York',is_mobile=True,has_touch=True);pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
        await pg.goto(pathlib.Path('/tmp/app/index.html').as_uri()+'#explore');await pg.wait_for_timeout(9000)
        t=await pg.evaluate("document.body.innerText.slice(0,300)");print('START',t.replace('\n',' | '))
        try: await pg.get_by_text('Skip to the map').click(timeout=3000)
        except Exception as e: print('no skip')
        await pg.evaluate("window.__mwt.pick('rockaway-point-kayak-launch')");await pg.wait_for_timeout(9000)
        pics=[('a',-73.878,40.545,11.05),('b',-73.79,40.50,10.0),('c',-73.862,40.557,12.3)]
        for n,lo,la,z in pics:
            await pg.evaluate(f"window.__mwt.getMap().jumpTo({{center:[{lo},{la}],zoom:{z},bearing:0}})");await pg.wait_for_timeout(16000)
            r=await pg.evaluate(DRAW,MK);print('PIC',n,z,json.dumps(r))
            await pg.screenshot(path=f'/tmp/{n}.jpg',type='jpeg',quality=82)
        print('ERRS',errs[:3]);await b.close()
asyncio.run(main())
import tarfile,os
t=tarfile.open('/tmp/p.tar','w');[t.add(f'/tmp/{n}.jpg',arcname=f'{n}.jpg') for n in 'abc' if os.path.exists(f'/tmp/{n}.jpg')];t.close()
s=base64.b64encode(open('/tmp/p.tar','rb').read()).decode();print('SIZE',len(s));print('DATA-BEGIN');[print(s[i:i+4000]) for i in range(0,len(s),4000)];print('DATA-END')
