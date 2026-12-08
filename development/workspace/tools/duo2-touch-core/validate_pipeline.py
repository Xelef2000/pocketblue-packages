#!/usr/bin/env python3
"""End-to-end raw packet comparison against the owned reference pipeline."""
import argparse,gzip,hashlib,importlib.util,json,pathlib,subprocess,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_pipeline import TrackerPipeline
from touch_capture import paired_records,TOUCH_REPORT_REGIONS

def main():
 ap=argparse.ArgumentParser();ap.add_argument('binary');ap.add_argument('exported');ap.add_argument('output',type=pathlib.Path);ap.add_argument('--limit',type=int,default=0);a=ap.parse_args();a.output.mkdir(exist_ok=False)
 spec=importlib.util.spec_from_file_location('replay',pathlib.Path(__file__).resolve().parents[1]/'touch-re/replay-owned-touch.py');replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)
 proc=subprocess.Popen([a.binary,'artifacts/touch-re-work/portable-detector-profile-20261108-02.json',a.exported],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();count=0;packets=0;per=0;counts=[];actual=None;start=time.monotonic()
 with gzip.open(a.output/'queries.jsonl.gz','wt') as export:
  def query(q):
   line=json.dumps(q,separators=(',',':'))+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline()
   if not response:raise RuntimeError('pipeline checker exited')
   sha.update(response.encode());return json.loads(response)
  def inputs(*args,**kwargs):
   nonlocal actual,packets
   for stamp,raw in paired_records(*args,**kwargs):
    if raw and raw[0] in TOUCH_REPORT_REGIONS:
     if actual is not None:raise AssertionError('Rust produced an unexpected frame')
     actual=query(dict(hex=raw.hex()));packets+=1
    yield stamp,raw
  class Checked(TrackerPipeline):
   def __init__(self,*args,**kwargs):
    super().__init__(*args,**kwargs);assert query(dict(reset=True))==dict(reset=True)
   def push(self,reports,general,**kwargs):
    nonlocal actual,count,per
    result=super().push(reports,general,**kwargs)
    if actual is None or actual['reports']!=result['reports'].hex():
     (a.output/'failure.json').write_text(json.dumps(dict(frame=count,packet=packets,actual=actual,expected=result['reports'].hex()),indent=2));raise AssertionError(f'pipeline frame {count}')
    actual=None;count+=1;per+=1
    if per%1000==0:print(json.dumps(dict(total=count,frames=per,seconds=round(time.monotonic()-start,1))),flush=True)
    return result
  replay.TrackerPipeline=Checked;replay.paired_records=inputs
  try:
   for capture in sorted(pathlib.Path('artifacts/input-android-roundtrip-20261018').glob('duo2-stock-touch-*.jsonl')):
    per=0
    sys.argv=['replay',str(capture),'--descriptor','artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin','--detector-profile','artifacts/touch-re-work/portable-detector-profile-20261108-02.json','--tracker-profile','artifacts/touch-re-work/portable-tracker-profile-20261108-02.json','--output',str(a.output/(capture.stem+'.jsonl'))]
    if a.limit:sys.argv+=['--limit',str(a.limit)]
    replay.main();assert actual is None;counts.append(per)
  finally:proc.stdin.close();code=proc.wait()
 assert code==0
 result=dict(packets=packets,frames=count,recordings=counts,limit=a.limit,exact=True,stdout_sha256=sha.hexdigest());(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
