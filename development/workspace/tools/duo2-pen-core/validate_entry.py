"""Compare pressure-entry state including linear scans into retained headers."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_pressure_entry import PressureEntryHistory

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
    rng=random.Random(20261110);expected=[];count=0
    with (a.output/'queries.jsonl').open('w') as out:
        for i in range(400):
            data=bytearray(rng.randbytes(80));struct.pack_into('<3Q',data,0x28,rng.randrange(5),rng.randrange(5),rng.randrange(6))
            s=PressureEntryHistory(data);actions=[];states=[];cycle=rng.getrandbits(32)
            for j in range(250):
                kind=rng.choice(['add','add','output','remove','reset']);cycle=(cycle+rng.randrange(1000))&0xffffffff
                action=[kind];result=None
                if kind=='add':
                    pressure=rng.randrange(65536);action.extend([pressure,cycle]);s.add(pressure,cycle)
                elif kind=='reset':s.reset()
                elif kind=='remove':action.append(cycle);s.remove_old(cycle)
                else:action.append(cycle);result=s.output(cycle)
                actions.append(action);states.append([list(s.data),result]);count+=1
            out.write(json.dumps(dict(op='entry',data=list(data),actions=actions))+'\n');expected.append(dict(ok=states))
    expected=json.loads(json.dumps(expected))
    with (a.output/'queries.jsonl').open() as inp:r=subprocess.run([str(a.binary.resolve())],stdin=inp,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):assert x==y,i
    summary=dict(exact_sequences=len(expected),exact_actions=count);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()
