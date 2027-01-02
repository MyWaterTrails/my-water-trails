# Look only: names NOAA's charts print along the shore, and how far the swell reaches in the nearshore model. Changes nothing in the app.
import json,re,os,io,tarfile,base64,urllib.request,urllib.parse,sys
import numpy as np, eccodes as ec
def get(u,n=3):
    for i in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'water conditions study'}),timeout=120) as r: return r.read()
        except Exception as e: err=e
    print('ERR',u[:120],err); return b''
Q={'geometry':'-74.30,40.40,-73.20,40.70','geometryType':'esriGeometryEnvelope','inSR':4326,'outSR':4326,'outFields':'*','where':'1=1','returnGeometry':'true','f':'json','maxAllowableOffset':0.002}
E='https://encdirect.noaa.gov/arcgis/rest/services/encdirect/'
for s in ('enc_harbour','enc_approach','enc_coastal','enc_general'):
    try: L=json.loads(get(E+s+'/MapServer/layers?f=json')); L=L['layers']
    except Exception as e:
        print('NOLIST',s,e); continue
    for l in L:
        if not re.search(r'land_?region|built|land_?area|sea_?area|landmark|restricted',l['name'].replace('.','_').replace(' ','_'),re.I) or l.get('type')!='Feature Layer' : continue
        if re.search('restricted|landmark|sea_?area',l['name'],re.I) : continue
        try: j=json.loads(get(E+s+f"/MapServer/{l['id']}/query?"+urllib.parse.urlencode(Q)))
        except Exception as e: print('NOQ',s,l['name'],e); continue
        for f in j.get('features',[]):
            a=f['attributes'];n=a.get('OBJNAM') or a.get('objnam')
            if not n or n.strip()=='' : continue
            g=f.get('geometry') or {}
            if 'x' in g: x,y,k=g['x'],g['y'],'pt'
            else:
                P=[q for r in (g.get('rings') or g.get('paths') or []) for q in r]
                if not P: continue
                x,y,k=sum(p[0] for p in P)/len(P),sum(p[1] for p in P)/len(P),'area'
            print('NAME',s,l['name'],'|',n,'|',k,round(y,4),round(x,4),a.get('DSNM') or a.get('dsnm') or '')
B='https://nomads.ncep.noaa.gov/pub/data/nccf/com/nwps/prod/'
names=lambda u:re.findall(r'href="([^"?/][^"]*)"',get(u).decode('utf8','replace'))
T=list(range(0,49,3));out={};arr={}
for d in sorted(x for x in names(B) if x.startswith('er.')):
    for hh in sorted(names(B+d+'okx/')):
        for cg in ('CG2/','CG3/'):
            f=[x for x in names(B+d+'okx/'+hh+cg) if x.endswith('.grib2')]
            if not f: print('NONE',d,hh,cg); continue
            open('/tmp/a.grib2','wb').write(get(B+d+'okx/'+hh+cg+f[0])); K={}
            with open('/tmp/a.grib2','rb') as h:
                while True:
                    m=ec.codes_grib_new_from_file(h)
                    if m is None: break
                    k=lambda n:ec.codes_get(m,n); c=(k('discipline'),k('parameterCategory'),k('parameterNumber')); st=int(k('endStep'))
                    if c in((10,0,8),(10,0,3)) and st in T:
                        Ni,Nj=k('Ni'),k('Nj'); ec.codes_set(m,'missingValue',9999); v=ec.codes_get_values(m).reshape(Nj,Ni)
                        K[(c[2],st)]=np.where((v>9000)|~np.isfinite(v),-999,np.round(v*100)).astype('<i2')
                        if cg not in out:
                            la=ec.codes_get_array(m,'latitudes').reshape(Nj,Ni)[:,0];lo=ec.codes_get_array(m,'longitudes').reshape(Nj,Ni)[0];out[cg]={'lat':np.round(la,5).tolist(),'lon':np.round(np.where(lo>180,lo-360,lo),5).tolist()}
                    ec.codes_release(m)
            if K: arr[(d+hh+cg).replace('/','_')]=np.stack([K.get((p,s),np.full((Nj,Ni),-999,'<i2')) for p in(8,3) for s in T]); print('RUN',d,hh,cg,len(K))
np.savez_compressed('/tmp/b.npz',**arr);json.dump(out,open('/tmp/b.json','w'))
t=tarfile.open('/tmp/b.tar.xz','w:xz',preset=9);t.add('/tmp/b.npz',arcname='b.npz');t.add('/tmp/b.json',arcname='b.json');t.close()
b=base64.b64encode(open('/tmp/b.tar.xz','rb').read()).decode();print('SIZE',len(b));print('DATA-BEGIN');[print(b[i:i+4000]) for i in range(0,len(b),4000)];print('DATA-END')
