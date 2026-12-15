"""Build a continuous XYZ relief/depth tile pyramid from verified numerical grids.
No invented high-resolution depths. Tiles are generated into the deployment artifact, not git.
"""
import json,base64,math,pathlib,sys
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject,Resampling
ROOT=pathlib.Path(__file__).resolve().parents[1]
R=20037508.342789244; SIZE=512
STOPS=np.array([0,50,200,500,1000,2000,4000,7000]); COLORS=np.array([[175,217,225],[118,181,204],[77,143,179],[52,111,155],[39,87,131],[28,65,106],[21,48,85],[15,34,65]])
BANDS=np.array([[224,244,249],[204,232,236],[145,211,231],[84,169,213],[40,117,173],[32,76,130],[25,54,95],[16,33,62]])
def load(path):
 a=json.loads(path.read_text()); d=np.frombuffer(base64.b64decode(a['values']),'<i2').reshape(a['h'],a['w']).astype('float32'); d[d<=0]=np.nan
 t=from_origin(a['west']-a['dx']/2,a['north']+a['dy']/2,a['dx'],a['dy']); return a,d,t

def project(src,transform,dst,dt):
 reproject(src,dst,src_transform=transform,src_crs='EPSG:4326',src_nodata=np.nan,dst_transform=dt,dst_crs='EPSG:3857',dst_nodata=np.nan,resampling=Resampling.bilinear)
def tilexy(lon,lat,z):
 n=2**z;return int((lon+180)/360*n),int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
def bounds(a):return (a['west']-a['dx']/2,a['north']-(a['h']-.5)*a['dy'],a['west']+(a['w']-.5)*a['dx'],a['north']+a['dy']/2)
def render(d,res):
 valid=np.isfinite(d); v=np.where(valid,d,0); center=v[1:-1,1:-1]; good=valid[1:-1,1:-1]
 def neighbor(q,m):return np.where(m,q,center)
 dx=(neighbor(v[1:-1,2:],valid[1:-1,2:])-neighbor(v[1:-1,:-2],valid[1:-1,:-2]))/(2*res)
 dy=(neighbor(v[2:,1:-1],valid[2:,1:-1])-neighbor(v[:-2,1:-1],valid[:-2,1:-1]))/(2*res)
 nx=dx*4;ny=-dy*4; norm=np.sqrt(1+nx*nx+ny*ny)
 # Northwest illumination plus secondary northeast fill.
 light=lambda a: np.maximum(0,(nx*np.sin(a)*.707+ny*np.cos(a)*.707+.707)/norm)
 # Strong directional shadow with a small fill light; darken real steep slopes
 # without altering depths or introducing artificial structures.
 slope=np.hypot(dx,dy); steep=np.clip((slope-.10)/.55,0,1); steep=steep*steep*(3-2*steep)
 shade=(.30+.99*(.85*light(7*np.pi/4)+.15*light(np.pi/4)))*(1-.28*steep)
 alpha=good.astype('uint8')*255
 col=np.stack([np.interp(center,STOPS,COLORS[:,i]) for i in range(3)],-1)
 band=BANDS[np.searchsorted([20,50,100,200,500,1000,2000],center,side='right')]
 return [np.dstack((np.clip(c*s[...,None],0,255).astype('uint8'),alpha)) for c,s in [(col,shade),(band,.55+.45*shade)]]
def build(basepath,hdpath,out,maxzoom=12,size=SIZE):
 a,d,t=load(basepath); hd=None
 if hdpath.exists():
  h,q,ht=load(hdpath)
  if h.get('blendVersion')==2 and h.get('surveyCells',0)>1000:hd=(h,q,ht)
 out.mkdir(parents=True,exist_ok=True); levels=[]
 for z in range(5,maxzoom+1):
  # Statewide levels through z10; detailed tiles only within regional survey footprint thereafter.
  if z>10 and not hd:break
  west,south,east,north=bounds(a if z<=10 else hd[0]); x0,y0=tilexy(west,north,z);x1,y1=tilexy(east,south,z)
  res=2*R/(2**z*size)
  for x in range(x0,x1+1):
   for y in range(y0,y1+1):
    dt=from_origin(-R+x*size*res-res,R-y*size*res+res,res,res); dst=np.full((size+2,size+2),np.nan,'float32');project(d,t,dst,dt)
    if hd:
     fine=np.full_like(dst,np.nan);project(hd[1],hd[2],fine,dt);dst=np.where(np.isfinite(fine),fine,dst)
    for name,img in zip(('relief','bands'),render(dst,res)):
     p=out/name/str(z)/str(x)/f'{y}.png';p.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(img).save(p,compress_level=5)
  levels.append(z);print('Generated zoom',z,flush=True)
 manifest={'version':3,'levels':levels,'tileSize':size,'surveyCells':hd[0]['surveyCells'] if hd else 0,'baseBounds':bounds(a),'regionalBounds':bounds(hd[0]) if hd else None,'source':'NOAA ETOPO 2022; GA NSW Continental Slopes CC BY 4.0','nativeSurveyMetres':50 if hd else None}
 (out/'manifest.json').write_text(json.dumps(manifest));return manifest
if __name__=='__main__':build(ROOT/'data/bathy.json',ROOT/'data/bathy-kiama.json',pathlib.Path(sys.argv[1]))
