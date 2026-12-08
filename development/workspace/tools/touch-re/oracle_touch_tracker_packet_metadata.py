"""Compare packet-derived paired metadata before detector processing."""
from pathlib import Path
import json
from collections import Counter
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE,arm64_const as arm
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_tracker_packet_metadata import TrackerPacketMetadata
from touch_detector_profile import load_detector,decode_bytes
from touch_owned_pen_rejection import PenFrame
from touch_firmware_reports import FirmwareReports


def install(r,capture,descriptor,profile):
    fixture=json.loads(Path(profile).read_text(),object_hook=decode_bytes)
    context=fixture['context']
    inputs=TrackerPacketMetadata(panel_geometry=fixture['panel'])
    detector=load_detector(fixture)
    name=Path(capture).name.removeprefix('duo2-stock-touch-').rsplit('-',2)[0]
    feedback=json.loads(Path('/results/handoff-feedback-'+name+'-20261108-02.json').read_text())
    events={event['packet_index']:event for event in feedback['events']}
    pen=PenFrame(*(context[key] for key in ('pen_present','pen_position','pen_orientation','pen_side','pen_angle','pen_valid','pen_category')))
    def frames():
        packet_index=0
        for timestamp,raw in paired_records(Path(capture),Path(descriptor).read_bytes()):
            if raw and raw[0] in TOUCH_REPORT_REGIONS:
                packet=decode_touch_packet(raw);packet_index+=1
                if packet_index in events:
                    headers=[u.values for u in packet.auxiliary if u.kind=='header']
                    blobs=[u.values[0] for u in packet.auxiliary if u.kind=='firmware_blobs']
                    firmware=FirmwareReports()
                    firmware.decode(blobs[0],width=fixture['profile']['post']['reports']['dimensions'][0],height=fixture['profile']['post']['reports']['dimensions'][1])
                    assert firmware.count==1
                    detector.transition(firmware.handoff_report(),sequence=headers[0][1],source=context['source'],
                        shared_flag=events[packet_index]['shared_flag'],history_flags=firmware.history_flags)
                frame=inputs.push(packet)
                if frame is not None:
                    incoming,general=frame
                    result=detector.push(heat=incoming.heat,sequence=incoming.sequence,noise=incoming.noise,
                        pen_source=context['pen_source'],source=context['source'],pen_frame=pen,pen_position=None,
                        rows=incoming.rows,orientation_count=context['orientation_count'],frame_mode=context['frame_mode'])
                    event=result['reports'][0]==1 and result['reports'][2]==1
                    inputs.finish(inputs.general[incoming.region],event)
                    yield incoming,general
    source=frames();stats=dict(calls=0,time_writes=Counter(),differences=Counter());watched=set()
    def entry(uc,address,size,unused):
        incoming,expected=next(source)
        ptr=uc.reg_read(arm.UC_ARM64_REG_X1)+0xb6a4
        actual=bytes(uc.mem_read(ptr,0x43))
        if ptr not in watched:
            watched.add(ptr)
            def writing(uc,access,address,size,value,unused):
                stats['time_writes'][hex(uc.reg_read(arm.UC_ARM64_REG_PC))]+=1
            uc.hook_add(UC_HOOK_MEM_WRITE,writing,begin=ptr+8,end=ptr+11)
        differences=[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
        stats['differences'].update(v[0] for v in differences)
        assert actual==expected[:0x43],(stats['calls'],incoming.packet_index,stats['time_writes'],[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b])
        stats['calls']+=1
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5d982c,end=0x5d982c)
    return stats
