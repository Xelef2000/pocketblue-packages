#!/usr/bin/env python3
"""Compare full detector records after class, tap, prepare and retirement passes."""
import hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_detector_profile import load_detector,decode_bytes
from touch_detection_store import DetectionStore,OtfcContext
from touch_owned_classification import classify_tracks
from touch_owned_unmatched import handle_unmatched,TapContext
from touch_palm_state import PalmState
from touch_detector_prepare import prepare_detector,PendingState
from touch_detection_postprocess import DetectionPostprocess
from touch_owned_pen_rejection import PenRejectionState,PenFrame,reject_pen
from touch_owned_proximity import propagate_proximity
from touch_owned_postpolicies import GripProfile,reject_grip,mark_terminal,suspend_active,pad_centers
from touch_detector_reports import DetectionReports,assemble_reports,group_reports

def main():
    binary,profile_path,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    profile=load_detector(json.loads(pathlib.Path(profile_path).read_text(),object_hook=decode_bytes)).profile
    rng=random.Random(20261110);proc=subprocess.Popen([binary,profile_path],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();counts={}
    with (output/'queries.jsonl').open('w') as export:
        try:
            for index in range(3200):
                store=DetectionStore();blobs=[];n=rng.randrange(1,7)
                for i in range(n):
                    b=bytearray(176);struct.pack_into('<4H',b,0x30,2,3,10,20);struct.pack_into('<H',b,0x38,rng.randrange(1,70));b[0x41]=i+1;b[0x43]=rng.randrange(2);b[0x48:0x4c]=rng.randbytes(4);b[0x49]=rng.randrange(2);b[0x4c]=rng.randrange(40,180);b[0x4e]=rng.randrange(4)
                    for j in range(9):struct.pack_into('<2HB',b,0x50+j*6,2+j%9,3+j%17,int(j<b[0x4e]))
                    blobs.append(bytes(b))
                    t=bytearray(604);age=rng.choice((1,2,3,4,6,8,10,15,40,120));ring=rng.randrange(10);status=rng.randrange(1,5)
                    struct.pack_into('<2ff',t,0,rng.uniform(0,29),rng.uniform(0,41),rng.uniform(-120,30));struct.pack_into('<2f',t,0x1c,rng.uniform(-1,1),rng.uniform(-1,1));struct.pack_into('<4H',t,0x24,2,3,10,20)
                    struct.pack_into('<4H',t,0x2c,age,rng.randrange(1,30),i,0);struct.pack_into('<H',t,0x34,rng.randrange(4));t[0x36]=rng.randrange(40,180)
                    struct.pack_into('<I',t,0x3c,status);t[0x40:0x4d]=bytes(rng.randrange(2) for _ in range(13));t[0x45]=rng.randrange(5)
                    struct.pack_into('<2f',t,0x50,rng.uniform(0,4)*age,rng.uniform(0,5));struct.pack_into('<3H',t,0x250,rng.randrange(20),rng.randrange(20),rng.randrange(1,40));t[0x259]=ring;t[0x25a]=rng.randrange(2)
                    for j in range(10):
                        o=0x60+j*0x30;struct.pack_into('<2f4fI',t,o,10+rng.uniform(-1,1),15+rng.uniform(-1,1),*(rng.uniform(-150,40) for _ in range(4)),rng.randrange(6));struct.pack_into('<4f',t,o+32,1.,2.,12.,22.)
                    store.records[i]=bytes(t);store.allocated+=1;store.active+=status in (1,2)
                op=('classify','unmatched','prepare','postprocess','reports','postpolicies','pen')[index%7];counts[op]=counts.get(op,0)+1
                q=dict(op=op,records=[r.hex() for r in store.records],blobs=[b.hex() for b in blobs],active=store.active,allocated=store.allocated,posture=rng.randrange(2),high_noise=rng.randrange(2),frame_flag=rng.randrange(2),detection_count=rng.randrange(3),palm_hit=bool(rng.randrange(2)),counter=rng.choice((0,5,19,65535)),sequence=rng.choice((0,95,100,120,65535)),noise=rng.randrange(200))
                writes=[];result=None
                if op=='pen':
                    q.update(pen_total=rng.randrange(2**32),pen_count=rng.choice((0,1,699)),pen_learned=rng.randrange(-40,41),pen_active=rng.randrange(2),orientation=rng.choice((0,90,180,270)),side=rng.randrange(2),angle=rng.choice((0,9000,18000,27000,35999,65535)),valid=rng.randrange(2),category=rng.choice((74,75,140,141,235,236,345,346,360,400)))
                    state=PenRejectionState(q['pen_total'],q['pen_count'],q['pen_learned'],q['pen_active']);pen=PenFrame(q['frame_flag'],(15.,21.),q['orientation'],q['side'],q['angle'],q['valid'],q['category'])
                    reject_pen(store,profile=profile.post.pen,state=state,frame=pen)
                    result=dict(state=[state.total,state.count,state.learned,state.active],counts=[pen.radial_count,pen.border_count,pen.processed_count],histogram=pen.histogram)
                elif op=='postpolicies':
                    q['heat_value']=rng.choice((0,255));heat=bytes([q['heat_value']])*(43*288);labels=bytes([1])*(43*288);parents=bytes(range(256));post=profile.post
                    passes=propagate_proximity(store,blobs,radii=post.proximity_radii,age_limit=post.proximity_age,source=q['posture'],orientation_count=2,frame_mode=1,labels=labels,parents=parents,palm_count=1,proximity_count=1,palm_lookup=lambda _:q['palm_hit'])
                    reject_grip(store,q['detection_count'],profile=GripProfile(True,4,4,30,42,4));mark_terminal(store)
                    suspend_active(store,blobs,configuration=post.suspension,posture=q['posture'],frame_position=(15.,21.),frame_flag=q['frame_flag'],palm_lookup=lambda _:q['palm_hit'])
                    labels=pad_centers(store,blobs,labels=labels,heat=heat,parents=parents,signals=profile.segmentation.signals,dimensions=(30,42),ratio=post.padding_ratio,baseline=post.padding_baselines[q['high_noise']],virtual_baseline=post.virtual_baseline,high_noise=q['high_noise'],virtual_region=(1,0.,30.,0.,42.))
                    result=dict(passes=passes,labels=hashlib.sha256(labels).hexdigest())
                elif op=='reports':
                    initial=bytearray(rng.randbytes(4+48*52));initial[0]=0;q['report_data']=initial.hex();q['heat_value']=rng.choice((0,255))
                    reports=DetectionReports(initial)
                    assemble_reports(store,blobs,reports,profile=profile.post.reports,heat=bytes([q['heat_value']])*(43*288),labels=bytes([1])*(43*288),parents=bytes(range(256)),rows=bytes(i%10 for i in range(256)),noise=q['noise'],source=q['detection_count'],posture=q['posture'],virtual_region=(1,0.,30.,0.,42.),palm_lookup=lambda _:q['palm_hit'])
                    pairs=group_reports(store,reports,squared_limit=4.)
                    result=dict(data=reports.data.hex(),pairs=pairs)
                elif op=='classify':
                    classify_tracks(store,blobs,profile=profile.classification,signals=profile.segmentation.signals,posture=q['posture'],high_noise=q['high_noise'],frame_flag=q['frame_flag'],frame_position=(15.,21.),detection_count=q['detection_count'],virtual_region=(1,0.,30.,0.,42.),palm_lookup=lambda _:q['palm_hit'],palm_write=lambda b,f:writes.append([b[0x41],f]))
                elif op=='unmatched':
                    context=TapContext();decisions=handle_unmatched(store,profile=profile.tap,context=context,posture=q['posture'],frame_flag=q['frame_flag'],detection_count=q['detection_count'],signals=profile.segmentation.signals,virtual_region=(1,0.,30.,0.,42.),palm_lookup=lambda *_:q['palm_hit']);result=dict(decisions=decisions,palm_gate=context.palm_gate)
                else:
                    palm=PalmState(profile.palm);palm.remaining=50;palm.current=100;palm.previous=90
                    if op=='prepare':
                        pending=PendingState(q['counter']);otfc=OtfcContext(True,.1,3,(10,10),100,aggregate=(1,2,3,4),allowed=(0,0,0))
                        r=prepare_detector(store,palm,otfc,pending,sequence=q['sequence'],noise=(10,q['noise']),pen=q['frame_flag'],source=q['posture'],pending_limit=20,pending_gate=5,high_noise_threshold=100)
                        result=dict(result=r,pending=pending.counter,allowed=otfc.allowed,aggregate=otfc.aggregate,palm=[palm.remaining,palm.current,palm.previous,palm.active])
                    else:
                        palm.active=q['posture'];post=DetectionPostprocess();r=post.run(store,palm);result=dict(counts=r,state=list(post.state),palm=[palm.remaining,palm.current,palm.previous,palm.active])
                expected=json.loads(json.dumps(dict(result=result,active=store.active,allocated=store.allocated,records_sha256=hashlib.sha256(b''.join(store.records)).hexdigest(),writes=writes)))
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
                if actual!=expected:
                    (output/'failure.json').write_text(json.dumps(dict(index=index,query=q,actual=actual,expected=expected,expected_records=[r.hex() for r in store.records]),indent=2));raise AssertionError(f'policy case {index}')
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    r=dict(cases=3200,exact=True,operations=counts,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if __name__=='__main__':main()
