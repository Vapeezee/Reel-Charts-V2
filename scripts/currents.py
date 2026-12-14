"""Account-free IMOS/AODN geostrophic currents. Preserve archive on failure."""
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np
import xarray as xr
import s3fs

URL='s3://aodn-cloud-optimised/model_sea_level_anomaly_gridded_realtime.zarr'
SOURCE='IMOS OceanCurrent / AODN geostrophic currents (CC BY 4.0)'

def build(ds):
    names={n.lower():n for n in ds.variables}
    def pick(*opts):
        return next(names[n] for n in opts if n in names)
    x,y,t=pick('longitude','lon'),pick('latitude','lat'),pick('time')
    u,v=pick('ucur','u_current','ugos'),pick('vcur','v_current','vgos')
    ds=ds[[u,v]].sortby(x).sortby(y,ascending=False).sortby(t)
    ds=ds.sel({x:slice(148.5,157),y:slice(-27.5,-38.5)}).isel({t:slice(-14,None)})
    lon,lat=ds[x].values,ds[y].values
    if len(lon)<2 or len(lat)<2: raise ValueError('Empty NSW grid')
    dx,dy=float(np.median(np.diff(lon))),float(np.median(-np.diff(lat)))
    if not np.allclose(np.diff(lon),dx,atol=1e-5) or not np.allclose(-np.diff(lat),dy,atol=1e-5): raise ValueError('Nonuniform grid')
    frames=[]
    for stamp in ds[t].values:
        d=ds.sel({t:stamp})
        def arr(n):
            a=d[n]; units=str(a.attrs.get('units','')).lower().replace(' ','')
            for dim in list(a.dims):
                if dim not in (x,y):
                    if a.sizes[dim]!=1: raise ValueError('Unexpected dimension '+dim)
                    a=a.isel({dim:0})
            out=a.transpose(y,x).values.astype(float)
            if units in ('cm/s','cms-1','cms^-1','cms**-1'): out/=100
            elif units not in ('m/s','ms-1','ms^-1','ms**-1','meter/second','metres/second','meters/second'): raise ValueError('Unknown velocity units '+units)
            return out
        a,b=arr(u),arr(v);ok=np.isfinite(a)&np.isfinite(b)&(np.hypot(a,b)<10)
        if not ok.any(): continue
        def encode(z): return [round(float(q),3) if good else None for q,good in zip(z.ravel(),ok.ravel())]
        frames.append(dict(date=np.datetime_as_string(stamp,unit='s')+'Z',u=encode(a),v=encode(b)))
    if not frames: raise ValueError('No valid data')
    return dict(source=SOURCE,generated=datetime.now(timezone.utc).isoformat(),north=float(lat[0]),west=float(lon[0]),dx=dx,dy=dy,w=len(lon),h=len(lat),frames=frames)

def main():
    root=Path('data/currents');root.mkdir(parents=True,exist_ok=True);target=root/'vectors.json'
    # Daily source: avoid repeated remote reads on the hourly workflow.
    if target.exists():
        try:
            old=json.loads(target.read_text());age=datetime.now(timezone.utc)-datetime.fromisoformat(old['generated']);
            if old['source']==SOURCE and age<timedelta(hours=6): print('Current archive checked recently');return
        except (ValueError,KeyError): pass
    fs=s3fs.S3FileSystem(anon=True,client_kwargs={'region_name':'ap-southeast-2'},config_kwargs={'connect_timeout':15,'read_timeout':30,'retries':{'max_attempts':2}})
    with xr.open_zarr(fs.get_mapper(URL),consolidated=None,chunks=None) as ds: output=build(ds)
    tmp=root/'vectors.tmp';tmp.write_text(json.dumps(output,separators=(',',':'),allow_nan=False));tmp.replace(target)
    print('Published',len(output['frames']),'frames; latest',output['frames'][-1]['date'])
if __name__=='__main__': main()
