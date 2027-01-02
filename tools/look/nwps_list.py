# Look only: which nearshore wave runs NOAA has on its server now. Changes nothing in the app.
import re,urllib.request,sys
B='https://nomads.ncep.noaa.gov/pub/data/nccf/com/nwps/prod/'
def ls(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'water conditions study'}),timeout=60) as r: return r.read().decode('utf8','replace')
        except Exception as e: err=e
    print('ERR',u,err); return ''
def rows(h): return [(m[1],m[2].strip()) for m in re.finditer(r'href="([^"?/][^"]*)"[^>]*>.*?</a>\s*([^\n<]*)',h)]
top=rows(ls(B)); print('TOP',top)
for d,_ in top:
    if not d.startswith('er.'): continue
    o=rows(ls(B+d)); print(d,[x for x,_ in o])
    for off in('okx/','phi/'):
        if not any(x==off for x,_ in o): continue
        for hh,t in rows(ls(B+d+off)):
            g=rows(ls(B+d+off+hh)); print('  ',d,off,hh,t,'->',[x for x,_ in g])
            for c,_ in g:
                if c.endswith('/'): print('      ',c,rows(ls(B+d+off+hh+c)))
