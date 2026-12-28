"""Is a point on the water, as each map style draws it? Shared by the land tests. In Standard: the street map's water with no pier,
building, sand, wetland or airport ground on top. In Nautical Chart: NOAA's depth areas, channels and stripes, or the street map's
water beyond them, with no pier, pontoon or floating dock on top. Both are read while Nautical Chart shows, since the street map stays
underneath it."""
WATER = """window.__wet=(()=>{const m=window.__mwt.getMap(),ls=m.getStyle().layers,has=(l,s)=>l['source-layer']===s;
  const own=ls.filter(l=>!l.id.startsWith('hc-')&&l.type!=='symbol'),chart=ls.filter(l=>l.id.startsWith('hc-')&&l.type==='fill');
  const w1=own.filter(l=>has(l,'water')&&l.type==='fill').map(l=>l.id),d1=own.filter(l=>['building','aeroway','landcover'].some(s=>has(l,s))||(has(l,'transportation')&&l.type==='fill')).map(l=>l.id);
  const w2=chart.filter(l=>/^hc-pmt-(depth|dredged|unsurv)$/.test(l.id)||l.id.startsWith('hc-nodepth')||has(l,'water')).map(l=>l.id),d2=chart.filter(l=>/^hc-pmt-(struct|pontoon|fdock|hulk|pylona)$/.test(l.id)).map(l=>l.id);
  const at=(x,y,w,d)=>{const f=m.queryRenderedFeatures([x,y],{layers:[...w,...d]});return f.some(q=>w.includes(q.layer.id))&&!f.some(q=>d.includes(q.layer.id))};
  return {std:(x,y)=>at(x,y,w1,d1),chart:(x,y)=>at(x,y,w2,d2),layers:[w1.length,d1.length,w2.length,d2.length]}})()"""
SETTLED = "(()=>{const m=window.__mwt.getMap();return !!m && m.loaded() && m.areTilesLoaded()})()"

async def chart_on(pg):
    await pg.evaluate("window.__mwt.set({base:'chart',sheet:'map'})")
    await pg.wait_for_function("window.__mwt.getMap().getLayer('hc-pmt-depth')", timeout=90000)

async def jump(pg, c, z, rest=700):
    await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
    ok = True
    try: await pg.wait_for_function(SETTLED, timeout=30000)
    except Exception: ok = False; print('  (map still loading after 30 s)', c, z)
    await pg.wait_for_timeout(rest); return ok
