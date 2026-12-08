"""Offline differential validation of Rust touch packets; no device writes."""
import argparse,dataclasses,json,struct,subprocess,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet,FirmwareBlob

def canonical(v):
    if isinstance(v,bytes):return v.hex()
    if isinstance(v,FirmwareBlob):
        d=dataclasses.asdict(v);d['xy_bits']=[struct.unpack('<I',struct.pack('<f',d.pop(k)))[0] for k in ['x','y']];return canonical(d)
    if isinstance(v,dict):return {k:canonical(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [canonical(x) for x in v]
    return v

def expected(frame):
    p=decode_touch_packet(frame)
    return dict(region=p.region,scan_time=p.scan_time,heat=canonical(p.heat),auxiliary=[dict(kind=u.kind,values=canonical(u.values)) for u in p.auxiliary],skipped_sections=list(p.skipped_sections))

def main():
    a=argparse.ArgumentParser();a.add_argument('binary');a.add_argument('descriptor',type=Path);a.add_argument('output',type=Path);a.add_argument('captures',type=Path,nargs='+');a.add_argument('--export',type=Path);args=a.parse_args();args.output.mkdir(exist_ok=False)
    proc=subprocess.Popen([args.binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);summary=[];export=args.export.open('x') if args.export else None
    try:
        for capture in args.captures:
            count=0;digest=hashlib.sha256()
            for _,frame in paired_records(capture,args.descriptor.read_bytes()):
                if frame[0] not in TOUCH_REPORT_REGIONS:continue
                q=json.dumps({'hex':frame.hex()});ref=expected(frame)
                proc.stdin.write(q+'\n');proc.stdin.flush();line=proc.stdout.readline()
                if not line:raise RuntimeError('Rust checker exited')
                got=json.loads(line)
                if got!=ref:
                    (args.output/'failure.json').write_text(json.dumps(dict(capture=str(capture),index=count,query=q,expected=ref,actual=got),indent=2));raise ValueError(f'mismatch: {capture} packet {count}')
                digest.update(json.dumps(ref,sort_keys=True,separators=(',',':')).encode());count+=1
                if export:export.write(q+'\n')
            r=dict(capture=str(capture),packets=count,exact=True,decoded_sha256=digest.hexdigest());summary.append(r);print(json.dumps(r),flush=True)
    finally:
        proc.stdin.close();code=proc.wait()
        if export:export.close()
    assert code==0
    (args.output/'verification.json').write_text(json.dumps(dict(recordings=summary,packets=sum(r['packets'] for r in summary),exact=True),indent=2)+'\n')
if __name__=='__main__':main()
