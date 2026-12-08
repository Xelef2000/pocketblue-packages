#!/usr/bin/env python3
"""Replay retained timing with alternating synthetic detector-event decisions."""
import gzip,hashlib,json,pathlib,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_packet import decode_touch_packet
from touch_tracker_packet_metadata import TrackerPacketMetadata

def main():
    binary,queries,output=sys.argv[1:]
    out=pathlib.Path(output);out.mkdir(exist_ok=False)
    proc=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    digest=hashlib.sha256();count=0;paired=0
    try:
        with gzip.open(queries,'rt') as source,gzip.open(out/'queries.jsonl.gz','wt') as export:
            for line in source:
                q=json.loads(line)
                if q.get('reset'):
                    state=TrackerPacketMetadata(panel_geometry=dict(dimension=30,row_count=21,left_or_top=1,vertical=True))
                    expected=dict(reset=True)
                else:
                    count+=1;q['event']=count%3==0
                    incoming=state.push(decode_touch_packet(bytes.fromhex(q['hex'])))
                    before=None
                    if incoming is not None:
                        paired+=1;item,general=incoming;before=list(general)
                        state.finish(state.general[item.region],q['event'])
                    expected=dict(before=before,general=[list(g) for g in state.general],previous_sequence=state.previous_sequence)
                line=json.dumps(q)+'\n';export.write(line);proc.stdin.write(line);proc.stdin.flush()
                response=proc.stdout.readline()
                if not response:raise RuntimeError('checker exited')
                digest.update(response.encode())
                actual=json.loads(response)
                if actual!=expected:raise AssertionError(f'packet {count}: metadata mismatch')
    finally:
        proc.stdin.close();code=proc.wait()
    assert code==0
    result=dict(packets=count,pairs=paired,exact=True,synthetic_detector_events=True,stdout_sha256=digest.hexdigest())
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
