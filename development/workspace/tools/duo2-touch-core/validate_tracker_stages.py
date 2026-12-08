#!/usr/bin/env python3
"""Compare composed tracker stages to the independent Python reference."""
import collections,dataclasses,hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_profile_codec import decode
from touch_tracker_store import TrackerStore
from touch_tracker_update import update_track,TrackerUpdateFrame
from touch_tracker_detected import TrackerDetectedState
from touch_tracker_close import close_tracks
from touch_tracker_post import process_tracker_post
from touch_tracker_reports import TrackerReports
from touch_geometry import f32

def main():
    binary,original,exported,motion_queries,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    profile=json.loads(pathlib.Path(original).read_text(),object_hook=decode)['profile'];rng=random.Random(20261111)
    proc=subprocess.Popen([binary,exported],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();counts=collections.Counter();reasons=collections.Counter()
    with (output/'queries.jsonl').open('w') as export:
      try:
        for index,line in enumerate(pathlib.Path(motion_queries).read_text().splitlines()):
            base=json.loads(line);op=('update','close','post','detected')[index%4];q=dict(base,op=op,special=rng.randrange(2),region=rng.randrange(2),gate=rng.randrange(2),irregular=rng.randrange(12),carried=rng.randrange(2),forward_source=rng.randrange(2),sequence=rng.randrange(65536),dropped=rng.randrange(2),aspect=rng.choice((0,0,0,1,2,3)))
            store=TrackerStore();records=[];histories=[]
            for j in range(1 if op=='update' else rng.randrange(1,21)):
                t=bytearray.fromhex(base['record']);struct.pack_into('<I',t,0xd4,rng.randrange(1,4) if op=='update' else rng.randrange(6))
                for off in (0x104,0x109,0x10d,0x140,0x148,0x154,0x155,0x156,0x188,0x1d4):t[off]=rng.randrange(4) if off in (0x104,0x10d) else rng.randrange(2)
                t[0x106]=rng.choice((0,1,255));t[0x10f]=rng.randrange(2)
                struct.pack_into('<I',t,0x14c,rng.randrange(4));struct.pack_into('<I',t,0x150,rng.randrange(5));struct.pack_into('<I',t,0x1d0,rng.randrange(65536))
                struct.pack_into('<2f',t,0,*struct.unpack_from('<2f',t,0x18))
                # Deliberately exercise outward predictions and exact physical edges.
                if index%3==0:struct.pack_into('<2f',t,0x20,rng.choice((-3.,0.,120.2,125.)),rng.choice((-3.,0.,174.56,180.)))
                h=[struct.pack('<2f',rng.uniform(0,120),rng.uniform(0,174)) for _ in range(rng.randrange(4))]
                records.append(bytes(t));histories.append(h)
            q.update(records=[v.hex() for v in records],histories=[[v.hex() for v in h] for h in histories],active=sum(struct.unpack_from('<I',t,0xd4)[0] in (1,2,3) for t in records))
            store.records[:len(records)]=records;store.order=list(range(len(records)));store.active=q['active']
            for j,h in enumerate(histories):store.histories[j]=list(h)
            if op=='update':
                p=profile.updates[0];p=dataclasses.replace(p,motion=dataclasses.replace(p.motion,reported=dict(p.motion.reported,noise=q['noise'],previous_source=q['previous_source'])))
                incoming,reason=update_track(store,0,bytes.fromhex(q['report']),profile=p,frame=TrackerUpdateFrame(q['interval'],q['source'],q['special'],q['region'],q['gate'],q['irregular'],(),tuple(q['snrs']),0))
                expected=dict(incoming=incoming.hex(),reason=reason);reasons[reason]+=1
            elif op=='close':
                result=close_tracks(store,config=dict(profile.closure,high_noise=q['noise'],small_limit=4),frame=dict(source=q['source'],noise=q['noise'],delta=q['interval']),carried=q['carried'],irregular_count=q['irregular'],previous_source=q['previous_source'],array_delta=q['interval'],array_radius_step=6.)
                expected=dict(reasons=list(result));reasons.update(result)
            elif op=='post':
                reports=TrackerReports();reports.data[:]=rng.randbytes(484);q['output']=bytes(reports.data).hex()
                feedback=process_tracker_post(store,reports,profile=profile.post,sequence=q['sequence'],previous_source=q['previous_source'],current_source=q['source'],forward_source=q['forward_source'])
                expected=dict(output=bytes(reports.data).hex(),gaps=list(reports.gaps),feedback=feedback)
            else:
                reports=[]
                for j in range(rng.randrange(0,12)):
                    r=bytearray.fromhex(q['report']);struct.pack_into('<2f',r,0,rng.choice((0.,.5,28.5,29.,rng.uniform(0,29))),rng.choice((0.,.5,20.,20.5,21.,40.5,41.,rng.uniform(0,41))));struct.pack_into('<f',r,16,rng.uniform(.5,4.));r[0x2d]=rng.randrange(2);r[0x29]=rng.randrange(2);reports.append(bytes(r))
                q['reports']=[v.hex() for v in reports];p=dataclasses.replace(profile.detected,aspect=dict(profile.detected.aspect,enabled=q['aspect']));state=TrackerDetectedState(q['dropped']);incoming=state.prepare(reports,profile=p,noise=q['snrs'],single=q['source']);expected=dict(incoming=[v.hex() for v in incoming],dropped=state.dropped)
            if op!='detected':expected.update(records=[store.records[i].hex() for i in store.order],histories=[[v.hex() for v in store.histories[i]] for i in store.order],active=store.active)
            line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
            if actual!=expected:
                (output/'failure.json').write_text(json.dumps(dict(index=index,query=q,actual=actual,expected=expected),indent=2));raise AssertionError(f'{op} case {index}')
            counts[op]+=1
      finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(cases=sum(counts.values()),stages=dict(counts),reasons=dict(reasons),exact=True,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
