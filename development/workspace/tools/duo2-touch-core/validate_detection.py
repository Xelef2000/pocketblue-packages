#!/usr/bin/env python3
"""Differential lifetime/ring/OTFC exercise with deterministic owned records."""
import hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_detection_store import DetectionStore,OtfcContext

def main():
    binary,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    rng=random.Random(20261110);store=DetectionStore();otfc=OtfcContext(True,struct.unpack('<f',struct.pack('<f',.1))[0],3,(10,10),100)
    proc=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    sha=hashlib.sha256();paths={};count=0
    with (output/'queries.jsonl').open('w') as export:
        try:
            for count in range(6000):
                active=[i for i in range(48) if store.status(i)]
                op='open' if not active or count%7==0 else rng.choice(('update','update','update','status','kind','tick'))
                index=rng.choice(active) if active else 0
                q=dict(op=op,index=index);result=None
                if op in ('open','update'):
                    b=bytearray(rng.randbytes(176));b[0x40]=rng.choice((1,1,1,5));b[0x41]=rng.randrange(1,40)
                    for o in (0x24,0x28,0x2c,0xa0,0xa4,0xa8,0xac):struct.pack_into('<f',b,o,rng.uniform(.1,29))
                    struct.pack_into('<4H',b,0x30,2,3,10,20);struct.pack_into('<H',b,0x38,rng.randrange(1,80))
                    b[0x48:0x4c]=bytes(rng.randrange(2) for _ in range(4));b[0x4e]=rng.randrange(5)
                    q.update(blob=b.hex(),count=rng.randrange(1,5),frame=rng.randrange(2))
                    if op=='open':
                        q.update(strength=.1,threshold=.04);result=store.open(bytes(b),strength=.1,threshold=.04,detection_count=q['count'],frame_flags=q['frame'])
                    else:
                        q['weight']=.5;result=store.update(index,bytes(b),detection_count=q['count'],weight=.5,frame_flags=q['frame'],otfc=otfc);paths[result]=paths.get(result,0)+1
                else:
                    q['value']=rng.randrange(7) if op!='tick' else rng.randrange(3)
                    if op=='status':store.set_status(index,q['value'])
                    elif op=='kind':store.set_kind(index,q['value'])
                    else:store.tick_counters(index,q['value'])
                expected=dict(result=result,active=store.active,allocated=store.allocated,records_sha256=hashlib.sha256(b''.join(store.records)).hexdigest(),aggregate=list(otfc.aggregate),allowed=list(otfc.allowed))
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush()
                response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
                if actual!=expected:
                    (output/'failure.json').write_text(json.dumps(dict(case=count,actual=actual,expected=expected),indent=2));raise AssertionError(f'case {count}')
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(actions=count+1,exact=True,paths=paths,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
