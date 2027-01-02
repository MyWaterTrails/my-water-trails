# Look only: water depth at the nearshore points, from NOAA's own elevation service. Changes nothing in the app.
import json,urllib.request,urllib.parse
P=json.load(open('tools/look/points.json'))
def q(svc,pts):
    g=json.dumps({'points':[[p['lon'],p['lat']] for p in pts],'spatialReference':{'wkid':4326}})
    u=f'https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/{svc}/ImageServer/getSamples?'+urllib.parse.urlencode({'geometry':g,'geometryType':'esriGeometryMultipoint','returnFirstValueOnly':'true','outFields':'*','f':'json'})
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'water conditions study'}),timeout=90) as r: return json.load(r)
    except Exception as e: return {'error':str(e)}
for s in ('DEM_all','DEM_global_mosaic'):
    for i in range(0,len(P),20):
        j=q(s,P[i:i+20]); 
        if 'samples' not in j: print('BAD',s,str(j)[:300]); break
        for x in j['samples']: p=P[i+x['locationId']]; a=x.get('attributes') or {}; print('DEPTH',s,p['id'],p['lat'],p['lon'],x['value'],{k:a[k] for k in a if k in('Name','CellsizeArcseconds','VerticalDatum','DemName','Title')})
import re
for d in('er.20270102/',):
    try: print('OKX',re.findall(r'href="(\d\d)/"[^>]*>.*?</a>\s*([^\n<]*)',urllib.request.urlopen('https://nomads.ncep.noaa.gov/pub/data/nccf/com/nwps/prod/'+d+'okx/',timeout=60).read().decode()))
    except Exception as e: print(e)
