"""Builds the even photo for Satellite: Sentinel-2, Sep 3, 2024 (tiles 18TWL TXL TWK TXK), zoom 10 to 13, and at zoom 14 only a patch over the
aerial photos: the blue-tinted square near Stamford, open water, and a soft edge around the gaps. One PMTiles file of WebP pictures."""
import numpy as np, io, sys, math
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from concurrent.futures import ProcessPoolExecutor
from pmtiles.writer import Writer; from pmtiles.tile import zxy_to_tileid, TileType, Compression
Q=int(sys.argv[2]); X=range(300,304); Y=range(382,387); N='photo-work/'
lut=np.clip(255*(np.arange(256)/255)**.82,0,255).astype('uint8')
def webp(im,**k): f=io.BytesIO(); im.save(f,'WEBP',quality=Q,method=6,**k); return f.getvalue()
def go(t):
    x0,y0=t; im=Image.fromarray(lut[np.load(f'{N}{x0}-{y0}.npy')].transpose(1,2,0)); out={}
    for z in range(13,9,-1):
        c=2**(z-10); im=im.resize((c*256,c*256),Image.LANCZOS)
        for i in range(c):
            for j in range(c): out[z,x0*c+i,y0*c+j]=webp(im.crop((i*256,j*256,i*256+256,j*256+256)))
    return out
AREAS={'patch-sound':(-73.80,40.86,-73.126,41.25),'patch-bay':(-74.31,40.18,-73.126,40.62)} # where a view up close asks for the patch
def patch():
    """Zoom 14, laid over the aerial photos: all of the tinted square, the open water farther than about a kilometer from land, and a soft edge around
    every gap, so the aerial photos fade into the even one. Clear everywhere else."""
    F=ImageFilter; big=lambda m,k:[m:=m.filter(F.MaxFilter(9)) for _ in range(k)][-1]
    land=Image.fromarray(((np.load('photo-work/land.npy')>700)*255).astype('uint8')).filter(F.MedianFilter(5)) # 64 dots a tile, 29 m each
    gap=Image.open(__file__.rsplit('/',1)[0]+'/gaps.png').point(lambda v:255 if v<128 else 0).resize(land.size,Image.NEAREST)
    away=1-np.asarray(big(land,6).filter(F.GaussianBlur(8)))/255; edge=np.minimum(np.asarray(big(gap,8).filter(F.GaussianBlur(10)))/255,1-np.asarray(big(land,2).filter(F.GaussianBlur(3)))/255)
    soft=Image.fromarray((np.maximum(away,edge)*255).astype('uint8'))
    fx=lambda lon:(lon+180)/360*2**22; fy=lambda la:(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*2**22
    ox,oy=int(fx(-73.52)),int(fy(41.14)); P=[(285,272),(921,280),(908,1235),(1005,1235),(1005,1256),(287,1246),(287,1162),(271,1162)] # the tinted square, measured on the federal photos at zoom 14 to 16
    P=[(a+ox,b+oy) for a,b in P]; D={}; none=webp(Image.new('RGBA',(256,256),(0,0,0,0))); n=0
    for w,so,e,no in AREAS.values():
        for x in range(int(fx(w))//256,int(fx(e))//256+1):
            for y in range(int(fy(no))//256,int(fy(so))//256+1):
                i,j=(x-4800)*64,(y-6112)*64; big_=soft.crop((i-4,j-4,i+68,j+68)).resize((288,288),Image.BICUBIC).crop((16,16,272,272))
                t=Image.new('L',(272,272)); ImageDraw.Draw(t).polygon([(a-x*256+8,b-y*256+8) for a,b in P],fill=255); t=t.filter(F.MaxFilter(7)).filter(F.GaussianBlur(1.5)).crop((8,8,264,264)); c=ImageChops.lighter(big_,t).point(lambda v:0 if v<4 else v)
                if not c.getbbox(): D[14,x,y]=none; continue
                q=np.load(f'{N}{x//16}-{y//16}.npy',mmap_mode='r'); i,j=x%16*256,y%16*256; im=Image.fromarray(lut[np.asarray(q[:,j:j+256,i:i+256])].transpose(1,2,0)); im.putalpha(c); D[14,x,y]=webp(im); n+=1
    lon=lambda x:x/2**14*360-180; la=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/2**14))))
    print('patch',len(D),'tiles,',n,'with a picture,',sum(len(v) for v in D.values() if v!=none)//1000,'kB'); return D
if __name__=='__main__':
    D=patch()
    with ProcessPoolExecutor(4) as ex:
        for d in ex.map(go,[(x,y) for x in X for y in Y]): D.update(d)
    la=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/1024)))); B=(X[0]/1024*360-180,la(Y[-1]+1),(X[-1]+1)/1024*360-180,la(Y[0]))
    with open(sys.argv[1],'wb') as f:
        w=Writer(f)
        for k in sorted(D,key=lambda k:zxy_to_tileid(*k)): w.write_tile(zxy_to_tileid(*k),D[k])
        e=lambda v:int(v*1e7)
        w.finalize({'tile_type':TileType.WEBP,'tile_compression':Compression.NONE,'min_zoom':10,'max_zoom':14,'min_lon_e7':e(B[0]),'min_lat_e7':e(B[1]),'max_lon_e7':e(B[2]),'max_lat_e7':e(B[3]),'center_zoom':10,'center_lon_e7':e(-74.0),'center_lat_e7':e(40.7)},{'name':'MWT even photo','attribution':'Contains modified Copernicus Sentinel data 2024','description':'Sentinel-2 L2A true color, September 3, 2024, tiles 18TWL 18TXL 18TWK 18TXK'})
    print(len(D),'tiles, bounds',B)
