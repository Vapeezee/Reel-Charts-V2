"""Fetch a regional ETOPO subset and derive multi-scale local relief."""
import pathlib, urllib.request, urllib.parse, json, tempfile, os, base64
import numpy as np
from netCDF4 import Dataset
from scipy.ndimage import uniform_filter
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'; ROOT.mkdir(exist_ok=True)
OUT=ROOT/'bathy.json'
def derive(z,lat,lon):
    water=np.isfinite(z)&(z<0); d=np.where(water,-z,0)
    dy=abs(lat[1]-lat[0]); dx=abs(lon[1]-lon[0]); gy,gx=np.gradient(np.where(water,d,np.nan))
    slope=np.degrees(np.arctan(np.hypot(gy/(111195*dy),gx/(111195*dx*np.cos(np.radians(lat[:,None]))))))
    def relief(n):
        count=uniform_filter(water.astype(float),n,mode='nearest'); mean=uniform_filter(d,n,mode='nearest')/np.maximum(count,1e-9)
        return np.where(water&(count>.6),mean-d,np.nan)
    def pack(a,mask=water):
        return base64.b64encode(np.where(mask & np.isfinite(a),np.clip(np.rint(a),-32767,32767),-32768).astype('<i2').tobytes()).decode('ascii')
    return dict(encoding='i16-base64',source='NOAA NCEI ETOPO 2022, 15 arc-second grid',north=float(lat[0]),west=float(lon[0]),dx=float(dx),dy=float(dy),w=len(lon),h=len(lat),values=pack(d),relief=pack(relief(11)),broad=pack(relief(31)),slope=pack(slope*10))
def main():
    if OUT.exists() and os.environ.get('REFRESH_BATHY')!='1': print('Using existing bathymetry'); return
    query=urllib.parse.quote('z[(-38):1:(-28)][(149):1:(156.5)]',safe='[]():')
    for host in ['https://oceanwatch.pifsc.noaa.gov','https://coastwatch.pfeg.noaa.gov']:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                p=pathlib.Path(tmp)/'grid.nc'; url=host+'/erddap/griddap/ETOPO_2022_v1_15s.nc?'+query
                with urllib.request.urlopen(url,timeout=180) as r,p.open('wb') as f:
                    import shutil; shutil.copyfileobj(r,f)
                with Dataset(p) as ds:
                    lat=np.asarray(ds['latitude'][:]); lon=np.asarray(ds['longitude'][:]); z=np.ma.asarray(ds['z'][:],dtype=float).filled(np.nan)
                if lat[0]<lat[-1]:lat=lat[::-1];z=z[::-1]
                if lon[0]>lon[-1]:lon=lon[::-1];z=z[:,::-1]
                if z.shape!=(len(lat),len(lon)) or len(lat)<2000 or len(lon)<1500 or np.count_nonzero(z<0)<10000: raise ValueError('Unexpected bathymetry extent')
                result=derive(z,lat,lon); t=OUT.with_suffix('.tmp');t.write_text(json.dumps(result,separators=(',',':'),allow_nan=False));t.replace(OUT);print('Saved',OUT);return
        except Exception as e: print(host,repr(e),flush=True)
    raise RuntimeError('Bathymetry download failed; retained any previous grid')
if __name__=='__main__':main()
