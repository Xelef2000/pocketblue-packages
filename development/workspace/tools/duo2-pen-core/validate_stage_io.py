"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 from pen_beacon_helpers import prepare_beacon,handle_beacon,copy_beacon
 from pen_pressure_helpers import prepare_pressure,handle_pressure
 from pen_puc import update_puc
 r=random.Random(20261204)
 for i in range(5000):
  data=bytearray(r.randbytes(0x169a));source=bytearray(r.randbytes(0x1348));source[0x18]=r.randrange(9);process=bytearray(r.randbytes(0x180));result=bytearray(r.randbytes(0x448));region=r.randrange(256);address=r.randrange(2**48);obj=r.randrange(2**48)
  q=dict(op='beacon_prepare',data=data.hex(),source=source.hex(),process=process.hex(),result=result.hex(),region=region,address=address,object_address=obj);error=None
  try:prepare_beacon(data,source,process,result,region,obj,address)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(result=result.hex(),error=error))
  result=r.randbytes(0x128);q=dict(op='beacon_handle',data=data.hex(),process=process.hex(),result=result.hex());handle_beacon(data,process,result);yield q,dict(ok=dict(data=data.hex(),process=process.hex()))
  result=bytearray(r.randbytes(16));q=dict(op='beacon_copy',source=source.hex(),result=result.hex());copy_beacon(source,result);yield q,dict(ok=result.hex())
  result=bytearray(r.randbytes(0x460));digital=r.randbytes(0x34);q=dict(op='pressure_prepare',data=data.hex(),process=process.hex(),digital=digital.hex(),source=source.hex(),result=result.hex(),region=region,address=address);prepare_pressure(data,process,digital,source,result,region,address);yield q,dict(ok=dict(result=result.hex(),error=None))
  result=bytearray(r.randbytes(0xc8));struct.pack_into('<H',result,0,r.choice([0,4096,4097,65534,65535]));q=dict(op='pressure_handle',data=data.hex(),process=process.hex(),result=result.hex());handle_pressure(data,process,result);yield q,dict(ok=dict(data=data.hex(),process=process.hex(),result=result.hex()))
  data=bytearray(r.randbytes(0xd68));source=bytearray(r.randbytes(0x408));source[0x2b0]=r.randrange(4);data[0x938:0x93a]=bytes([r.randrange(3),r.randrange(3)])
  for off in range(0x41,0x4d):source[off]=r.randrange(2)
  struct.pack_into('<2I',data,0xe8,r.randrange(4),r.randrange(4));preserve=bool(r.randrange(2));q=dict(op='puc',data=data.hex(),source=source.hex(),preserve=preserve);update_puc(data,source,preserve);yield q,dict(ok=dict(data=data.hex(),source=source.hex()))

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,query=q,actual=actual,expected=expected)));raise AssertionError(n)
   n+=1
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_queries=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()
