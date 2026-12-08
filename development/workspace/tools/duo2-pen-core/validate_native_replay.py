"""Feed recorded HID bundles to the persistent Rust runtime; no signal algorithms."""
import argparse,base64,json,subprocess
from datetime import datetime
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('binary');p.add_argument('bundle');p.add_argument('descriptor');p.add_argument('capture',type=Path);p.add_argument('output',type=Path);p.add_argument('--limit',type=int,default=1000);p.add_argument('--reference',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
proc=subprocess.Popen([a.binary,a.bundle,a.descriptor],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
frames=[];queries=[];error=None;writes=0
try:
 for line in a.capture.open():
  r=json.loads(line)
  if r['kind']=='metadata':offset=int(datetime.fromisoformat(r['wall_utc']).timestamp()*1e9)-r['mono_ns']
  if r['kind']!='hid':continue
  q=dict(seq=r['seq'],timestamp_ns=r['read_mono_ns'],wall_seconds=(r['read_mono_ns']+offset)//1000000000,bytes=base64.b64decode(r['bytes'],validate=True).hex());text=json.dumps(q);queries.append(text);proc.stdin.write(text+'\n');proc.stdin.flush();reply=proc.stdout.readline()
  if not reply:raise RuntimeError(f'native pipeline exited: {proc.poll()}')
  result=json.loads(reply);frames+=result['frames'];writes=result['storage_writes'];error=result['error']
  if error or len(frames)>=a.limit:break
finally:
 proc.stdin.close();proc.wait()
(a.output/'queries.jsonl').write_text('\n'.join(queries)+'\n');(a.output/'result.json').write_text(json.dumps(dict(frames=frames,error=error,storage_writes=writes)))
report=dict(frames=len(frames),windows=sum(len(f['windows'])for f in frames),error=error,exit_code=proc.returncode)
if a.reference:
 ref=json.loads(a.reference.read_text());report['exact_frames']=frames==ref['frames'];report['reference_failure']=ref['failure']
 if not report['exact_frames']:
  report['first_difference']=next((i for i,(x,y)in enumerate(zip(frames,ref['frames']))if x!=y),min(len(frames),len(ref['frames'])))
(a.output/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));raise SystemExit(bool(error)or proc.returncode!=0 or report.get('exact_frames')is False)
