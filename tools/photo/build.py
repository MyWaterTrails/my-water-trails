"""Builds the even photo for Satellite: Sentinel-2, Sep 3, 2024 (tiles 18TWL TXL TWK TXK), zoom 10 to 13, and at zoom 14 only a patch over the
blue-tinted square in the federal photos near Stamford. One PMTiles file of WebP pictures."""
import numpy as np, io, sys, math
from PIL import Image, ImageDraw, ImageFilter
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
def patch():
    fx=lambda lon:(lon+180)/360*2**22; fy=lambda la:(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*2**22
    ox,oy=int(fx(-73.52)),int(fy(41.14)); P=[(285,272),(921,280),(908,1235),(1005,1235),(1005,1256),(287,1246),(287,1162),(271,1162)] # measured on the federal photos at zoom 14 to 16
    P=[(a+ox,b+oy) for a,b in P]; tx=range(min(p[0] for p in P)//256,max(p[0] for p in P)//256+1); ty=range(min(p[1] for p in P)//256,max(p[1] for p in P)//256+1); D={}
    W,H=len(tx)*256,len(ty)*256; m=Image.new('L',(W,H)); ImageDraw.Draw(m).polygon([(a-tx[0]*256,b-ty[0]*256) for a,b in P],fill=255); m=m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1.5))
    for x in tx:
        for y in ty:
            a=np.load(f'{N}{x//16}-{y//16}.npy',mmap_mode='r'); i,j=x%16*256,y%16*256; im=Image.fromarray(lut[np.asarray(a[:,j:j+256,i:i+256])].transpose(1,2,0)); k=((x-tx[0])*256,(y-ty[0])*256); c=m.crop((*k,k[0]+256,k[1]+256))
            if c.getbbox(): im.putalpha(c); D[14,x,y]=webp(im)
    lon=lambda x:x/2**14*360-180; la=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/2**14))))
    print('patch',len(D),'tiles, bounds',lon(tx[0]),la(ty[-1]+1),lon(tx[-1]+1),la(ty[0])); return D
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
