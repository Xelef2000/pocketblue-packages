"""State-by-state Rust speed estimator comparison against the offline oracle."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_speed import SpeedEstimator

def bits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
def value(x):return struct.unpack('<f',struct.pack('<I',x))[0]
def encode(s,result):
    return dict(result=list(result),data=list(s.data),history=[[h[0],h[1],bits(h[2]),bits(h[3]),h[4]] for h in s.history],speeds=[bits(x) for x in s.speeds],times=[bits(x) for x in s.times],features=[[bits(x) for x in row] for row in s.features])
def reference(q):
    p={k:([value(v) for v in x] if k=='weights' else x if k.endswith('_count') else value(x)) for k,x in q['profile'].items()}
    s=SpeedEstimator(bytes(q['data']),[(h[0],h[1],value(h[2]),value(h[3]),h[4]) for h in q['history']],[value(x) for x in q['speeds']],[value(x) for x in q['times']],[[value(x) for x in r] for r in q['features']],p)
    return [encode(s,s.update(bytes(source))) for source in q['sources']]
def cases():
    rng=random.Random(20261110)
    for case in range(100):
        p=dict(noise_a=0.05,noise_b=0.2,min_time=0.5,max_time=100.,position_noise=2.,min_position_noise=1.,hysteresis=0.8,max_speed=50.,inverse_max=0.02,data_count=rng.choice([0,1,16,32]),speed_count=rng.choice([0,1,5,16]),weights=[1.,0.7,0.5,0.3,0.1])
        if case%5==0:p.update(noise_a=0.,noise_b=0.)
        if case%7==0:p.update(min_time=0.,max_time=1e9)
        p={k:([bits(v) for v in x] if k=='weights' else x if k.endswith('_count') else bits(x)) for k,x in p.items()}
        data=bytearray(0x98);data[0]=case%2;sources=[];stamp=16777000 if data[0] else 65500
        for i in range(200):
            b=bytearray(rng.randbytes(0xc0));b[4]=rng.choice([1,1,2,2,3]);struct.pack_into('<I',b,0x10,rng.choice([0,1,2,5,6,7]));struct.pack_into('<I',b,0x20,rng.randrange(3));struct.pack_into('<I',b,0x28,0 if i%127==0 else rng.choice([2,2,2,3]));b[0x34]=int(i%131==0)
            struct.pack_into('<2f',b,0x40,rng.uniform(0.1,20),rng.uniform(0.1,20));stamp=(stamp+rng.randrange(0,40)) & (0xffffff if data[0] else 0xffff);struct.pack_into('<I',b,0x50,stamp)
            struct.pack_into('<2i',b,0x5c,*[rng.choice([-2147483648,2147483647,rng.randrange(-10000,10000)]) if case%9==0 else rng.randrange(-10000,10000) for _ in range(2)])
            struct.pack_into('<f',b,0xbc,0.001 if case%11 else rng.choice([0.,-0.0,1.,1000.]))
            sources.append(list(b))
        yield dict(profile=p,data=list(data),history=[],speeds=[],times=[],features=[],sources=sources)
def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
    with (a.output/'queries.jsonl').open('w') as f:
        for q in cases():f.write(json.dumps(q)+'\n');expected.append(dict(ok=reference(q)))
    with (a.output/'queries.jsonl').open() as f:r=subprocess.run([str(a.binary.resolve())],stdin=f,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()];assert len(actual)==len(expected)
    for i,(a1,b1) in enumerate(zip(actual,expected)):
        if a1!=b1:
            for j,(x,y) in enumerate(zip(a1.get('ok',[]),b1['ok'])):
                if x!=y:raise AssertionError((i,j,{k:(x[k],y[k]) for k in x if x[k]!=y[k]}))
            raise AssertionError((i,a1))
    summary=dict(exact_sequences=len(expected),exact_updates=sum(len(x['ok']) for x in expected));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()
