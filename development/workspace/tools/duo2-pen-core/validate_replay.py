"""Compare Rust-in-Python stage substitution against all seven pinned replays.

The output contains private recording data. No live device access is performed.
"""
import argparse
import hashlib
import shutil
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

CASES = [('speed-pause','20261103'),('geometry-tilt','20261103'),
         ('multiedge','20261030'),('mixed-power','20261030'),
         ('slow-fast','20261030'),('perimeter','20261027'),
         ('tip-geometry','20261103')]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path,help='private fixture and reference directory')
    p.add_argument('captures',type=Path)
    p.add_argument('binary_dir',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--pressure',action='store_true')
    p.add_argument('--speed',action='store_true')
    p.add_argument('--entry',action='store_true')
    p.add_argument('--sections',action='store_true')
    p.add_argument('--reports',action='store_true')
    p.add_argument('--position',action='store_true')
    p.add_argument('--kalman',action='store_true')
    p.add_argument('--correction',action='store_true')
    p.add_argument('--geometry',action='store_true')
    p.add_argument('--angles',action='store_true')
    p.add_argument('--jobs',type=int,choices=range(1,5),default=1)
    p.add_argument('--transitions',action='store_true')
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
    a.output.mkdir(exist_ok=False)
    # Freeze each replay batch so ongoing implementation cannot mix versions.
    snapshot=a.output/'implementation'
    snapshot.mkdir()
    scripts=snapshot/'scripts';scripts.mkdir()
    binaries=snapshot/'binaries';binaries.mkdir()
    source=Path(__file__).resolve().parent
    for path in source.glob('*bridge.py'):shutil.copy2(path,scripts/path.name)
    shutil.copy2(__file__,snapshot/'validate_replay.py')
    for path in [a.binary_dir/'duo2-pen-core',*a.binary_dir.glob('*-check')]:
        if path.is_file():shutil.copy2(path,binaries/path.name)
    shutil.copytree(source/'src',snapshot/'rust-src')
    for name in ('Cargo.toml','Cargo.lock'):shutil.copy2(source/name,snapshot/name)
    manifest={str(path.relative_to(snapshot)):hashlib.sha256(path.read_bytes()).hexdigest() for path in snapshot.rglob('*') if path.is_file()}
    (snapshot/'sha256.json').write_text(json.dumps(manifest,indent=2)+'\n')
    a.binary_dir=binaries
    rows=[]
    def check(case):
        name,date=case
        target=a.output/(name+'.json')
        cmd=[sys.executable,'-I','-S',str(scripts/'replay_bridge.py'),
             str(a.work/'duo2-pen-data-replay-20261109-01.pyz'),
             str(a.work/f'pen-{name}-data-fixture-20261109-01.zip'),
             str(a.captures/'android-d6-report-descriptor.bin'),
             str(a.captures/f'duo2-stock-pen-{name}-{date}-01.jsonl'),
             str(a.binary_dir),str(target)]
        if a.pressure:cmd.append('--pressure')
        if a.speed:cmd.append('--speed')
        if a.entry:cmd.append('--entry')
        if a.sections:cmd.append('--sections')
        if a.reports:cmd.append('--reports')
        if a.position:cmd.append('--position')
        if a.kalman:cmd.append('--kalman')
        if a.correction:cmd.append('--correction')
        if a.geometry:cmd.append('--geometry')
        if a.angles:cmd.append('--angles')
        if a.transitions:cmd.append('--transitions')
        if a.tracking:cmd.append('--tracking')
        if a.outbound:cmd.append('--outbound')
        if a.border:cmd.append('--border')
        if a.scheduling:cmd.append('--scheduling')
        if a.support:cmd.append('--support')
        if a.track_input:cmd.append('--track-input')
        if a.zero_force:cmd.append('--zero-force')
        if a.tip:cmd.append('--tip')
        if a.features:cmd.append('--features')
        if a.centroid:cmd.append('--centroid')
        if a.hover:cmd.append('--hover')
        if a.selection:cmd.append('--selection')
        if a.transfer:cmd.append('--transfer')
        if a.process:cmd.append('--process')
        if a.digital:cmd.append('--digital')
        if a.legacy:cmd.append('--legacy')
        if a.stage_io:cmd.append('--stage-io')
        if a.blackprint:cmd.append('--blackprint')
        if a.retained:cmd.append('--retained')
        if a.identity:cmd.append('--identity')
        if a.manager_report:cmd.append('--manager-report')
        if a.manager_window:cmd.append('--manager-window')
        if a.recent:cmd.append('--recent')
        if a.feedback:cmd.append('--feedback')
        if a.magnitude:cmd.append('--magnitude')
        if a.magnitude_flow:cmd.append('--magnitude-flow')
        if a.power_assembly:cmd.append('--power-assembly')
        if a.analog_zero:cmd.append('--analog-zero')
        if a.signal_clean:cmd.append('--signal-clean')
        if a.pre_solver:cmd.append('--pre-solver')
        if a.tilt_flow:cmd.append('--tilt-flow')
        if a.feature_flow:cmd.append('--feature-flow')
        if a.ink_support:cmd.append('--ink-support')
        if a.ink_flow:cmd.append('--ink-flow')
        if a.position_flow:cmd.append('--position-flow')
        if a.beacon_flow:cmd.append('--beacon-flow')
        if a.analog_pressure:cmd.append('--analog-pressure')
        if a.pressure_flow:cmd.append('--pressure-flow')
        if a.track_flow:cmd.append('--track-flow')
        if a.filter_flow:cmd.append('--filter-flow')
        if a.smoothing_flow:cmd.append('--smoothing-flow')
        if a.report_pipeline:cmd.append('--report-pipeline')
        if a.post_runtime:cmd.append('--post-runtime')
        if a.process_runtime:cmd.append('--process-runtime')
        if a.manager_flow:cmd.append('--manager-flow')
        with (a.output/(name+'.log')).open('w') as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
        actual=json.loads(target.read_text())
        expected=json.loads((a.work/f'pen-{name}-standalone-20261109-01.json').read_text())
        if actual != expected:raise ValueError(f'whole-result mismatch: {name}')
        row=dict(name=name,exact_equal=True,rust_calls=json.loads(target.with_suffix('.rust-counts.json').read_text()))
        required=[]
        if a.hover:required.append("hover_update")
        if a.centroid:required.extend(["centroid_active","centroid_hover","centroid_convert","centroid_angles","centroid_region"])
        if a.features:required.extend(['features_model','features_tip'])
        if a.zero_force:required.extend(['zero_prepare','zero_update'])
        if a.track_input:required.extend(['track_input_prepare','track_input_finish'])
        if a.support:required.append('support_suspension')
        if a.scheduling:required.append('scheduling_push')
        if a.border:required.append('border_update')
        if a.outbound:required.append('outbound_update')
        if a.tracking:required.append('track_update')
        if a.transitions and not a.scheduling:required.extend(['transition_triangle','transition_retained'])
        if a.position:required.extend(['position_iir','position_selector','position_blend'])
        if a.kalman:required.append('position_kalman')
        if a.correction:required.extend(['correction_offset','correction_jitter'])
        if a.geometry:required.append('geometry_combine')
        if a.angles:
            required.extend(['angles_smooth','pressure_smooth'])
            if not a.scheduling:required.extend(['angles_interpolate','report_mode'])
        if any(row['rust_calls'].get(key,0)==0 for key in required):raise ValueError(f'missing Rust stage coverage: {name}')
        return row
    with ThreadPoolExecutor(max_workers=a.jobs) as executor:
        for row in executor.map(check,CASES):
            rows.append(row)
            (a.output/'verification.json').write_text(json.dumps(rows,indent=2)+'\n')
            print(json.dumps(row),flush=True)
    aggregate=[]
    for enabled,keys in [
        (a.selection,['selection_area','selection_edge','selection_amplitude','selection_samples','selection_refresh']),
        (a.transfer,['transfer_create','transfer_store']),
        (a.process,['process_initialize','process_height','process_magnitudes','process_reset']),
        (a.digital,['digital_post']),
        (a.legacy,['legacy_update']),
        (a.stage_io,['stage_io_beacon_prepare','stage_io_beacon_handle','stage_io_beacon_copy','stage_io_pressure_prepare','stage_io_pressure_handle','stage_io_puc']),
        (a.blackprint,['blackprint_update']),
        (a.retained,['retained_history','retained_alternate']),
        (a.identity,['identity_cycle','identity_finalize']),
        (a.manager_report,['manager_report_update']),
        (a.manager_window,['manager_window_prepare']),
        (a.recent,['recent_update']),
        (a.feedback,['feedback_eligible','feedback_payload','feedback_store']),
        (a.magnitude and not a.magnitude_flow,['magnitude_threshold','magnitude_search_free','magnitude_process_free']),
        (a.magnitude_flow,['magnitude_flow']),
        (a.power_assembly,['power_common']),
        (a.analog_zero,['analog_zero_flow']),
        (a.signal_clean,['clean_flow']),
        (a.pre_solver,['pre_solver_prels','pre_solver_ring']),
        (a.tilt_flow,['tilt_flow']),
        (a.feature_flow,['feature_flow_edge','feature_flow_whole','feature_flow_xgboost']),
        (a.ink_support,['ink_border','ink_crop','ink_ring']),
        (a.ink_flow,['feature_flow_ink'])]:
        if enabled:aggregate.extend(keys)
    missing=[key for key in aggregate if not any(row['rust_calls'].get(key,0) for row in rows)]
    if missing:raise ValueError('missing corpus coverage: '+', '.join(missing))
    if a.tip and sum(r['rust_calls'].get('tip_tip',0) for r in rows)==0:
        raise ValueError('missing native tip corpus coverage')
    if a.geometry and any(sum(r['rust_calls'].get(k,0) for r in rows)==0 for k in ('geometry_mapping','geometry_edge')):
        raise ValueError('missing edge-geometry corpus coverage')
    if a.angles and not a.scheduling and sum(r['rust_calls'].get('report_interpolate',0) for r in rows)==0:
        raise ValueError('missing report interpolation corpus coverage')
if __name__=='__main__':main()
