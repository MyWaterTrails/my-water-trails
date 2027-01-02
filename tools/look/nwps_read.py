# Look only: what the newest nearshore wave run holds near the launches. Changes nothing in the app.
import re,io,gzip,base64,json,urllib.request,subprocess,sys,os
import numpy as np, eccodes as ec
B='https://nomads.ncep.noaa.gov/pub/data/nccf/com/nwps/prod/'
def get(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'water conditions study'}),timeout=120) as r: return r.read()
        except Exception as e: err=e
    print('ERR',u,err); return b''
names=lambda u:re.findall(r'href="([^"?/][^"]*)"',get(u).decode('utf8','replace'))
out={}
for off in ('okx','phi'):
    run=None
    for d in sorted([x for x in names(B) if x.startswith('er.')],reverse=True):
        for hh in sorted(names(B+d+off+'/'),reverse=True):
            if 'CG1/' in names(B+d+off+'/'+hh): run=d+off+'/'+hh; break
        if run: break
    print('RUN',run)
    for cg in names(B+run):
        if cg=='CG0/': continue
        f=[x for x in names(B+run+cg) if x.endswith('.grib2')]
        if not f: continue
        raw=get(B+run+cg+f[0]); open('/tmp/a.grib2','wb').write(raw)
        inv={};keep={};g=None
        with open('/tmp/a.grib2','rb') as h:
            while True:
                m=ec.codes_grib_new_from_file(h)
                if m is None: break
                k=lambda n:ec.codes_get(m,n)
                sn,st=k('shortName'),int(k('endStep')); key=f"{sn}|{k('name')}|{k('units')}|{k('typeOfLevel')}|{k('level')}|{k('discipline')}.{k('parameterCategory')}.{k('parameterNumber')}"
                inv.setdefault(key,[]).append(st)
                if g is None:
                    g={n:k(n) for n in('gridType','Ni','Nj','latitudeOfFirstGridPointInDegrees','longitudeOfFirstGridPointInDegrees','latitudeOfLastGridPointInDegrees','longitudeOfLastGridPointInDegrees','iDirectionIncrementInDegrees','jDirectionIncrementInDegrees','dataDate','dataTime','jScansPositively')}
                    la=np.round(ec.codes_get_array(m,'latitudes'),5).reshape(g['Nj'],g['Ni']); lo=np.round(ec.codes_get_array(m,'longitudes'),5).reshape(g['Nj'],g['Ni']); lo=np.where(lo>180,lo-360,lo)
                    R=np.where((la[:,0]>40.30)&(la[:,0]<41.0))[0]; C=np.where((lo[0]>-74.32)&(lo[0]<-73.35))[0]
                if len(R) and len(C) and st%1==0 and st<=72 and st in (0,3,6,9,10,12,13,14,15,16,17,18,19,20,21,22,23,24,27,30,33,35,36,37,39,40,42,43,45,46,48,51,54,57,58,60):
                    ec.codes_set(m,'missingValue',9999); v=ec.codes_get_values(m).reshape(g['Nj'],g['Ni'])[R[0]:R[-1]+1,C[0]:C[-1]+1]
                    a=np.where((v>9000)|~np.isfinite(v),-999,np.clip(np.round(v*100),-32000,32000)).astype('<i2')
                    keep[f"{key.split('|')[5]}|{sn}|{k('typeOfLevel')}{k('level')}|{st}"]=a
                ec.codes_release(m)
        print('FILE',run+cg+f[0],len(raw),g)
        for key,s in inv.items(): print('   ',key,len(s),min(s),max(s))
        if len(R) and len(C) and keep:
            ks=[x for x in keep]; sh=[len(R),len(C)]
            out[off+cg[:-1]]={'run':run,'grid':g,'lat':la[R,0].tolist(),'lon':lo[0,C].tolist(),'shape':sh,'keys':ks}
            np.save('/tmp/'+off+cg[:-1]+'.npy',np.stack([keep[x] for x in ks]))
import tarfile
json.dump(out,open('/tmp/meta.json','w'))
t=tarfile.open('/tmp/d.tar.xz','w:xz',preset=9)
for f in os.listdir('/tmp'):
    if f.endswith('.npy') or f=='meta.json': t.add('/tmp/'+f,arcname=f)
t.close(); print('SIZE',os.path.getsize('/tmp/d.tar.xz'))
b=base64.b64encode(open('/tmp/d.tar.xz','rb').read()).decode()
print('DATA-BEGIN'); [print(b[i:i+4000]) for i in range(0,len(b),4000)]; print('DATA-END')
