# Look only: the nearshore wave model against what buoy 44065 measured, and how NOAA's smaller download works. Changes nothing in the app.
import re,json,urllib.request,time,datetime as D
import numpy as np, eccodes as ec
B='https://nomads.ncep.noaa.gov/pub/data/nccf/com/nwps/prod/'
def get(u,n=3):
    err=None
    for i in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'water conditions study'}),timeout=180) as r: return r.read()
        except Exception as e: err=e; time.sleep(3)
    print('ERR',u,err); return b''
def rows(u): return re.findall(r'href="([^"?/][^"]*)"[^>]*>.*?</a>\s*([^\n<]*)',get(u).decode('utf8','replace'))
obs={}
for l in get('https://www.ndbc.noaa.gov/data/realtime2/44065.txt').decode().splitlines()[2:900]:
    p=l.split()
    if p[8]!='MM': obs[D.datetime(*map(int,p[:5]))]=(float(p[8]),None if p[9]=='MM' else float(p[9]),None if p[11]=='MM' else float(p[11]))
print('OBS',len(obs),min(obs),max(obs))
pairs=[]
for d in sorted(x for x,_ in rows(B) if x.startswith('er.')):
    for hh,_ in rows(B+d+'okx/'):
        u=B+d+'okx/'+hh+'CG1/'; f=[(x,t) for x,t in rows(u) if x.endswith('.grib2')]
        if not f: print('NO',d,hh); continue
        g2=rows(B+d+'okx/'+hh+'CG2/'); print('RUN',d,hh,f[0][1].strip(),'| CG2',[t.strip() for x,t in g2])
        open('/tmp/a','wb').write(get(u+f[0][0])); run=D.datetime.strptime(d[3:11]+hh[:2],'%Y%m%d%H')
        with open('/tmp/a','rb') as h:
            ix=None;V={}
            while True:
                m=ec.codes_grib_new_from_file(h)
                if m is None: break
                sn,st=ec.codes_get(m,'shortName'),int(ec.codes_get(m,'endStep'))
                if sn in('swh','perpw','dirpw','shts') and st<=48:
                    if ix is None:
                        la=ec.codes_get_array(m,'latitudes');lo=ec.codes_get_array(m,'longitudes');lo=np.where(lo>180,lo-360,lo); ix=int(np.argmin((la-40.369)**2+((lo+73.703)*.76)**2)); print('   point',la[ix],lo[ix])
                    V[(sn,st)]=float(ec.codes_get_values(m)[ix])
                ec.codes_release(m)
        for st in range(0,49):
            if ('swh',st) not in V: continue
            t=run+D.timedelta(hours=st); c=[k for k in obs if abs((k-t).total_seconds())<=1200]
            if c:
                k=min(c,key=lambda k:abs((k-t).total_seconds())); pairs.append((run.isoformat(),st,V[('swh',st)],V.get(('perpw',st)),V.get(('dirpw',st)),*obs[k]))
print('PAIRS',json.dumps(pairs))
a=np.array([[p[1],p[2],p[5]] for p in pairs])
for lo_,hi in((0,12),(13,24),(25,48)):
    q=a[(a[:,0]>=lo_)&(a[:,0]<=hi)]
    if len(q): e=(q[:,1]-q[:,2])*3.2808; print('HOURS',lo_,hi,'n',len(q),'bias ft',e.mean().round(2),'mean abs',abs(e).mean().round(2),'worst',abs(e).max().round(2))
d=sorted(x for x,_ in rows(B) if x.startswith('er.'))[-1]; hh=rows(B+d+'okx/')[-1][0]
for cg,fn in(('CG2','cg2'),('CG1','cg1')):
    u=f'https://nomads.ncep.noaa.gov/cgi-bin/filter_ernwps.pl?dir=%2F{d}okx%2F{hh}{cg}&file=nwps.t{hh[:2]}z.{fn}.okx.grib2&var_HTSGW=on&var_PERPW=on&var_DIRPW=on&var_SWELL=on&lev_surface=on'
    b=get(u,1); print('FILTER',cg,len(b),b[:4])
