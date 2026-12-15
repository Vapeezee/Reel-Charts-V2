"""Pilot: reproject licensed 50 m NSW slope survey, with explicit coarse fallback."""
import base64,json,pathlib,tempfile,urllib.request,zipfile,shutil,os
import numpy as np
from scipy.ndimage import uniform_filter, map_coordinates, distance_transform_edt
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'
URL='https://files.ausseabed.gov.au/survey/NSW%20Continental%20Shelf%20Bathymetry%202006%2050m.zip'
SOURCE='Geoscience Australia, NSW Continental Slopes GA-2413 (2006), Spinoccia (2013), CC BY 4.0; reprojected by Reel Charts'
OUT=ROOT/'bathy-kiama.json'
def decode(s,h,w):return np.frombuffer(base64.b64decode(s),dtype='<i2').reshape(h,w)
def pack(a):return base64.b64encode(np.where(np.isfinite(a),np.clip(np.rint(a),-32767,32767),-32768).astype('<i2').tobytes()).decode('ascii')
def compile_grid(paths,base,west=150.8,east=152.2,south=-35.15,north=-34.15,step=.0005):
    w=round((east-west)/step);h=round((north-south)/step);transform=from_origin(west,north,step,step)
    survey=np.full((h,w),np.nan,dtype='float32')
    for p in paths:
        with rasterio.open(p) as src:
            if not src.crs or src.count!=1:continue
            tmp=np.full_like(survey,np.nan)
            reproject(rasterio.band(src,1),tmp,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,dst_transform=transform,dst_crs='EPSG:4326',dst_nodata=np.nan,resampling=Resampling.bilinear)
            finite=np.isfinite(tmp)&(np.abs(tmp)<11000)&(tmp!=0)
            # GA grid is elevation or positive depth; reject mixed-sign grids rather than guessing per pixel.
            if not finite.any():continue
            vals=tmp[finite]; neg=(vals<0).mean()
            if .05<neg<.95: raise ValueError('Ambiguous survey depth sign; inspect source')
            depth=-tmp if neg>=.95 else tmp
            valid=finite&(depth>0);survey[valid]=depth[valid]
    mask=np.isfinite(survey)
    if mask.sum()<1000:raise ValueError('No substantial survey overlap in pilot region')
    lat=north-(np.arange(h)+.5)*step;lon=west+(np.arange(w)+.5)*step
    coarse=decode(base['values'],base['h'],base['w']).astype('float32');coarse[coarse<=0]=np.nan
    yy,xx=np.meshgrid((base['north']-lat)/base['dy'],(lon-base['west'])/base['dx'],indexing='ij')
    # Coarse fallback is interpolated only across valid water; provenance remains separate.
    fallback=map_coordinates(coarse,[yy,xx],order=1,mode='constant',cval=np.nan,prefilter=False)
    # Feather survey edges over ~1 km only where both sources are valid.
    distance=distance_transform_edt(np.pad(mask,1,constant_values=False))[1:-1,1:-1]
    weight=np.clip(distance/20,0,1);weight=weight*weight*(3-2*weight)
    d=np.where(mask,np.where(np.isfinite(fallback),survey*weight+fallback*(1-weight),survey),fallback);water=np.isfinite(d)
    gy,gx=np.gradient(d);slope=np.degrees(np.arctan(np.hypot(gy/(111195*step),gx/(111195*step*np.cos(np.radians(lat[:,None]))))))
    def relief(m):
        n=max(3,round(m/(111195*step)));count=uniform_filter(water.astype('float32'),n);mean=uniform_filter(np.where(water,d,0),n)/np.maximum(count,1e-9)
        return np.where(water&(count>.8),mean-d,np.nan)
    return dict(encoding='i16-base64',source=SOURCE,north=float(lat[0]),west=float(lon[0]),dx=step,dy=step,w=w,h=h,values=pack(d),relief=pack(relief(5000)),broad=pack(relief(13000)),slope=pack(slope*10),surveyMask=base64.b64encode(np.packbits(mask.ravel(),bitorder='little').tobytes()).decode(),surveyCells=int(mask.sum()),sourceResolution=50,blendVersion=2)
def main():
    if OUT.exists() and os.getenv('REFRESH_BATHY_HD')!='1':
        try:
            if json.loads(OUT.read_text()).get('blendVersion')==2:print('Using existing blended survey');return
        except (ValueError,OSError):pass
    base=json.loads((ROOT/'bathy.json').read_text())
    with tempfile.TemporaryDirectory() as td:
        p=pathlib.Path(td);z=p/'survey.zip'
        local=os.getenv('BATHY_SURVEY_ZIP')
        if local: shutil.copyfile(local,z)
        else:
            with urllib.request.urlopen(URL,timeout=120) as r,z.open('wb') as f:shutil.copyfileobj(r,f)
        paths=[]
        with zipfile.ZipFile(z) as arc:
            for i,entry in enumerate(arc.infolist()):
                if pathlib.Path(entry.filename).suffix.lower() not in ('.tif','.tiff'):continue
                target=p/f'{i}.tif'
                with arc.open(entry) as r,target.open('wb') as f:shutil.copyfileobj(r,f)
                paths.append(target)
        if not paths:raise ValueError('Survey archive contains no GeoTIFF; inspect archive')
        result=compile_grid(paths,base);tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(result,separators=(',',':'),allow_nan=False));tmp.replace(OUT);print('Survey cells',result['surveyCells'])
if __name__=='__main__':main()
