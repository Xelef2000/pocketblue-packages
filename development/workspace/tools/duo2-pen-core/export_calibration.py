"""Verify and unpack an existing private data fixture for native startup checks.

This exports initialized data, not a cold-initialization implementation. Keep the
result private; it contains vendor calibration and recorded device state.
"""
import argparse,hashlib,json,os,zipfile
from pathlib import Path
PIN='bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('fixture',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
 with zipfile.ZipFile(a.fixture) as z:
  manifest=json.loads(z.read('manifest.json'))
  if manifest.get('format')!='duo2-private-pen-data-v1' or manifest.get('library_sha256')!=PIN:raise ValueError('unsupported calibration library/layout')
  regions=manifest['regions']
  if len(regions)>256 or sum(r['size'] for r in regions)>256*1024*1024:raise ValueError('unbounded calibration fixture')
  blobs=[]
  for i,r in enumerate(regions):
   data=z.read(r['file'])
   if len(data)!=r['size'] or hashlib.sha256(data).hexdigest()!=r['sha256']:raise ValueError('calibration region checksum mismatch')
   blobs.append((f'region-{i}.bin',data));r['file']=blobs[-1][0]
  programs=z.read('programs.json')
  if hashlib.sha256(programs).hexdigest()!=manifest['programs_sha256']:raise ValueError('model checksum mismatch')
 a.output.mkdir(mode=0o700,exist_ok=False)
 for name,data in [*blobs,('programs.json',programs),('manifest.json',(json.dumps(manifest,indent=2)+'\n').encode())]:
  with (a.output/name).open('xb') as f:os.chmod(f.name,0o600);f.write(data)
 (a.output/'provenance.json').write_text(json.dumps({'fixture_sha256':hashlib.sha256(a.fixture.read_bytes()).hexdigest(),'library_sha256':PIN,'initialized_fixture_only':True},indent=2)+'\n')
 print(json.dumps({'regions':len(regions),'bytes':sum(len(data) for _,data in blobs),'output':str(a.output)}))
if __name__=='__main__':main()
