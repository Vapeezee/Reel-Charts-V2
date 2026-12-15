"""Report actual survey readiness without blocking the standard-map fallback."""
import base64,json,pathlib,os
p=pathlib.Path('data/bathy-kiama.json')
try:
    a=json.loads(p.read_text()); n=a['w']*a['h']; mask=base64.b64decode(a['surveyMask'],validate=True)
    assert a['blendVersion']==2 and a['sourceResolution']==50
    assert len(mask)==(n+7)//8
    assert all(len(base64.b64decode(a[k],validate=True))==2*n for k in ('values','relief','broad','slope'))
    count=sum(b.bit_count() for b in mask)
    assert count==a['surveyCells'] and count>=1000
    msg=f'HD survey grid present: {count:,} survey cells of {n:,} pilot cells ({100*count/n:.1f}%). Visual verification still required.'
except (OSError,ValueError,KeyError,TypeError,AssertionError) as e:
    msg=f'HD survey NOT VERIFIED: {e}. Standard bathymetry fallback only.'
    print('::warning::'+msg)
print(msg)
if os.getenv('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('### Bathymetry readiness\n'+msg+'\n')
