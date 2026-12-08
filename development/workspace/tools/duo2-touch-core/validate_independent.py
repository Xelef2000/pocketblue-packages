#!/usr/bin/env python3
"""Linux independent receiver shadow against isolated Python reference engines."""
import dataclasses,hashlib,json,pathlib,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_detector_profile import load_detector,decode_bytes
from touch_tracker_profile_codec import decode
from touch_tracker_pipeline import TrackerPipeline
from touch_tracker_packet_metadata import TrackerPacketMetadata
from touch_packet import decode_touch_packet
from touch_owned_pen_rejection import PenFrame
from touch_detection_palm_state import palm_state

def main():
 binary,directory,capture,output=sys.argv[1:];directory=pathlib.Path(directory);output=pathlib.Path(output);output.mkdir(exist_ok=False)
 d=json.loads((directory/'portable-detector-profile-20261108-02.json').read_text(),object_hook=decode_bytes);t=json.loads((directory/'portable-tracker-profile-20261108-02.json').read_text(),object_hook=decode)['profile'];detectors=[load_detector(d) for _ in range(2)];trackers=[TrackerPipeline(t) for _ in range(2)];inputs=[TrackerPacketMetadata(panel_geometry=d['panel']) for _ in range(2)];counts=[0,0];contacts=[0,0];sha=hashlib.sha256()
 proc=subprocess.Popen([binary,str(directory)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
 with (output/'queries.jsonl').open('w') as queries:
  try:
   for line in pathlib.Path(capture).read_text().splitlines():
    q=json.loads(line)
    if q['event']!='packet':continue
    packet=decode_touch_packet(bytes.fromhex(q['hex']));region=packet.region
    if packet.heat is None:
     assert all(a.kind in ('header','telemetry_opaque') for a in packet.auxiliary),'Unsupported live firmware or irregular pass'
     assert inputs[region].push(packet) is None
     text=json.dumps(dict(hex=q['hex']))+'\n';queries.write(text);proc.stdin.write(text);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());assert json.loads(response) is None
     continue
    companion=dataclasses.replace(packet,region=1-region,heat=bytes([180])*630)
    # In this capture cycles are strictly advancing per receiver, so no prior
    # cycle can match the companion before the new real packet arrives.
    assert inputs[region].push(companion) is None
    item,general=inputs[region].push(packet);detector=detectors[region];tracker=trackers[region]
    palm_gate=palm_state(item.sequence,detector.palm.previous,detector.palm.remaining,detector.palm.profile.duration,0,0,detector.palm.profile.configured)[1]
    result=detector.push(heat=item.heat,sequence=item.sequence,noise=item.noise,pen_source=0,source=0,pen_frame=PenFrame(0,(0.,0.),0,0,0,0,180),pen_position=None,rows=item.rows,orientation_count=2,frame_mode=2);reports=result['reports'];event=reports[0]==1 and reports[2]==1
    result=tracker.push([reports[4+i*52:4+(i+1)*52] for i in range(reports[0])],general,gate=reports[1],detector_event=event,heat=True,palm_gate=palm_gate);inputs[region].finish(inputs[region].general[item.region],event)
    for i,r in enumerate(result['incoming']):detector.reports.data[4+i*52:4+(i+1)*52]=r
    expected=dict(region=region,reports=result['reports'].hex());text=json.dumps(dict(hex=q['hex']))+'\n';queries.write(text);proc.stdin.write(text);proc.stdin.flush();response=proc.stdout.readline();sha.update(response.encode());actual=json.loads(response)
    if actual!=expected:
     (output/'failure.json').write_text(json.dumps(dict(index=sum(counts),actual=actual,expected=expected),indent=2));raise AssertionError('Independent receiver mismatch')
    counts[region]+=1;contacts[region]+=result['reports'][0]
  finally:proc.stdin.close();code=proc.wait()
 assert code==0
 result=dict(frames=counts,contacts=contacts,exact=True,scope='heat-only independent Linux receiver adapter, fixed flat inactive pen',stdout_sha256=sha.hexdigest());(output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
