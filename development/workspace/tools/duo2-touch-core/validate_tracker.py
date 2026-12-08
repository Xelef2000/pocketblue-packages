#!/usr/bin/env python3
"""Compare persistent tracker state on the full owned raw-packet replay path."""
import argparse,gzip,hashlib,importlib.util,json,pathlib,struct,subprocess,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_pipeline import TrackerPipeline

def main():
    ap=argparse.ArgumentParser();ap.add_argument('binary');ap.add_argument('exported');ap.add_argument('output',type=pathlib.Path);ap.add_argument('--limit',type=int,default=0);a=ap.parse_args();a.output.mkdir(exist_ok=False)
    spec=importlib.util.spec_from_file_location('replay',pathlib.Path(__file__).resolve().parents[1]/'touch-re/replay-owned-touch.py');replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)
    proc=subprocess.Popen([a.binary,a.exported],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();count=0;per=0;counts=[];start=time.monotonic()
    digest=lambda v:hashlib.sha256(v).hexdigest()
    with gzip.open(a.output/'queries.jsonl.gz','wt') as export:
        def query(q):
            line=json.dumps(q,separators=(',',':'))+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline()
            if not response:raise RuntimeError('tracker checker exited')
            sha.update(response.encode());return json.loads(response)
        class Checked(TrackerPipeline):
            def __init__(self,*args,**kwargs):
                super().__init__(*args,**kwargs);assert query(dict(reset=True))==dict(reset=True)
            def push(self,reports,general,**kwargs):
                nonlocal count,per
                q=dict(reports=[v.hex() for v in reports],general=bytes(general).hex(),gate=0,detector_event=False,heat=False,palm_gate=None);q.update(kwargs)
                result=super().push(reports,general,**kwargs);out=self.buffers[self.buffer_index]
                expected=dict(reports=result['reports'].hex(),incoming=[v.hex() for v in result['incoming']],feedback=result['feedback'],general=bytes(result['general']).hex(),actions=list(result.get('actions',())),records=digest(b''.join(self.store.records)),histories=[[v.hex() for v in h] for h in self.store.histories],order=self.store.order,active=self.store.active,opened=self.store.opened,identifier=self.store.identifier,events=[self.events.previous_sequence,self.events.previous_timing_sequence,self.events.consecutive,self.events.carried],flags=[self.state.previous_flag,self.state.current_flag],blocked=list(self.state.blocked),delta=struct.unpack('<I',struct.pack('<f',self.state.delta))[0],high_noise=self.state.high_noise,enough_velocity=self.state.enough_velocity,dropped=self.detected.dropped,groups=bytes(self.groups).hex(),gaps=out.gaps)
                actual=query(q)
                if actual!=expected:
                    (a.output/'failure.json').write_text(json.dumps(dict(frame=count,query=q,actual=actual,expected=expected,expected_records=[v.hex() for v in self.store.records]),indent=2));raise AssertionError(f'tracker frame {count}, keys {[k for k in expected if expected[k]!=actual[k]]}')
                count+=1;per+=1
                if per%1000==0:print(json.dumps(dict(total=count,frames=per,seconds=round(time.monotonic()-start,1))),flush=True)
                return result
        replay.TrackerPipeline=Checked
        try:
            for capture in sorted(pathlib.Path('artifacts/input-android-roundtrip-20261018').glob('duo2-stock-touch-*.jsonl')):
                per=0
                sys.argv=['replay',str(capture),'--descriptor','artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin','--detector-profile','artifacts/touch-re-work/portable-detector-profile-20261108-02.json','--tracker-profile','artifacts/touch-re-work/portable-tracker-profile-20261108-02.json','--output',str(a.output/(capture.stem+'.jsonl'))]
                if a.limit:sys.argv+=['--limit',str(a.limit)]
                replay.main();counts.append(per)
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(frames=count,recordings=counts,limit=a.limit,exact=True,stdout_sha256=sha.hexdigest());(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
