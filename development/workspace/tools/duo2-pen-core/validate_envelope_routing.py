"""Replay shared-ID touch regressions and seven full pen recordings through routing."""
import argparse,base64,hashlib,json,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from hid_bundles import report_layout,split_bundle

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('captures',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=True)
 lengths={rid:v['bytes'] for (kind,rid),v in report_layout((a.captures/'android-d6-report-descriptor.bin').read_bytes()).items() if kind=='input'}
 pen_names=[('speed-pause','20261103'),('geometry-tilt','20261103'),('multiedge','20261030'),('mixed-power','20261030'),('slow-fast','20261030'),('perimeter','20261027'),('tip-geometry','20261103')]
 expected=[];counts={'touch':0,'pen':0,'malformed':0}
 with (a.output/'queries.jsonl').open('w') as q:
  for path in sorted(a.captures.glob('duo2-stock-touch-*.jsonl'))+[a.captures/f'duo2-stock-pen-{n}-{d}-01.jsonl' for n,d in pen_names]:
   touch='-touch-' in path.name
   for line in path.open():
    r=json.loads(line)
    if r.get('kind')!='hid':continue
    for _,frame in split_bundle(base64.b64decode(r['bytes']),lengths):
     if frame[0] not in (11,13,26,61,63,76):continue
     if touch:
      # The saved regression cases are complete heat + auxiliary envelopes.
      assert frame[14:16]==b'\x00\x01'
      want={'route':'touch'};counts['touch']+=1
     else:
      end=struct.unpack_from('<I',frame,3)[0]+3;size=struct.unpack_from('<I',frame,10)[0]
      assert end<=len(frame) and size>=7 and end==10+size and frame[14:16]==b'\x00\xff'
      want={'route':'pen','sha256':hashlib.sha256(frame[17:end]).hexdigest()};counts['pen']+=1
     q.write(json.dumps(frame.hex())+'\n');expected.append(want)
     if touch:
      for bad in [frame[:16],frame[:100],frame[:22]+b'\x00\x00\x00\x00'+frame[26:]]:
       q.write(json.dumps(bad.hex())+'\n');expected.append({'route':'error'});counts['malformed']+=1
 with (a.output/'queries.jsonl').open() as inp,(a.output/'host-results.jsonl').open('w') as out:
  subprocess.run([str(a.binary.resolve())],stdin=inp,stdout=out,check=True)
 with (a.output/'host-results.jsonl').open() as f:
  for i,want in enumerate(expected):assert json.loads(next(f))==want,i
  assert f.read()==''
 result=dict(counts=counts,exact_cases=len(expected),result_sha256=hashlib.sha256((a.output/'host-results.jsonl').read_bytes()).hexdigest())
 (a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()
