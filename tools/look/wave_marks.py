# Look only: a drawing of wave markers on the running app, with the real street map and live currents. Changes nothing in the app.
import asyncio,json,base64,pathlib
from playwright.async_api import async_playwright
MK=json.load(open('tools/look/marks.json'))
DRAW="""(MK)=>{const m=window.__mwt.getMap(),box=m.getCanvasContainer();document.querySelectorAll('.wvx').forEach(e=>e.remove());
 if(!document.getElementById('wvs')){const s=document.createElement('style');s.id='wvs';s.textContent='.wvx{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;display:grid;place-items:center;border:0;background:none;padding:0;z-index:5}.wvx span{width:28px;height:28px;display:grid;place-items:center;border-radius:50%;background:#0B2230;color:#79D1FF;box-shadow:0 0 0 2px #fff,0 1px 4px #0006}.wvx svg{width:20px;height:20px;overflow:visible}';document.head.append(s)}
 const wid=(m.getStyle().layers||[]).filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id),out=[],R=m.getContainer().getBoundingClientRect(),done=[];
 const wet=(x,y)=>{try{return m.queryRenderedFeatures([x,y],{layers:wid}).length>0}catch(e){return null}};
 const pins=[],boxes=[];for(const e of document.querySelectorAll('.mk')){if(getComputedStyle(e).visibility==='hidden')continue;const b=e.getBoundingClientRect(),c=[(b.left+b.right)/2-R.left,(b.top+b.bottom)/2-R.top],cur=e.classList.contains('cur');pins.push([...c,cur?(e.classList.contains('compact')?26:36):26]);const l=e.querySelector('.lbl:not([hidden])');if(l){const q=l.getBoundingClientRect();if(q.width)boxes.push([q.left-R.left,q.top-R.top,q.right-R.left,q.bottom-R.top])}}
 const clear=(x,y)=>pins.every(p=>Math.hypot(p[0]-x,p[1]-y)>=p[2])&&boxes.every(q=>Math.hypot(Math.max(q[0]-x,0,x-q[2]),Math.max(q[1]-y,0,y-q[3]))>=17)&&done.every(d=>Math.hypot(d[0]-x,d[1]-y)>=44);
 for(const k of MK){const p=m.project([k.lo,k.la]);if(p.x<-20||p.y<-20||p.x>R.width+20||p.y>R.height+20)continue;
  let best=null;for(let r=0;r<=40&&!best;r+=4)for(const t of [90,70,110,50,130,30,150]){const x=p.x+r*Math.cos(t*Math.PI/180),y=p.y+r*Math.sin(t*Math.PI/180);if(wet(x,y)!==false&&clear(x,y)){best=[x,y,r];break}}
  if(!best){out.push([k.n,'put away']);continue}done.push(best);
  const el=document.createElement('button');el.className='wvx';el.style.left=best[0]+'px';el.style.top=best[1]+'px';el.innerHTML='<span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M2 18.5c4 0 6-3.5 7.5-7.5S13.5 5 17 5.5c2.5.4 4 2.3 4 4.300-2-1.500-5-1-5.800 1.400-.9 2.700 1.300 7.300 6.800 7.300"/></svg></span>';box.append(el);
  out.push([k.n,Math.round(best[0]),Math.round(best[1]),'moved',best[2],wet(best[0],best[1])])}
 return out}"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox','--use-gl=swiftshader','--enable-unsafe-swiftshader'])
        c=await b.new_context(viewport={'width':393,'height':925},device_scale_factor=3,timezone_id='America/New_York',is_mobile=True,has_touch=True);pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
        await pg.goto(pathlib.Path('/tmp/app/index.html').as_uri()+'#explore');await pg.wait_for_timeout(9000)
        t=await pg.evaluate("document.body.innerText.slice(0,300)");print('START',t.replace('\n',' | '))
        try: await pg.get_by_text('Skip to the map').click(timeout=3000)
        except Exception as e: print('no skip')
        await pg.evaluate("window.__mwt.pick('rockaway-point-kayak-launch')");await pg.wait_for_timeout(9000)
        await pg.evaluate("()=>{const s=document.createElement('style');s.textContent='.ctrls{margin-top:73px!important}#ov-layers{margin-top:73px!important}';document.head.append(s)}")
        async def go(lo,la,z):
            await pg.evaluate(f"window.__mwt.getMap().jumpTo({{center:[{lo},{la}],zoom:{z},bearing:0}})");await pg.wait_for_timeout(7000)
            for i in range(12):
                if await pg.evaluate("window.__mwt.getMap().areTilesLoaded()"): break
                await pg.wait_for_timeout(3000)
            await pg.wait_for_timeout(5000)
        async def shot(n): await pg.screenshot(path=f'/tmp/{n}.jpg',type='jpeg',quality=84,clip=dict(x=0,y=0 if n[0]=='s' else 73,width=393,height=852))
        for n,lo,la,z in [('a',-73.880,40.592,11.05),('b',-73.885,40.585,10.0)]:
            await go(lo,la,z);r=await pg.evaluate(DRAW,MK);print('PIC',n,z,json.dumps(r));await shot(n)
        await go(-73.880,40.592,11.05);await pg.evaluate(DRAW,MK)
        ROW="""(on)=>{const ov=document.querySelector('#ov-layers'),r=ov.querySelector('[data-layer=spatial]');ov.querySelector('#wvrow')?.remove();const n=r.cloneNode(true);n.id='wvrow';n.setAttribute('aria-checked',String(on));n.querySelector('b').textContent='Swell & Waves';n.querySelector('small').textContent='NWS wave forecast. Markers at ocean beaches and the section in the sheet.';
          n.querySelector('.lic2').innerHTML='<span style="width:26px;height:26px;display:grid;place-items:center;border-radius:50%;background:#0B2230;color:#79D1FF;box-shadow:0 0 0 2px #fff"><svg viewBox="0 0 24 24" style="width:18px;height:18px;overflow:visible" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M2 18.5c4 0 6-3.5 7.5-7.5S13.5 5 17 5.5c2.5.4 4 2.3 4 4.3-2-1.5-5-1-5.8 1.4-.9 2.7 1.3 7.3 6.8 7.3"/></svg></span>';
          r.after(n);ov.scrollTop=0;return [ov.scrollTop,ov.scrollHeight,ov.clientHeight,n.getBoundingClientRect().height]}"""
        await pg.click('#c-layers');await pg.wait_for_timeout(1200);print('LAY',await pg.evaluate(ROW,True));await shot('l1')
        print('LAY',await pg.evaluate(ROW,False));await shot('l0')
        await pg.evaluate("document.querySelector('#ov-layers .x').click()");await pg.wait_for_timeout(600)
        for n,hide in (('s1',False),('s0',True)):
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})");await pg.wait_for_timeout(5000)
            print('SHEET',n,await pg.evaluate("""(h)=>{const e=document.querySelector('#g-swell');let s=e.parentElement;while(s&&!(s.scrollHeight>s.clientHeight+50&&/auto|scroll/.test(getComputedStyle(s).overflowY)))s=s.parentElement;const nx=e.nextElementSibling,pv=e.previousElementSibling;if(h)e.style.display='none';const t=(h?nx:e).getBoundingClientRect().top;s.scrollTop+=t-560;return [pv&&pv.id+pv.className,nx&&nx.id+nx.className,[...s.querySelectorAll('h2,h3')].map(x=>x.textContent.trim()).slice(0,14)]}""",hide));await pg.wait_for_timeout(1500);await shot(n)
        print('ERRS',errs[:3]);await b.close()
asyncio.run(main())
import tarfile,os
t=tarfile.open('/tmp/p.tar','w');[t.add(f'/tmp/{n}.jpg',arcname=f'{n}.jpg') for n in ('a','b','l1','l0','s1','s0') if os.path.exists(f'/tmp/{n}.jpg')];t.close()
s=base64.b64encode(open('/tmp/p.tar','rb').read()).decode();print('SIZE',len(s));print('DATA-BEGIN');[print(s[i:i+4000]) for i in range(0,len(s),4000)];print('DATA-END')
