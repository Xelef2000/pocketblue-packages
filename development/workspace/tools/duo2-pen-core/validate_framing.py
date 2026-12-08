"""Compare bounded HID framing with existing descriptor/bundle oracle and captures."""
import argparse,base64,json,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from hid_bundles import report_layout,split_bundle

def reference(data,lengths):
    result=[]
    for off,frame in split_bundle(data,lengths):
        headers=None
        if frame[0] in (0x0b,0x0d,0x1a,0x3d,0x3f,0x4c):
            declared=struct.unpack_from('<I',frame,3)[0]+3;size=struct.unpack_from('<I',frame,10)[0]
            if declared>len(frame) or size<7 or size>5007 or declared!=10+size or struct.unpack_from('<H',frame,14)[0]!=0xff00:raise ValueError('envelope')
            payload=frame[17:17+size-7];pos=0;headers=[]
            while pos<len(payload):
                kind,_,length=struct.unpack_from('<BBH',payload,pos);end=pos+4+length
                if end>len(payload):raise ValueError('section')
                headers.append([kind,length]);pos=end
                if len(headers)>100:raise ValueError('section bound')
        result.append([off,len(frame),frame[0],headers])
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('descriptor',type=Path);p.add_argument('captures',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
    layout=report_layout(a.descriptor.read_bytes());lengths={rid:v['bytes'] for (kind,rid),v in layout.items() if kind=='input'};expected=[]
    with (a.output/'queries.jsonl').open('w') as f:
        def add(data):
            f.write(json.dumps(list(data))+'\n')
            try:expected.append(dict(ok=reference(data,lengths)))
            except (ValueError,struct.error):expected.append(dict(error=True))
        for name,date in [('speed-pause','20261103'),('geometry-tilt','20261103'),('multiedge','20261030'),('mixed-power','20261030'),('slow-fast','20261030'),('perimeter','20261027'),('tip-geometry','20261103')]:
            count=0
            with (a.captures/f'duo2-stock-pen-{name}-{date}-01.jsonl').open() as src:
                for line in src:
                    record=json.loads(line)
                    if record['kind']!='hid':continue
                    data=base64.b64decode(record['bytes']);add(data);count+=1
                    if count%10==0:add(data[:-1])
                    if count==500:break
        for data in [b'',b'\x00',b'\xff',b'\x0b']:add(data)
    with (a.output/'queries.jsonl').open() as inp:r=subprocess.run([str(a.binary.resolve()),str(a.descriptor)],stdin=inp,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()];assert actual.pop(0)==[lengths.get(i,0) for i in range(256)];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):assert x==y,i
    summary=dict(exact_cases=len(expected),numbered_input_reports=len(lengths));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()
