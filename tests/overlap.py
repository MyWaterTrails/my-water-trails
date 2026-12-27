"""One check shared by the map tests: does any current speed cover something it must not?"""
# Every speed on the map against everything it must not touch: other arrows and speeds, pins, buttons, the sheet and the edge.
# An arrow is tested on its own outline, not its box. Zoomed out past 12, a speed may lie over a launch pin without a name,
# except the selected arrow's and the open place's station's. Returns what is covered, as text.
OVER = """()=>{const map=document.querySelector('#map').getBoundingClientRect(),sheet=document.querySelector('#sheet').getBoundingClientRect(),nav=document.querySelector('#nav').getBoundingClientRect(),side=innerWidth>=900,out=[];
  const vis=e=>e&&!e.hidden&&getComputedStyle(e).display!=='none'&&e.getBoundingClientRect().width>0,name=e=>(e.getAttribute('aria-label')||e.id||'').slice(0,34);
  const cur=[...document.querySelectorAll('.mk.cur:not(.off):not(.still)')].map(e=>{const g=e.querySelector('.arw path, .arw rect'),l=e.querySelector('.lbl');if(!g)return null;const m=g.getScreenCTM(),n=g.getTotalLength(),s=g.ownerSVGElement,pts=[];for(let i=0;i<60;i++){const q=g.getPointAtLength(n*i/60),p=s.createSVGPoint();p.x=q.x;p.y=q.y;const t=p.matrixTransform(m);pts.push([t.x,t.y])}return {e,pts,l:vis(l)?l.getBoundingClientRect():null}}).filter(Boolean);
  const hit=(a,b)=>a.left<b.right-1&&a.right>b.left+1&&a.top<b.bottom-1&&a.bottom>b.top+1,far=window.__mwt.getMap().getZoom()<12,named=e=>e.classList.contains('ref')||(e.querySelector('.lbl')&&!e.querySelector('.lbl').hidden),first=e=>e.classList.contains('sel')||e.dataset.focus==='1';
  const solid=[...document.querySelectorAll('.ctrls .ctrl, .mk.place i, #map-badge')].filter(vis);
  const seen=r=>r.right>map.left&&r.left<map.right&&r.bottom>map.top&&r.top<(side?map.bottom:Math.min(sheet.top,nav.top));
  for(const a of cur){const r=a.l;if(!r||!seen(r))continue;const w=name(a.e);
    if(r.left<map.left-1||r.right>map.right+1||r.top<map.top-1||(!side&&r.bottom>Math.min(sheet.top,nav.top)+1))out.push(w+' is cut off');
    if(side&&hit(r,sheet))out.push(w+' is under the panel');
    for(const s of solid)if(!(far&&s.closest('.mk.place')&&!named(s.closest('.mk.place'))&&!first(a.e))&&hit(r,s.getBoundingClientRect()))out.push(w+' covers '+(name(s)||name(s.parentElement)));
    for(const b of cur)if(b!==a){if(b.l&&hit(r,b.l)&&cur.indexOf(a)<cur.indexOf(b))out.push(w+' and '+name(b.e));if(b.pts.some(([x,y])=>x>r.left+1&&x<r.right-1&&y>r.top+1&&y<r.bottom-1))out.push(w+' covers the arrow of '+name(b.e))}}
  return out}"""
