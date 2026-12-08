"""Compare retained paired input state after every packet against Python reference."""
import argparse,dataclasses,gzip,hashlib,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_detector_input import DetectorPacketInputs

def digest(b):return hashlib.sha256(b).hexdigest()
def state(s,item):
    panels=[]
    for p in s.panels.panels:
        v=dataclasses.asdict(p);v['heat_sha256']=digest(v.pop('heat'));v['noise']=list(v['noise']);v['status']=list(v['status']);panels.append(v)
    return dict(packets=s.panels.packet_count,pairs=s.panels.pair_count,panels=panels,windows_sha256=[digest(w) for w in s.windows],input=None if item is None else dict(region=item.region,sequence=item.sequence,heat_sha256=digest(item.heat),noise=list(item.noise),rows_sha256=digest(item.rows)))
def main():
    p=argparse.ArgumentParser();p.add_argument('binary');p.add_argument('descriptor',type=Path);p.add_argument('output',type=Path);p.add_argument('captures',type=Path,nargs='+');a=p.parse_args();a.output.mkdir(exist_ok=False)
    proc=subprocess.Popen([a.binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);sha=hashlib.sha256();results=[]
    with gzip.open(a.output/'queries.jsonl.gz','xt') as export:
        def query(q):
            line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush();result=proc.stdout.readline()
            if not result:raise RuntimeError('Rust checker exited')
            sha.update(result.encode());return json.loads(result)
        try:
            for capture in a.captures:
                assert query({'reset':True})=={'reset':True}
                s=DetectorPacketInputs(panel_geometry=dict(dimension=30,row_count=21,left_or_top=1,vertical=True))
                for _,frame in paired_records(capture,a.descriptor.read_bytes()):
                    if frame[0] not in TOUCH_REPORT_REGIONS:continue
                    item=s.push(decode_touch_packet(frame));ref=state(s,item);got=query({'hex':frame.hex()})
                    if got!=ref:
                        (a.output/'failure.json').write_text(json.dumps(dict(capture=str(capture),packet=s.panels.packet_count,expected=ref,actual=got),indent=2));raise ValueError('retained-state mismatch')
                r=dict(capture=str(capture),packets=s.panels.packet_count,pairs=s.panels.pair_count,exact=True);results.append(r);print(json.dumps(r),flush=True)
        finally:proc.stdin.close();code=proc.wait()
    assert code==0
    (a.output/'verification.json').write_text(json.dumps(dict(recordings=results,packets=sum(r['packets'] for r in results),pairs=sum(r['pairs'] for r in results),rust_output_sha256=sha.hexdigest(),exact=True),indent=2)+'\n')
if __name__=='__main__':main()
