import pathlib,json
p=pathlib.Path('data')
for idx,key,folder in [(p/'noon/index.json','dates',p/'noon'),(p/'hourly/index.json','files',p/'hourly')]:
    try:
        for name in json.loads(idx.read_text())[key]:
            f=json.loads((folder/(name+'.json')).read_text())
            if f['w']*f['h']==len(f['values']) and any(x is not None for x in f['values']): print('Usable archive:',idx);raise SystemExit(0)
    except (OSError,ValueError,KeyError,TypeError): pass
# Bathymetry is an independent foundation; publish it even if SST is unavailable.
try:
    import base64
    f=json.loads((p/'bathy.json').read_text())
    if f['encoding']=='i16-base64' and len(base64.b64decode(f['values']))==2*f['w']*f['h']:
        print('Usable bathymetry; SST unavailable, publishing foundation');raise SystemExit(0)
except (OSError,ValueError,KeyError,TypeError):pass
raise SystemExit('No usable SST or bathymetry archive; inspect retrieval logs')
