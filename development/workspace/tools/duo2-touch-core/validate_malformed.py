"""Exercise valid auxiliary families, truncation and malformed envelopes."""
import json,random,struct,subprocess,sys,hashlib,gzip
from pathlib import Path
from validate_packets import expected
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from touch_packet import AuxiliaryParseError

def record(kind,payload):return bytes([kind,0])+struct.pack('<H',len(payload))+payload
def frame(aux):
    body=struct.pack('<IH',7+len(aux),0xff00)+b'\0'+aux
    return b'\x08\0\0'+struct.pack('<I',7+len(body))+b'\0'*3+body
rng=random.Random(20261110)
records=[record(k,bytes(n)) for k,n in [(0,8),(2,8),(6,4),(7,4),(50,5),(35,0),(52,0),(86,20),(3,8),(4,2),(18,4),(255,0)]]
records += [record(4,bytes([16,2])+b'\0'*64),record(50,bytes(4)+bytes([10])+bytes(range(10))),record(18,bytes([20,0,0,0])+bytes(400))]
cases=[]
for r in records:
    f=frame(r);cases.append(f);cases.extend(f[:i] for i in range(len(f)))
for _ in range(4000):
    f=bytearray(frame(rng.choice(records)))
    for _ in range(rng.randint(1,4)):f[rng.randrange(len(f))]=rng.randrange(256)
    cases.append(bytes(f))
cases += [frame(record(255,b'')*101),frame(record(0,b'')),frame(record(4,bytes([17,0]))),frame(record(50,bytes(4)+bytes([11])))]
proc=subprocess.Popen([sys.argv[1]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);valid=invalid=0
sha=hashlib.sha256()
export=gzip.open(sys.argv[3],"xt") if len(sys.argv)>3 else None
for index,f in enumerate(cases):
    try:ref=expected(f);error=None
    except (ValueError,struct.error) as e:ref=None;error=e
    query=json.dumps({'hex':f.hex()})+'\n'
    if export:export.write(query)
    proc.stdin.write(query);proc.stdin.flush();line=proc.stdout.readline();sha.update(line.encode());got=json.loads(line)
    if error is None:
        assert got==ref,(index,got,ref);valid+=1
    else:
        assert 'error' in got,(index,got,str(error));invalid+=1
        if isinstance(error,AuxiliaryParseError):assert got['offset']==error.offset and got['code']==error.code,(index,got,str(error))
proc.stdin.close();assert proc.wait()==0
if export:export.close()
result=dict(cases=len(cases),valid=valid,invalid=invalid,exact=True,rust_output_sha256=sha.hexdigest())
Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+'\n');print(result)
