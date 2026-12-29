"""Land and water in the even photo, from its near-infrared picture (water takes in that light, land gives it back). 64 dots to a zoom 14 tile. Usage: land.py land.npy"""
import sys, math, os, numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.warp import Resampling
from rasterio.transform import from_origin
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif',CURL_CA_BUNDLE=os.path.expanduser('~/.ccr/ca-bundle.crt'))
W=20037508.342789244; r=2*W/64/2**14; w,h=64*64,80*64; T=from_origin(-W+4800*64*r,W-6112*64*r,r,r); o=np.zeros((h,w),'uint16')
for k in ('TWL','TXL','TWK','TXK'):
    with rasterio.open(f'/vsicurl/https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/18/T/{k[1:]}/2024/9/S2A_18{k}_20240903_0_L2A/B08.tif') as s, WarpedVRT(s,crs='EPSG:3857',transform=T,width=w,height=h,resampling=Resampling.average,nodata=0) as v: a=v.read(1)
    m=o==0; o[m]=a[m]
np.save(sys.argv[1],o); print(o.shape,[int(np.percentile(o,q)) for q in (5,25,40,50,60,75,95)])
