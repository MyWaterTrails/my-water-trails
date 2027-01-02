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
        c=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=3,timezone_id='America/New_York',is_mobile=True,has_touch=True);pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
        await pg.goto(pathlib.Path('/tmp/app/index.html').as_uri()+'#explore');await pg.wait_for_timeout(9000)
        t=await pg.evaluate("document.body.innerText.slice(0,300)");print('START',t.replace('\n',' | '))
        try: await pg.get_by_text('Skip to the map').click(timeout=3000)
        except Exception as e: print('no skip')
        await pg.evaluate("window.__mwt.pick('rockaway-point-kayak-launch')");await pg.wait_for_timeout(9000)
        pics=[('a',-73.868,40.581,11.05),('b',-73.885,40.57,10.0),('c',-73.84,40.585,12.2)]
        for n,lo,la,z in pics:
            await pg.evaluate(f"window.__mwt.getMap().jumpTo({{center:[{lo},{la}],zoom:{z},bearing:0}})");await pg.wait_for_timeout(7000)
            for i in range(12):
                if await pg.evaluate("window.__mwt.getMap().areTilesLoaded()"): break
                await pg.evaluate("window.__mwt.getMap().panBy([0,1],{duration:0})");await pg.wait_for_timeout(3000)
            print('TILES',i,await pg.evaluate("window.__mwt.getMap().areTilesLoaded()"));await pg.wait_for_timeout(5000)
            r=await pg.evaluate(DRAW,MK);print('PIC',n,z,json.dumps(r))
            await pg.screenshot(path=f'/tmp/{n}.jpg',type='jpeg',quality=82)
        print('ERRS',errs[:3]);await b.close()
asyncio.run(main())
import tarfile,os
t=tarfile.open('/tmp/p.tar','w');[t.add(f'/tmp/{n}.jpg',arcname=f'{n}.jpg') for n in 'abc' if os.path.exists(f'/tmp/{n}.jpg')];t.close()
s=base64.b64encode(open('/tmp/p.tar','rb').read()).decode();print('SIZE',len(s));print('DATA-BEGIN');[print(s[i:i+4000]) for i in range(0,len(s),4000)];print('DATA-END')
