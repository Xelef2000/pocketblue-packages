"""Differential pen-section updates, including partial mutations on errors."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_parser_sections import PenSections

def reference(q):
    s=PenSections(bytes([q['fill'][0]])*0x7000,bytes([q['fill'][1]])*0xecec,q['antennas'])
    for which,at,v in q.get('edits',[]):(s.parser if which==0 else s.info)[at]=v
    out=[]
    for a in q['actions']:
        p=bytes(s.parser);i=bytes(s.info)
        try:
            op=a[0]
            if op=='apply':v=s.apply(bytes(a[1]))
            elif op=='process':v=s.process(bytes(a[1]),a[2])
            elif op=='ready':v=s.ready(a[1])
            else:v=s.copy_window(a[1])
            result=dict(ok=v)
        except (ValueError,IndexError,struct.error):result=dict(error=True)
        out.append(dict(parser=[[j,b] for j,(x,b) in enumerate(zip(p,s.parser)) if x!=b],info=[[j,b] for j,(x,b) in enumerate(zip(i,s.info)) if x!=b],protocol=s.protocol_update,result=result))
    return out

def cases():
    rng=random.Random(20261110);lengths={0:8,87:64,88:96,128:100,89:64,90:148,91:212,92:12,93:12,94:28,95:16,98:16,99:4}
    for case in range(1300):
        kind=list(lengths)[case%13];length=lengths[kind];ants=[rng.randrange(1,113) for _ in range(2)];s=bytearray(rng.randbytes(2048));s[0]=kind
        if kind==90:s[149]=rng.choice([0,6,7,8,9,10,11,12]);s[150]=rng.randrange(4)
        if kind==91:length=8+4*sum(ants if case%2 else [n//2 for n in ants])
        if kind==92:s[8]=rng.randrange(18);s[9]=rng.randrange(4);s[13]=rng.choice([0,6,7,8,9,10,11,12]);length=12+96*s[8]
        if kind==95:s[9]=rng.choice([0,6,7,8,9,10,11,12]);s[8]=rng.randrange(4)
        if kind==98:s[16]=rng.randrange(11);s[17]=rng.randrange(4);s[18]=rng.choice([0,6,7,8,9,10,11,12,17])
        if case%7==0:length+=1
        struct.pack_into('<H',s,2,length)
        if case%11==0:s=s[:rng.randrange(160)]
        yield dict(fill=[rng.randrange(256),rng.randrange(256)],antennas=ants,actions=[['apply',list(s)]])
    for case in range(100):
        # Complete ready-window sequences: 95+90+92+98 set 0x928.
        actions=[];counter=case%4;kind=rng.choice([6,7,8,9,10,11])
        for typ,length in [(95,16),(90,148),(92,12+96*3),(98,16)]:
            s=bytearray(length+4);s[0]=typ;struct.pack_into('<H',s,2,length)
            if typ==95:s[9]=kind;s[8]=counter;s[11]=1
            elif typ==90:s[149]=kind;s[150]=counter
            elif typ==92:s[8]=3;s[9]=counter;s[13]=kind
            else:s[18]=kind;s[17]=counter;s[16]=case%9
            actions.append(['apply',list(s)])
        actions.extend([['ready',[0]*6],['ready',[1]*6]])
        yield dict(fill=[0,case%256],antennas=[72,72],actions=actions)
    for case in range(100):
        sections=[]
        for _ in range(rng.randrange(1,15)):
            kind=rng.choice([0,87,89,93,99,200]);length=lengths.get(kind,4);s=bytearray(rng.randbytes(length+4));s[0]=kind;struct.pack_into('<H',s,2,length);sections.extend(s)
        if case%3==0:sections=sections[:-1]
        yield dict(fill=[0,case],antennas=[72,72],actions=[['process',sections,case%2],['ready',[0]*6]])

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[];actions=0
    with (a.output/'queries.jsonl').open('w') as f:
        for q in cases():f.write(json.dumps(q)+'\n');expected.append(dict(ok=reference(q)));actions+=len(q['actions'])
    with (a.output/'queries.jsonl').open() as f:r=subprocess.run([str(a.binary.resolve())],stdin=f,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_cases=len(expected),exact_actions=actions);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()
