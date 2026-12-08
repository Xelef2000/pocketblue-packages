#!/usr/bin/env python3
"""Stateful paired-heat detector replay; firmware/tracker transitions are excluded."""
import argparse,gzip,hashlib,json,pathlib,subprocess,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_detector_profile import load_detector,decode_bytes
from touch_detector_input import DetectorPacketInputs
from touch_packet import decode_touch_packet
from touch_owned_pen_rejection import PenFrame

def digest(value):return hashlib.sha256(value).hexdigest()
def state(d,o):
    return dict(reports=digest(d.reports.data),tracks=digest(b''.join(d.store.records)),blobs=digest(b''.join(o['blobs'])),labels=digest(o['labels']),pairs=list(o['pairs']),active=d.store.active,allocated=d.store.allocated,blob_count=d.blob_count,previous_sequence=d.previous_sequence,pending=d.pending.counter,tap=d.tap.palm_gate,post=digest(d.post.state),palm_first=digest(d.palm.first),palm_second=digest(d.palm.second),palm=[getattr(d.palm,k) for k in ('map_remaining','map_previous','remaining','previous','current','active')],otfc=dict(aggregate=d.otfc.aggregate,allowed=d.otfc.allowed),vectors=d.segmentation_profile.vectors)
def main():
    a=argparse.ArgumentParser();a.add_argument('binary');a.add_argument('profile');a.add_argument('queries');a.add_argument('output',type=pathlib.Path);a.add_argument('--limit',type=int,default=0);args=a.parse_args()
    root=json.loads(pathlib.Path(args.profile).read_text(),object_hook=decode_bytes);args.output.mkdir(exist_ok=False)
    proc=subprocess.Popen([args.binary,args.profile],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();count=0;recording=0;records=[];per=0;start=time.monotonic()
    with gzip.open(args.output/'queries.jsonl.gz','wt') as export:
        def query(q):
            line=json.dumps(q,separators=(',',':'))+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline()
            if not response:raise RuntimeError('detector checker exited')
            sha.update(response.encode());return json.loads(response)
        try:
            with gzip.open(args.queries,'rt') as source:
                for line in source:
                    q=json.loads(line)
                    if q.get('reset'):
                        if recording:records.append(per);print(json.dumps(dict(recording=recording,frames=per,total=count,seconds=round(time.monotonic()-start,1))),flush=True)
                        recording+=1;per=0;d=load_detector(root);inputs=DetectorPacketInputs(panel_geometry=root['panel']);assert query(dict(reset=True))==dict(reset=True);continue
                    if args.limit and per>=args.limit:continue
                    item=inputs.push(decode_touch_packet(bytes.fromhex(q['hex'])))
                    if item is None:continue
                    pen=PenFrame(0,(0.,0.),0,0,0,0,180)
                    result=d.push(heat=item.heat,sequence=item.sequence,noise=item.noise,pen_source=0,source=0,pen_frame=pen,pen_position=None,rows=item.rows,orientation_count=2,frame_mode=2)
                    expected=json.loads(json.dumps(state(d,result)))
                    q=dict(heat=list(item.heat),sequence=item.sequence,noise=list(item.noise),rows=list(item.rows));actual=query(q)
                    if actual!=expected:
                        (args.output/'failure.json').write_text(json.dumps(dict(recording=recording,frame=per+1,query=q,actual=actual,expected=expected,expected_records=[r.hex() for r in d.store.records],expected_reports=d.reports.data.hex()),indent=2));raise AssertionError(f'recording {recording}, frame {per+1}')
                    count+=1;per+=1
                    if per%1000==0:print(json.dumps(dict(recording=recording,frames=per,total=count,seconds=round(time.monotonic()-start,1))),flush=True)
        finally:proc.stdin.close();code=proc.wait()
    assert code==0;records.append(per)
    result=dict(frames=count,recordings=records,limit_per_recording=args.limit,exact=True,scope='paired heat detector only; no firmware/tracker feedback',stdout_sha256=sha.hexdigest())
    (args.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
