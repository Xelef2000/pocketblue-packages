#!/usr/bin/env python3
import hashlib,json,pathlib,random,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_profile_codec import decode
from touch_tracker_store import TrackerStore
from touch_tracker_events import TrackerEventState
from touch_tracker_prepare import TrackerFrameState,TrackerPreparation
from touch_tracker_history import prepare_history
from touch_tracker_jitter import restrict_jitter
from touch_geometry import f32

def main():
    binary,original,exported,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    p=json.loads(pathlib.Path(original).read_text(),object_hook=decode)['profile'];rng=random.Random(20261110);proc=subprocess.Popen([binary,exported],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();routes={}
    with (output/'queries.jsonl').open('w') as export:
        try:
            for index in range(4000):
                t=bytearray(p.initial_records[0]);r=bytearray(52);op=('open','history','jitter','prepare','events')[index%5]
                x,y=rng.uniform(1,119),rng.uniform(1,173)
                for offset in (0,0x18,0x20,0x28,0x30,0x38,0xdc,0x160):struct.pack_into('<2f',t,offset,x+rng.uniform(-.5,.5),y+rng.uniform(-.5,.5))
                for offset in (0x58,):struct.pack_into('<2f',t,offset,rng.uniform(-200,200),rng.uniform(-200,200))
                struct.pack_into('<f',t,0x70,rng.choice((0,100,200)));struct.pack_into('<I',t,0xd4,rng.randrange(6));t[0x10d]=rng.randrange(4);t[0x10e]=rng.randrange(16)
                for offset in (0x141,0x142,0x148,0x157,0x1c1):t[offset]=rng.randrange(2)
                struct.pack_into('<I',t,0xe4,rng.randrange(4));struct.pack_into('<I',t,0xe8,rng.choice((0,7,8,2**32-1)));struct.pack_into('<I',t,0x198,rng.randrange(3));struct.pack_into('<H',t,0xf2,rng.choice((0,65535)))
                for offset in (0xec,0xed,0xee,0xef,0xf0):t[offset]=rng.randrange(2)
                struct.pack_into('<4f',r,0,rng.choice((0.,1.,50.,120.)),rng.choice((0.,1.,100.,174.)),10.,20.);struct.pack_into('<4H',r,0x18,2,3,8,10);struct.pack_into('<I',r,0x14,rng.randrange(256));struct.pack_into('<2H',r,0x20,rng.randrange(20),rng.randrange(20));r[0x29]=rng.randrange(2);r[0x30]=rng.randrange(2);r[0x32]=rng.randrange(2)
                sequence=rng.choice((0,1,2,95,100,65535));general=bytearray(192);struct.pack_into('<H',general,4,sequence);struct.pack_into('<I',general,8,rng.choice((0,10000,2**32-1)));general[13]=rng.randrange(2);struct.pack_into('<I',general,16,10000)
                q=dict(op=op,record=t.hex(),report=r.hex(),source=rng.randrange(2),active=rng.choice((0,1,20)),identifier=rng.choice((0,65533,65534,65535)),blocked=rng.randrange(2),flag=rng.randrange(2),irregular=rng.randrange(4),sequence=sequence,previous=rng.choice((0,1,90,65535)),general=general.hex())
                if op=='history' and index%20 in (1,6):
                    q['source']=0;q['flag']=0;t[0x10d]=0
                    if index%20==1:struct.pack_into('<2f',t,0x38,0.,50.)
                    else:
                        struct.pack_into('<2f',t,0x28,0.,50.);struct.pack_into('<2f',t,0x38,1.,50.)
                    q['record']=t.hex()
                store=TrackerStore();store.records[0]=bytes(t);store.order=[0];store.active=q['active'];store.identifier=q['identifier']
                if op=='open':
                    incoming,slot,reason=store.open(bytes(r),profile=p.admission['profile'],source=q['source'],kind=5,config_byte=1,irregular=2,margin=2.,bounds=p.admission['bounds'],blocked=(q['blocked'],)*2);result=dict(incoming=incoming.hex(),index=slot,reason=reason)
                elif op=='history':result=prepare_history(store,0,profile=p.updates[0].history,source=q['source'],frame_flag=q['flag'],irregular=q['irregular']);routes[result]=routes.get(result,0)+1
                elif op=='jitter':result=restrict_jitter(store,0,profile=p.updates[0].jitter,source=q['source'])
                elif op=='prepare':
                    state=TrackerFrameState(previous_flag=q['source'],current_flag=q['flag']);frame=TrackerPreparation(f32(.01),q['source'],(1,0),q['irregular'],1,1);noise=state.prepare(store,frame,velocity_threshold=100.);result=dict(noise=noise,flags=[state.previous_flag,state.current_flag,state.high_noise,state.enough_velocity])
                else:
                    events=TrackerEventState(q['previous'],q['previous'],3,0);forced=events.retire(store,q['sequence'],previous_source=q['source']);general,event=events.timing(general);events.history(event,q['flag'],0,0);result=dict(forced=forced,event=event,general=general.hex(),consecutive=events.consecutive,carried=events.carried)
                expected=json.loads(json.dumps(dict(result=result,records=[r.hex() for r in store.records],history=[b.hex() for b in store.histories[0]],active=store.active,opened=store.opened,identifier=store.identifier,order=store.order)))
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
                if actual!=expected:
                    (output/'failure.json').write_text(json.dumps(dict(index=index,query=q,actual=actual,expected=expected),indent=2));raise AssertionError(f'tracker state case {index}')
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(cases=4000,exact=True,history_routes=routes,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
