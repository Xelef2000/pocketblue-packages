#!/usr/bin/env python3
import hashlib,json,pathlib,random,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_palm_state import PalmProfile,PalmState

def main():
    binary,output=sys.argv[1:];output=pathlib.Path(output);output.mkdir(exist_ok=False)
    p=PalmState(PalmProfile(True,1000,21,15,1,(30,42),1,200,1));rng=random.Random(20261110)
    proc=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();sequence=65500;routes={}
    with (output/'queries.jsonl').open('w') as export:
        try:
            for index in range(4000):
                op=rng.choice(('advance','decay','observe','lookup','write'));q=dict(op=op);r=None
                if op in ('advance','decay'):
                    sequence=(sequence+rng.choice((1,2,5,11,100,1200)))&65535;q['sequence']=sequence
                    if op=='advance':q.update(pen=rng.randrange(3),source=rng.randrange(3));r=p.advance(sequence,pen=q['pen'],source=q['source'])
                    else:r=p.decay(sequence);routes[r]=routes.get(r,0)+1
                elif op=='observe':p.observe_palm()
                elif op=='lookup':q.update(x=rng.randrange(-2,33),y=rng.randrange(-2,45));r=list(p.lookup((q['x'],q['y'])))
                else:
                    bounds=[rng.randrange(15),rng.randrange(20),rng.randrange(15,30),rng.randrange(20,42)]
                    labels=bytes(rng.randrange(4) for _ in range(42*288));roots=bytes(1 if i<3 else i for i in range(256))
                    q.update(bounds=bounds,labels=list(labels),flag=rng.randrange(4),inline=bool(index%2));r=p.write(bounds,label_at=lambda x,y:labels[y*288+x],parent_of=lambda label:roots[label],wanted=1,flag=q['flag'],inline=q['inline'])
                expected=dict(result=r,first=hashlib.sha256(p.first).hexdigest(),second=hashlib.sha256(p.second).hexdigest(),**{k:getattr(p,k) for k in ('map_remaining','map_previous','remaining','previous','current','active')})
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
                if actual!=expected:raise AssertionError((index,actual,expected))
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    r=dict(actions=4000,exact=True,decay_routes=routes,stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if __name__=='__main__':main()
