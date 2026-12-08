#!/usr/bin/env python3
import dataclasses,hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_profile_codec import decode
from touch_tracker_store import TrackerStore
from touch_tracker_motion import motion_prefix
from touch_tracker_kalman import update_kalman
from touch_geometry import f32

def main():
    binary,original,exported,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    profile=json.loads(pathlib.Path(original).read_text(),object_hook=decode)['profile'];p=profile.updates[0];rng=random.Random(20261110)
    proc=subprocess.Popen([binary,exported],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256()
    with (output/'queries.jsonl').open('w') as export:
        try:
            for index in range(4000):
                t=bytearray(profile.initial_records[0]);r=bytearray(52)
                for off in (0x18,0x20,0x28,0x30,0x38,0x168,0x1d8,0x1e0):struct.pack_into('<2f',t,off,rng.uniform(0,120),rng.uniform(0,174))
                for off in (0x58,0x60,0x68):struct.pack_into('<2f',t,off,rng.uniform(-2,2),rng.uniform(-2,2))
                for off in (0x48,0x4c,0x50,0x54,0x70,0x74,0x78,0x7c,0x80,0x84,0xf4,0x100,0x144,0x15c):struct.pack_into('<f',t,off,rng.uniform(0,5))
                for off in (0xb0,0xc0):struct.pack_into('<4f',t,off,1.,.01,.01,1.)
                struct.pack_into('<I',t,0xd4,rng.randrange(1,4));struct.pack_into('<I',t,0x150,rng.randrange(100))
                for off in (0xd0,0xd9):t[off]=rng.choice((0,49,99,255))
                for off in (0xda,0x15a):t[off]=rng.randrange(2)
                t[0x107]=rng.choice((0,1,3));t[0x10a]=rng.choice((0,2,254,255));t[0x10b]=rng.randrange(4);t[0x10c]=rng.choice((0,253,254,255))
                struct.pack_into('<4f',r,0,rng.uniform(0,120),rng.uniform(0,174),rng.uniform(0,29),rng.uniform(0,41));struct.pack_into('<4H',r,0x18,2,3,8,10);struct.pack_into('<2H',r,0x20,rng.randrange(20),rng.randrange(20));r[0x26]=rng.choice((1,3,7));r[0x2e]=rng.randrange(2);r[0x30]=rng.randrange(2);r[0x2a]=rng.randrange(5)
                q=dict(record=t.hex(),report=r.hex(),noise=rng.randrange(2),previous_source=rng.randrange(3),smoothing=rng.randrange(2),interval=f32(rng.choice((.008,.01,.02,.1))),source=rng.randrange(2),snrs=[rng.randrange(1001) for _ in range(256)])
                store=TrackerStore();store.records[0]=bytes(t)
                motion=dataclasses.replace(p.motion,size_weight=f32(.3),size_smoothing=q['smoothing'],reported=dict(p.motion.reported,noise=q['noise'],previous_source=q['previous_source']))
                incoming,delta,error,_=motion_prefix(store,0,bytes(r),profile=motion,interval=q['interval'])
                indexes=update_kalman(store,0,profile=p.kalman,interval=q['interval'],source=q['source'],thresholds=(),snrs=q['snrs'],count=0)
                bits=lambda v:struct.unpack('<I',struct.pack('<f',v))[0]
                expected=dict(record=store.records[0].hex(),incoming=incoming.hex(),delta=bits(delta),error=bits(error),indexes=list(indexes))
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
                if actual!=expected:
                    (output/'failure.json').write_text(json.dumps(dict(index=index,query=q,actual=actual,expected=expected),indent=2));raise AssertionError(f'motion case {index}')
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(cases=4000,exact=True,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
