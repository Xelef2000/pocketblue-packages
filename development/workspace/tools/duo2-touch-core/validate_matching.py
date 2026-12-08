#!/usr/bin/env python3
"""Persistent assignment/open/update matching; compare full owned record storage."""
import hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_detection_store import DetectionStore,OtfcContext
from touch_detection_matching import MatchingProfile,match_detections

def main():
    binary,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    rng=random.Random(20261110);store=DetectionStore();otfc=OtfcContext(True,struct.unpack('<f',struct.pack('<f',.1))[0],3,(10,10),100)
    profile=MatchingProfile((32.,32.),10000,5.,8.,.04,.5,tuple(i/256 for i in range(256)))
    proc=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();previous=0;action_counts={}
    def check(q,result):
        expected=dict(result=json.loads(json.dumps(result)),active=store.active,allocated=store.allocated,records_sha256=hashlib.sha256(b''.join(store.records)).hexdigest(),aggregate=list(otfc.aggregate),allowed=list(otfc.allowed))
        line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
        if actual!=expected:
            (output/'failure.json').write_text(json.dumps(dict(query=q,actual=actual,expected=expected),indent=2));raise AssertionError('matching differs')
    with (output/'queries.jsonl').open('w') as export:
        try:
            for frame in range(1500):
                # Retire unmatched records; separately test gaps and slot reuse.
                for index in range(48):
                    if store.status(index) and not store.records[index][0x47]:
                        store.set_status(index,0);check(dict(op='status',index=index,value=0),None)
                count=frame%11 if frame%19 else 0;blobs=[]
                for index in range(count):
                    b=bytearray(176);x=(frame%60)*.4+index*.1;y=5+index*2
                    if frame%17==0:x=rng.uniform(0,29)
                    struct.pack_into('<2ff',b,0x24,x,y,2.);struct.pack_into('<4H',b,0x30,1,2,4,5)
                    struct.pack_into('<4H',b,0x38,4,4,index,0);b[0x40:0x44]=bytes((1,index+1,index+1,0));b[0x4c]=100;b[0x4d]=b[0x4e]=1
                    struct.pack_into('<4f',b,0xa0,1.,2.,3.,4.);blobs.append(bytes(b))
                q=dict(op='match',blobs=[b.hex() for b in blobs],previous_count=previous,frame=frame%2)
                result=match_detections(store,blobs,profile=profile,previous_count=previous,frame_flags=q['frame'],otfc=otfc)
                for action,_,_ in result:action_counts[action]=action_counts.get(action,0)+1
                check(q,result);previous=count
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(frames=1500,exact=True,actions=action_counts,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
