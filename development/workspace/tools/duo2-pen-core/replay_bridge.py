"""Research-only Rust stage substitution in the pinned Python replay oracle.

IPC overhead is deliberate isolation, not a proposed live architecture.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('archive','fixture','descriptor','capture','binary_dir','output'):
        p.add_argument(key,type=Path)
    p.add_argument('--limit',type=int,default=50000)
    p.add_argument('--pressure', action='store_true')
    p.add_argument('--speed', action='store_true')
    p.add_argument('--entry', action='store_true')
    p.add_argument('--sections', action='store_true')
    p.add_argument('--reports', action='store_true')
    p.add_argument('--position', action='store_true')
    p.add_argument('--kalman', action='store_true')
    p.add_argument('--correction', action='store_true')
    p.add_argument('--geometry', action='store_true')
    p.add_argument('--angles', action='store_true')
    p.add_argument('--transitions', action='store_true')
    p.add_argument('--tracking',action='store_true')
    p.add_argument('--outbound',action='store_true')
    p.add_argument('--border',action='store_true')
    p.add_argument('--scheduling',action='store_true')
    p.add_argument('--support',action='store_true')
    p.add_argument('--track-input',action='store_true')
    p.add_argument('--zero-force',action='store_true')
    p.add_argument('--tip',action='store_true')
    p.add_argument('--features',action='store_true')
    p.add_argument('--centroid',action='store_true')
    p.add_argument('--hover',action='store_true')
    p.add_argument('--selection',action='store_true')
    p.add_argument('--transfer',action='store_true')
    p.add_argument('--process',action='store_true')
    p.add_argument('--digital',action='store_true')
    p.add_argument('--legacy',action='store_true')
    p.add_argument('--stage-io',action='store_true')
    p.add_argument('--blackprint',action='store_true')
    p.add_argument('--retained',action='store_true')
    p.add_argument('--identity',action='store_true')
    p.add_argument('--manager-report',action='store_true')
    p.add_argument('--manager-window',action='store_true')
    p.add_argument('--recent',action='store_true')
    p.add_argument('--feedback',action='store_true')
    p.add_argument('--magnitude',action='store_true')
    p.add_argument('--magnitude-flow',action='store_true')
    p.add_argument('--power-assembly',action='store_true')
    p.add_argument('--analog-zero',action='store_true')
    p.add_argument('--signal-clean',action='store_true')
    p.add_argument('--pre-solver',action='store_true')
    p.add_argument('--tilt-flow',action='store_true')
    p.add_argument('--feature-flow',action='store_true')
    p.add_argument('--ink-support',action='store_true')
    p.add_argument('--ink-flow',action='store_true')
    p.add_argument('--position-flow',action='store_true')
    p.add_argument('--beacon-flow',action='store_true')
    p.add_argument('--analog-pressure',action='store_true')
    p.add_argument('--pressure-flow',action='store_true')
    p.add_argument('--track-flow',action='store_true')
    p.add_argument('--filter-flow',action='store_true')
    p.add_argument('--smoothing-flow',action='store_true')
    p.add_argument('--report-pipeline',action='store_true')
    p.add_argument('--post-runtime',action='store_true')
    p.add_argument('--process-runtime',action='store_true')
    p.add_argument('--manager-flow',action='store_true')
    a=p.parse_args()
    if a.process_runtime and not (a.process and a.power_assembly and a.magnitude_flow and a.analog_zero and a.beacon_flow and a.position_flow and a.stage_io):
        p.error('--process-runtime requires --process --power-assembly --magnitude-flow --analog-zero --beacon-flow --position-flow --stage-io')
    if a.post_runtime and not (a.report_pipeline and a.track_flow and a.zero_force and a.speed):
        p.error('--post-runtime requires --report-pipeline --track-flow --zero-force --speed')
    if a.output.exists() or not 1<=a.limit<=50000:p.error('new output and limit 1..50000 required')
    sys.path.insert(0,str(a.archive.resolve()))
    import replay_pen_data
    import pen_dft_peak,pen_dft_window,pen_snr
    import pen_pressure_curve,pen_pressure_index,pen_pressure_combine
    import pen_speed,pen_pressure_entry,pen_parser_sections
    import pen_pressure_interpolation,pen_pressure_exit
    from pen_fixture_runtime import FixtureRuntime
    counts=Counter()
    with tempfile.TemporaryDirectory(prefix='duo2-rust-model-') as temporary:
        model_path=Path(temporary)/'programs.json'
        with zipfile.ZipFile(a.fixture) as z:model_path.write_bytes(z.read('programs.json'))
        model=subprocess.Popen([str((a.binary_dir/'duo2-pen-core').resolve()),str(model_path),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        signal=subprocess.Popen([str((a.binary_dir/'signal-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        pressure=subprocess.Popen([str((a.binary_dir/'pressure-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.pressure or a.entry or a.angles else None
        speed=subprocess.Popen([str((a.binary_dir/'speed-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.speed else None
        sections=subprocess.Popen([str((a.binary_dir/'sections-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.sections else None
        reports_worker=subprocess.Popen([str((a.binary_dir/'report-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.reports else None
        position_worker=subprocess.Popen([str((a.binary_dir/'position-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.position else None
        kalman_worker=subprocess.Popen([str((a.binary_dir/'kalman-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.kalman else None
        correction_worker=subprocess.Popen([str((a.binary_dir/'correction-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.correction else None
        geometry_worker=subprocess.Popen([str((a.binary_dir/'geometry-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.geometry else None
        angle_worker=subprocess.Popen([str((a.binary_dir/'angle-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.angles else None
        transition_worker=subprocess.Popen([str((a.binary_dir/'transition-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.transitions else None
        track_worker=subprocess.Popen([str((a.binary_dir/'track-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.tracking else None
        outbound_worker=subprocess.Popen([str((a.binary_dir/'outbound-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.outbound else None
        border_worker=subprocess.Popen([str((a.binary_dir/'border-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.border else None
        scheduling_worker=subprocess.Popen([str((a.binary_dir/'scheduling-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.scheduling else None
        support_worker=subprocess.Popen([str((a.binary_dir/'support-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.support else None
        track_input_worker=subprocess.Popen([str((a.binary_dir/'track-input-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.track_input or a.track_flow else None
        zero_worker=subprocess.Popen([str((a.binary_dir/'zero-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.zero_force else None
        tip_worker=subprocess.Popen([str((a.binary_dir/'tip-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.tip else None
        features_worker=subprocess.Popen([str((a.binary_dir/'features-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.features else None
        centroid_worker=subprocess.Popen([str((a.binary_dir/'centroid-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.centroid else None
        hover_worker=subprocess.Popen([str((a.binary_dir/'hover-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.hover else None
        selection_worker=subprocess.Popen([str((a.binary_dir/'selection-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.selection else None
        transfer_worker=subprocess.Popen([str((a.binary_dir/'transfer-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.transfer else None
        process_worker=subprocess.Popen([str((a.binary_dir/'process-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.process else None
        digital_worker=subprocess.Popen([str((a.binary_dir/'digital-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.digital else None
        legacy_worker=subprocess.Popen([str((a.binary_dir/'legacy-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.legacy else None
        stage_io_worker=subprocess.Popen([str((a.binary_dir/'stage-io-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.stage_io else None
        blackprint_worker=subprocess.Popen([str((a.binary_dir/'blackprint-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.blackprint else None
        retained_worker=subprocess.Popen([str((a.binary_dir/'retained-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.retained else None
        identity_worker=subprocess.Popen([str((a.binary_dir/'identity-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.identity else None
        manager_report_worker=subprocess.Popen([str((a.binary_dir/'manager-report-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.manager_report else None
        manager_window_worker=subprocess.Popen([str((a.binary_dir/'manager-window-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.manager_window else None
        recent_worker=subprocess.Popen([str((a.binary_dir/'recent-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.recent else None
        feedback_worker=subprocess.Popen([str((a.binary_dir/'feedback-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.feedback else None
        magnitude_worker=subprocess.Popen([str((a.binary_dir/'magnitude-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.magnitude or a.magnitude_flow else None
        power_assembly_worker=subprocess.Popen([str((a.binary_dir/'power-assembly-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.power_assembly else None
        analog_zero_worker=subprocess.Popen([str((a.binary_dir/'analog-zero-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.analog_zero else None
        signal_clean_worker=subprocess.Popen([str((a.binary_dir/'signal-clean-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.signal_clean else None
        pre_solver_worker=subprocess.Popen([str((a.binary_dir/'pre-solver-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.pre_solver else None
        tilt_flow_worker=subprocess.Popen([str((a.binary_dir/'tilt-flow-check').resolve()),'--models',str(model_path),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.tilt_flow else None
        feature_flow_worker=subprocess.Popen([str((a.binary_dir/'feature-flow-check').resolve()),'--models',str(model_path),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.feature_flow or a.ink_flow or a.position_flow or a.beacon_flow or a.analog_pressure or a.pressure_flow else None
        ink_support_worker=subprocess.Popen([str((a.binary_dir/'ink-support-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.ink_support else None
        manager_flow_worker=subprocess.Popen([str((a.binary_dir/'manager-flow-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.manager_flow else None
        parser_cache=None
        def ask(child,query):
            if a.process_runtime:
                import process_runtime_bridge
                process_runtime_bridge.observe(child,query)
            if a.post_runtime:
                import post_runtime_bridge
                post_runtime_bridge.observe(child,query)
            child.stdin.write(json.dumps(query)+'\n');child.stdin.flush()
            line=child.stdout.readline()
            if not line:raise ValueError('Rust stage exited before response')
            return json.loads(line)
        def stage(query):
            counts[query['op']]+=1
            reply=ask(pressure if query['op'] in ('adjust','second','index','combine','entry') else signal,query)
            if 'error' in reply:raise ValueError('Rust rejected '+query['op'])
            return reply['ok']
        class RustModel:
            def __init__(self,address):self.address=address
            def evaluate_bits(self,features,*,observer=None):
                if observer is not None:raise ValueError('Rust bridge does not expose model instruction trace')
                counts['model']+=1
                return ask(model,dict(model=str(self.address),features=features))
        class RustRuntime(FixtureRuntime):
            def __init__(self,path):
                super().__init__(path)
                self.programs={address:RustModel(address) for address in self.programs}
        def peak(real,imag,start,end):return tuple(stage(dict(op='peak',real=real,imag=imag,start=start,end=end)))
        def power(real,imag,center,roi,coefficients):return tuple(map(tuple,stage(dict(op='power',real=real,imag=imag,center=center,roi=roi,coefficients=coefficients))))
        def snr(raw,source):
            def window(axis,i):
                at=(0x300 if axis==0 else 0)+48*i
                return dict(real=struct.unpack_from('<9h',raw,at+8),imag=struct.unpack_from('<9h',raw,at+26),center=struct.unpack_from('<b',raw,at+46)[0])
            values=stage(dict(op='snr',windows=[[window(axis,i) for i in range(16)] for axis in range(2)],selectors=[list(raw[0xd8c+i*2:0xd8e+i*2]) for i in range(2)],maximum=list(source[16:18]),mode=source[8],secondary=bool(source[9]),kind=struct.unpack_from('<I',source,12)[0]))
            return struct.pack('<9I',*values)
        filter_flow_worker=subprocess.Popen([str((a.binary_dir/'filter-flow-check').resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) if a.filter_flow or a.smoothing_flow or a.report_pipeline else None
        replacements=[(pen_dft_peak.find_peak,peak),(pen_dft_window.power_window,power),(pen_snr.run_snr,snr)]
        if a.pressure:
            def adjust(value,profile,coefficients):
                mode,*c=struct.unpack('<I4h',profile)
                inverse=[[struct.unpack('<I',struct.pack('<f',x))[0] for x in row] for row in coefficients]
                return stage(dict(op='adjust',pressure=value,mode=mode,coefficients=c,inverse=inverse))
            def second(peak,first,last,mask,powers):
                return tuple(stage(dict(op='second',peak=peak,first=first,last=last,mask=mask,powers=powers)))
            def index(peak,second,powers,table):
                rows=[dict(peak=table[i],second=table[i+10],start=table[i+20],mode=table[i+110],coefficients=struct.unpack_from('<4h',table,30+8*i)) for i in range(10)]
                return stage(dict(op='index',peak=peak,second=second,powers=powers,table=rows))
            def combine(result,source,squared_threshold):
                value,contact=stage(dict(op='combine',initial=struct.unpack_from('<H',result)[0],values=struct.unpack_from('<6i',source,0x2a0),bits=list(source[0x2c0:0x2c6]),special=bool(source[0x316]),enabled=bool(source[0x318]),category=struct.unpack_from('<i',source,0x2e8)[0],threshold=struct.unpack('<Q',struct.pack('<d',squared_threshold))[0]))
                struct.pack_into('<H',result,0,value);struct.pack_into('<I',result,4,contact)
            replacements.extend([(pen_pressure_curve.adjust_pressure,adjust),(pen_pressure_index.second_bin,second),(pen_pressure_index.pressure_index,index),(pen_pressure_combine.combine_pressure,combine)])
        if a.entry:
            class RustEntry:
                def __init__(self,data):self.data=bytearray(data)
                def action(self,action):
                    state,result=stage(dict(op='entry',data=list(self.data),actions=[action]))[0]
                    self.data=bytearray(state)
                    return result
                def add(self,pressure,cycle):self.action(['add',pressure,cycle])
                def output(self,cycle):return tuple(self.action(['output',cycle]))
                def reset(self):self.action(['reset'])
                def remove_old(self,cycle):self.action(['remove',cycle])
            replacements.append((pen_pressure_entry.PressureEntryHistory,RustEntry))
        if speed is not None:
            def bits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
            def float_from_bits(x):return struct.unpack('<f',struct.pack('<I',x))[0]
            class RustSpeed:
                def __init__(self,data,history,speeds,times,features,profile):
                    self.data=bytearray(data);self.history=list(history);self.speeds=list(speeds);self.times=list(times);self.features=list(features);self.profile=profile
                def update(self,source):
                    counts['speed']+=1
                    profile={k:([bits(v) for v in x] if k=='weights' else x if k.endswith('_count') else bits(x)) for k,x in self.profile.items()}
                    query=dict(profile=profile,data=list(self.data),history=[[h[0],h[1],bits(h[2]),bits(h[3]),h[4]] for h in self.history],speeds=[bits(x) for x in self.speeds],times=[bits(x) for x in self.times],features=[[bits(x) for x in row] for row in self.features],sources=[list(source)])
                    reply=ask(speed,query)
                    if 'error' in reply:raise ValueError('Rust speed rejected: '+str(reply))
                    state=reply['ok'][0];self.data=bytearray(state['data']);self.history=[(h[0],h[1],float_from_bits(h[2]),float_from_bits(h[3]),h[4]) for h in state['history']];self.speeds=[float_from_bits(x) for x in state['speeds']];self.times=[float_from_bits(x) for x in state['times']];self.features=[tuple(float_from_bits(x) for x in row) for row in state['features']]
                    return bytes(state['result'])
            replacements.append((pen_speed.SpeedEstimator,RustSpeed))
        if reports_worker is not None:
            def report_action(state,objects,action):
                counts['reports_'+action[0]]+=1
                query=dict(state=[state.current,state.target,state.step,state.awaiting,state.recovery],reports=[[r.pressure,r.flags,r.category,list(r.xy),r.window] for r in objects],actions=[action])
                reply=ask(reports_worker,query)
                if 'error' in reply:raise ValueError('Rust report action rejected: '+str(reply))
                answer=reply['ok'][0]
                state.current,state.target,state.step,state.awaiting,state.recovery=answer['state']
                for obj,row in zip(objects,answer['reports']):obj.pressure,obj.flags=row[:2]
                return answer['result']
            def report_objects(items):
                objects=[];indices={}
                for item in items:
                    if id(item) not in indices:indices[id(item)]=len(objects);objects.append(item)
                return objects,indices
            class RustInterpolation:
                def __init__(self,current=0,target=0,step=0,awaiting=0,recovery=0):self.current=current;self.target=target;self.step=step;self.awaiting=awaiting;self.recovery=recovery
                def sample(self,report,*,threshold,force=False):report_action(self,[report],['sample',0,threshold,force])
                def update(self,report,history,*,prior_category,missing_count,threshold):
                    objects,indices=report_objects([report,*history]);report_action(self,objects,['update',indices[id(report)],[indices[id(r)] for r in history],prior_category,missing_count,threshold])
            def exit_pressure(state,history,*,missing_count,bounds):
                objects,indices=report_objects(history)
                pending,actions,count=report_action(state,objects,['exit',[indices[id(r)] for r in history],missing_count,list(bounds)])
                return [objects[i] for i in pending],[('emit' if emit else 'free',objects[i]) for emit,i in actions],count
            replacements.extend([(pen_pressure_interpolation.PressureInterpolation,RustInterpolation),(pen_pressure_exit.exit_pressure,exit_pressure)])
        if sections is not None:
            class RustSections:
                def __init__(self,parser,info,antennas):
                    self.parser=bytearray(parser);self.info=bytearray(info);self.antennas=antennas;self.protocol_update=None
                def action(self,action):
                    nonlocal parser_cache
                    counts['sections_'+action[0]]+=1
                    query=dict(antennas=self.antennas,actions=[action])
                    if parser_cache is None:query.update(fill=[0,0],parser=list(self.parser),info=list(self.info))
                    else:
                        edits=[]
                        for which,(before,after) in enumerate(zip(parser_cache,(self.parser,self.info))):
                            for offset in range(0,len(before),4096):
                                old=before[offset:offset+4096];new=after[offset:offset+4096]
                                if old!=new:edits.extend([which,offset+j,v] for j,(u,v) in enumerate(zip(old,new)) if u!=v)
                        query.update(resume=True,edits=edits)
                    reply=ask(sections,query)
                    if 'error' in reply:raise ValueError('Rust sections rejected: '+str(reply))
                    state=reply['ok'][0]
                    for key in ('parser','info'):
                        target=getattr(self,key)
                        for offset,v in state[key]:target[offset]=v
                    self.protocol_update=state['protocol'];parser_cache=(bytes(self.parser),bytes(self.info))
                    if 'error' in state['result']:raise ValueError('Rust section action rejected: '+action[0])
                    return state['result']['ok']
                def process(self,payload,region=0):return self.action(['process',list(payload),region])
                def ready(self,masks):return self.action(['ready',list(masks)])
            replacements.append((pen_parser_sections.PenSections,RustSections))
        if position_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import position_bridge
            replacements.extend(position_bridge.replacements(ask,position_worker,counts))
        if kalman_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import kalman_bridge
            replacements.extend(kalman_bridge.replacements(ask,kalman_worker,counts))
        if correction_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import correction_bridge
            replacements.extend(correction_bridge.replacements(ask,correction_worker,counts))
        if geometry_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import geometry_bridge
            replacements.extend(geometry_bridge.replacements(ask,geometry_worker,counts))
        if angle_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import angle_bridge
            replacements.extend(angle_bridge.replacements(ask,angle_worker,pressure,counts))
        if transition_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import transition_bridge
            replacements.extend(transition_bridge.replacements(ask,transition_worker,counts))
        if track_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import track_bridge
            replacements.extend(track_bridge.replacements(ask,track_worker,counts))
        if outbound_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import outbound_bridge
            replacements.extend(outbound_bridge.replacements(ask,outbound_worker,counts))
        if border_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import border_bridge
            replacements.extend(border_bridge.replacements(ask,border_worker,counts))
        if scheduling_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import scheduling_bridge
            replacements.extend(scheduling_bridge.replacements(ask,scheduling_worker,counts))
        if support_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import support_bridge
            replacements.extend(support_bridge.replacements(ask,support_worker,counts))
        if a.report_pipeline:
            import report_pipeline_bridge
            pipeline_replacements=report_pipeline_bridge.replacements(ask,filter_flow_worker,counts,a.output.with_suffix('.pipeline-cases.jsonl'))
            if a.post_runtime:
                import post_runtime_bridge,reference_pen_outer_post_hook
                before,after=pipeline_replacements[0]
                reference_pen_outer_post_hook.make_outer_post=after
                wrapped=post_runtime_bridge.replacements(ask,filter_flow_worker,counts,a.output.with_suffix('.post-cases.jsonl'))[0][1]
                reference_pen_outer_post_hook.make_outer_post=before
                pipeline_replacements[0]=(before,wrapped)
            replacements.extend(pipeline_replacements)
        if a.smoothing_flow:
            import smoothing_flow_bridge
            replacements.extend(smoothing_flow_bridge.replacements(ask,filter_flow_worker,counts,a.output.with_suffix('.smoothing-cases.jsonl')))
        if a.filter_flow:
            import filter_flow_bridge
            replacements.extend(filter_flow_bridge.replacements(ask,filter_flow_worker,counts,a.output.with_suffix('.filter-cases.jsonl')))
        if a.track_flow:
            import track_flow_bridge
            replacements.extend(track_flow_bridge.replacements(ask,track_input_worker,counts,a.output.with_suffix('.track-cases.jsonl')))
        if track_input_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import track_input_bridge
            replacements.extend(track_input_bridge.replacements(ask,track_input_worker,counts))
        if zero_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import zero_bridge
            replacements.extend(zero_bridge.replacements(ask,zero_worker,counts))
        if tip_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import tip_bridge
            replacements.extend(tip_bridge.replacements(ask,tip_worker,counts))
        if features_worker is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import features_bridge
            replacements.extend(features_bridge.replacements(ask,features_worker,counts))
        if centroid_worker is not None:
            import centroid_bridge
            replacements.extend(centroid_bridge.replacements(ask,centroid_worker,counts))
        if hover_worker is not None:
            import hover_bridge
            replacements.extend(hover_bridge.replacements(ask,hover_worker,counts))
        if selection_worker is not None:
            import selection_bridge
            replacements.extend(selection_bridge.replacements(ask,selection_worker,counts))
        if transfer_worker is not None:
            import transfer_bridge
            replacements.extend(transfer_bridge.replacements(ask,transfer_worker,counts))
        if process_worker is not None:
            import process_bridge
            replacements.extend(process_bridge.replacements(ask,process_worker,counts))
        if digital_worker is not None:
            import digital_bridge
            replacements.extend(digital_bridge.replacements(ask,digital_worker,counts))
        if legacy_worker is not None:
            import legacy_bridge
            replacements.extend(legacy_bridge.replacements(ask,legacy_worker,counts))
        if stage_io_worker is not None:
            import stage_io_bridge
            replacements.extend(stage_io_bridge.replacements(ask,stage_io_worker,counts))
        if blackprint_worker is not None:
            import blackprint_bridge
            replacements.extend(blackprint_bridge.replacements(ask,blackprint_worker,counts))
        if retained_worker is not None:
            import retained_bridge
            replacements.extend(retained_bridge.replacements(ask,retained_worker,counts))
        if identity_worker is not None:
            import identity_bridge
            replacements.extend(identity_bridge.replacements(ask,identity_worker,counts))
        if manager_report_worker is not None:
            import manager_report_bridge
            replacements.extend(manager_report_bridge.replacements(ask,manager_report_worker,counts))
        if manager_window_worker is not None:
            import manager_window_bridge
            import reference_pen_manager_prepare_hook
            original_prepare=reference_pen_manager_prepare_hook.run_manager_prepare
            previous_prepare=next((new for old,new in reversed(replacements) if old is original_prepare),None)
            replacements=[(old,new) for old,new in replacements if old is not original_prepare]
            replacements.extend(manager_window_bridge.replacements(ask,manager_window_worker,counts,previous_prepare))
        if ink_support_worker is not None:
            import ink_support_bridge
            replacements.extend(ink_support_bridge.replacements(ask,ink_support_worker,counts))
        if feature_flow_worker is not None:
            import feature_flow_bridge
            replacements.extend(feature_flow_bridge.replacements(ask,feature_flow_worker,counts,a.output.with_suffix('.feature-cases.jsonl'),a.ink_flow,a.position_flow,a.beacon_flow,a.analog_pressure,a.pressure_flow))
        if tilt_flow_worker is not None:
            import tilt_flow_bridge
            replacements.extend(tilt_flow_bridge.replacements(ask,tilt_flow_worker,counts,a.output.with_suffix('.tilt-cases.jsonl')))
        if pre_solver_worker is not None:
            import pre_solver_bridge
            replacements.extend(pre_solver_bridge.replacements(ask,pre_solver_worker,counts))
        if signal_clean_worker is not None:
            import signal_clean_bridge
            replacements.extend(signal_clean_bridge.replacements(ask,signal_clean_worker,counts))
        if analog_zero_worker is not None:
            import analog_zero_bridge
            replacements.extend(analog_zero_bridge.replacements(ask,analog_zero_worker,counts))
        if power_assembly_worker is not None:
            import power_assembly_bridge
            replacements.extend(power_assembly_bridge.replacements(ask,power_assembly_worker,counts))
        if a.magnitude_flow:
            import magnitude_flow_bridge
            replacements.extend(magnitude_flow_bridge.replacements(ask,magnitude_worker,counts,a.output.with_suffix('.magnitude-cases.jsonl')))
        elif magnitude_worker is not None:
            import magnitude_bridge
            replacements.extend(magnitude_bridge.replacements(ask,magnitude_worker,counts))
        if feedback_worker is not None:
            import feedback_bridge
            replacements.extend(feedback_bridge.replacements(ask,feedback_worker,counts))
        if recent_worker is not None:
            import recent_bridge
            replacements.extend(recent_bridge.replacements(ask,recent_worker,counts))
        if a.process_runtime:
            import process_runtime_bridge
            replacements.extend(process_runtime_bridge.replacements(ask,feature_flow_worker,counts,a.output.with_suffix('.process-cases.jsonl')))
        if a.manager_flow:
            import manager_flow_bridge
            replacements.extend(manager_flow_bridge.replacements(ask,manager_flow_worker,counts,a.output.with_suffix('.manager-cases.jsonl')))
        for module in list(sys.modules.values()):
            if module is None:continue
            for name,value in list(vars(module).items()):
                for before,after in replacements:
                    if value is before:setattr(module,name,after)
        replay_pen_data.FixtureRuntime=RustRuntime
        try:
            result=replay_pen_data.replay(a.fixture,a.descriptor,a.capture,a.limit)
            with a.output.open('x') as f:json.dump(result,f)
            a.output.with_suffix('.rust-counts.json').write_text(json.dumps(counts,indent=2)+'\n')
            print(json.dumps(dict(summary=result['summary'],failure=result['failure'],rust_calls=counts)))
            if result['failure']:raise SystemExit(1)
        finally:
            for child in (model,signal,pressure,speed,sections,reports_worker,position_worker,kalman_worker,correction_worker,geometry_worker,angle_worker,transition_worker,track_worker,outbound_worker,border_worker,scheduling_worker,support_worker,track_input_worker,zero_worker,tip_worker,features_worker,centroid_worker,hover_worker,selection_worker,transfer_worker,process_worker,digital_worker,legacy_worker,stage_io_worker,blackprint_worker,retained_worker,identity_worker,manager_report_worker,manager_window_worker,recent_worker,feedback_worker,magnitude_worker,power_assembly_worker,analog_zero_worker,signal_clean_worker,pre_solver_worker,tilt_flow_worker,feature_flow_worker,ink_support_worker,filter_flow_worker,manager_flow_worker):
                if child is None:continue
                child.stdin.close()
                try:code=child.wait(timeout=10)
                except subprocess.TimeoutExpired:child.kill();child.wait();raise
                child.stdout.close()
                if code:raise RuntimeError(f'Rust stage exited {code}')
if __name__=='__main__':main()
