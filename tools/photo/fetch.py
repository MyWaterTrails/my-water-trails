import sys, json, math, os, numpy as np, rasterio, pathlib
from rasterio.vrt import WarpedVRT
from rasterio.warp import Resampling
from rasterio.transform import from_origin
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif',CURL_CA_BUNDLE=os.path.expanduser('~/.ccr/ca-bundle.crt'))
W=20037508.342789244; b={k:('','','',f'sentinel-s2-l2a-cogs/18/T/{k[1:]}/2024/9/S2A_18{k}_20240903_0_L2A/') for k in ('TWL','TXL','TWK','TXK')}; X=range(299,305); Y=range(380,387); Z=14; r=2*W/256/2**Z; n=16*256
def block(t):
    X,Y=t; T=from_origin(-W+X*n*r,W-Y*n*r,r,r); o=np.zeros((3,n,n),'uint8')
    for k in ('TWL','TXL','TWK','TXK'):
        with rasterio.open('/vsicurl/https://sentinel-cogs.s3.us-west-2.amazonaws.com/'+b[k][3]+'TCI.tif') as s, WarpedVRT(s,crs='EPSG:3857',transform=T,width=n,height=n,resampling=Resampling.cubic,nodata=0) as v: a=v.read()
        m=o.max(0)==0; o[:,m]=a[:,m]
    np.save(f'photo-work/{X}-{Y}.npy',o); return t,round(float((o.max(0)==0).mean()),3)
if __name__=='__main__':
    os.makedirs('photo-work',exist_ok=True)
    with ProcessPoolExecutor(4) as ex:
        for q in ex.map(block,[(x,y) for x in X for y in Y]): print(q,flush=True)
