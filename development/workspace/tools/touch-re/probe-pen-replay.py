#!/usr/bin/env python3
"""Bounded stock pen parser replay with explicit synthetic manager state.

Only the observed single auxiliary-section pen reports are supported. Other
report families are counted and skipped, not considered replayed. No Android
lifecycle, feedback delivery or live calibration equivalence is claimed.
"""
import argparse
import base64
from datetime import datetime
from collections import Counter, deque
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
from unicorn import arm64_const as arm
from unicorn import UC_HOOK_BLOCK, UC_HOOK_CODE

from hid_bundles import report_layout, split_bundle
from stock_runtime import SHA256
from stock_acosf import StockAcosf, LIBM_SHA256

spec = importlib.util.spec_from_file_location('pen_init', Path(__file__).with_name('probe-pen-init.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('library')
    ap.add_argument('descriptor', type=Path)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--limit', type=int, default=100)
    ap.add_argument('--heap-mib', type=int, choices=(32, 64), default=32,
                    help='Bounded retained-allocation arena capacity; free remains a no-op')
    ap.add_argument('--process', action='store_true')
    ap.add_argument('--audit-edge-samples', action='store_true',
                    help='Read-only comparison of independent sample indices against stock loads')
    ap.add_argument('--diagnostic-voltage-warm-start', action='store_true',
                    help='Experimental warm accumulator inferred from the saved pen voltage')
    ap.add_argument('--voltage-state-snapshot', type=Path,
                    help='Restore captured partial voltage state after matching pen identity')
    ap.add_argument('--include-pen-control', action='store_true',
                    help='Also pass recorded 0x07 control reports through the stock parser')
    ap.add_argument('--include-pen-recontact-control', action='store_true',
                    help='Also pass recorded 0x39 control envelopes; requires --include-pen-control')
    ap.add_argument('--tracking-feedback', action='store_true',
                    help='Execute the stock host-loop tracking update after each reporting window')
    ap.add_argument('--recent-pens-snapshot', type=Path,
                    help='Explicit private snapshot seed; not proof of capture-time state')
    ap.add_argument('--position-state-snapshot', type=Path,
                    help='Explicit partial pre-capture position state experiment')
    ap.add_argument('--position-state-group', choices=('all', 'parameters', 'history', 'positions', 'entry', 'estimator', 'edge_features', 'ring_history', 'warm_history'),
                    default='all')
    reference_options = ap.add_mutually_exclusive_group()
    for stage in ('stats_counters', 'manager_stats', 'feedback_data', 'manager_feedback', 'manager_persistence', 'manager_flow', 'manager_report', 'manager_prepare', 'manager_identity', 'manager_output', 'recent_history', 'amplitude_criteria', 'analog_pressure', 'analog_zero_calculators', 'analog_zero_features', 'analog_zero_flow', 'analog_zero_signals', 'ant_convert', 'beacon_flow', 'beacon_transfer', 'border_com', 'border_history', 'centroid_tilt', 'clean_flow', 'edge_feature_flow', 'feature_flow', 'highfreq_hover', 'hover_com', 'ink_flow', 'ls_transfer', 'mag_blocked', 'mag_compensation', 'mag_flow', 'mag_free', 'mag_helpers', 'model_presence', 'near_model_presence', 'phase_criteria', 'position_flow', 'predict_dispatch', 'prels', 'pressure_flow', 'pressure_index', 'process_flow', 'puc', 'ring_centroid', 'ring_centroids_flow', 'ring_distance', 'seam_com', 'signal_clean', 'signal_trend', 'stitched_crop', 'tilt_flow', 'xgboost_flow', 'manager_tracking', 'common_position', 'beacon_helpers', 'pressure_helpers', 'blackprint', 'pressure_combine', 'snr', 'process_helpers', 'process_init', 'legacy_input', 'outer_post', 'process_reset', 'legacy_flow', 'report_manager', 'speed', 'track', 'border_flow', 'zero_force', 'hasta', 'digital_post', 'track_input', 'zero_input', 'post_resets', 'smoothing_reset', 'pen_composed'):
        reference_options.add_argument('--reference-' + stage.replace('_', '-'), action='store_true',
                        help='Replace owned ' + stage.replace('_', ' ') + '; native initialization/runtime and private configuration remain')
    reference_options.add_argument('--reference-smoothing-suspension', action='store_true',
                    help='Replace full smoothing and suspension loops; native output manager remains')
    reference_options.add_argument('--reference-pen-parser', action='store_true',
                    help='Replace complete bounded pen payload parsing and ready-window delivery')
    reference_options.add_argument('--reference-pen-pipeline', action='store_true',
                    help='Compose owned parser/core/scalar stages; native orchestration remains')
    reference_options.add_argument('--reference-pen-core', action='store_true',
                    help='Compose reconstructed pen stages; still requires stock parser/orchestration and private model data')
    reference_options.add_argument('--reference-interpolation-flow', action='store_true',
                    help='Replace complete retained interpolation flow, pending reports and resets')
    reference_options.add_argument('--reference-interpolation-stages', action='store_true',
                    help='Compose triangle, pressure/history, pressure exit, angle and retained-correction stages')
    reference_options.add_argument('--reference-triangle-state', action='store_true',
                    help='Replace triangle method selection, history, statistics and position correction')
    reference_options.add_argument('--reference-interpolation-correction', action='store_true',
                    help='Replace retained interpolation correction transitions and movement limiting')
    reference_options.add_argument('--reference-near-border-models', action='store_true',
                    help='Use independent inference executor with private vendor-derived near-border models')
    reference_options.add_argument('--reference-position-models', action='store_true',
                    help='Use independent executor for 18 private vendor-derived position/border models; delta models remain stock')
    reference_options.add_argument('--reference-predictor-models', action='store_true',
                    help='Use independent executor for all 24 private vendor-derived Zeta model programs')
    reference_options.add_argument('--reference-signal-pipeline', action='store_true',
                    help='Compose DFT helpers, both edge bounds, sampling and edge arithmetic')
    reference_options.add_argument('--reference-power-signal-pipeline', action='store_true',
                                   help='Replace signal/edge pipeline with complete bounded power assembly')
    reference_options.add_argument('--reference-power-assembly', action='store_true',
                                   help='Replace bounded tip/ring power assembly, including window construction')
    reference_options.add_argument('--reference-dft-window', action='store_true',
                    help='Replace ordinary nine-bin DFT power-window construction')
    reference_options.add_argument('--reference-dft-peak', action='store_true',
                    help='Replace complex DFT peak selection')
    reference_options.add_argument('--reference-edge-pre-bounds', action='store_true',
                    help='Replace pre-gate physical-region boundary resolution')
    reference_options.add_argument('--reference-edge-bounds', action='store_true',
                    help='Replace post-gate physical-region boundary resolution')
    reference_options.add_argument('--reference-edge-samples', action='store_true',
                    help='Replace sample selection within resolved signal windows')
    reference_options.add_argument('--reference-edge-sampling-pipeline', action='store_true',
                    help='Compose the four edge stages plus independent sample selection')
    reference_options.add_argument('--reference-antenna-region', action='store_true',
                    help='Replace physical antenna-to-region lookup')
    reference_options.add_argument('--reference-edge-pipeline', action='store_true',
                    help='Compose voltage normalization, edge gate, ratios and conversion')
    reference_options.add_argument('--reference-edge-gate', action='store_true',
                    help='Replace resolved antenna edge-feature refresh gate')
    reference_options.add_argument('--reference-edge-position', action='store_true',
                    help='Replace edge coefficient selection and position conversion')
    reference_options.add_argument('--reference-edge-ratios', action='store_true',
                    help='Replace seventeen selected edge signal ratios')
    reference_options.add_argument('--reference-voltage-normalization', action='store_true',
                    help='Replace voltage-scaled tip/ring signal powers')
    reference_options.add_argument('--reference-coarse-angles', action='store_true',
                    help='Replace bounded coarse tilt and azimuth features')
    reference_options.add_argument('--reference-model-features', action='store_true',
                    help='Replace per-axis tip/ring moments and periodic model features')
    reference_options.add_argument('--reference-boundary-crop', action='store_true',
                    help='Replace physical-boundary intersection/drop decisions')
    reference_options.add_argument('--reference-cross-features', action='store_true',
                    help='Replace antisymmetric tip/ring cross features')
    reference_options.add_argument('--reference-tip-normalizer', action='store_true',
                    help='Replace tip-amplitude normalizer and per-identity history')
    reference_options.add_argument('--reference-near-edge', action='store_true',
                    help='Replace near-edge model/border selection')
    reference_options.add_argument('--reference-model-area', action='store_true',
                    help='Replace interior/near-edge/edge estimator classification')
    reference_options.add_argument('--reference-ring-features', action='store_true',
                    help='Replace ring-amplitude normalization before learned prediction')
    reference_options.add_argument('--reference-combine', action='store_true',
                    help='Replace coarse/fine combination and its border classification calls')
    reference_options.add_argument('--reference-border', action='store_true',
                    help='Replace antenna-border classification including stitched-region lookup')
    reference_options.add_argument('--reference-ring-history', action='store_true',
                    help='Replace nine ring-signal history/recovery methods')
    reference_options.add_argument('--reference-active-centroids', action='store_true',
                    help='Replace the active three/five-sample centroid stage')
    reference_options.add_argument('--reference-centroid', action='store_true',
                    help='Replace only the five-sample tail centroid leaf')
    reference_options.add_argument('--reference-tip-offset', action='store_true',
                    help='Replace the earlier polynomial tip-offset stage and its angle helpers')
    reference_options.add_argument('--reference-position-alpha', action='store_true',
                    help='Explicitly replace only the adaptive-alpha stage with independent code')
    reference_options.add_argument('--reference-position-iir', action='store_true',
                    help='Explicitly replace PositionIIR including alpha with independent code')
    reference_options.add_argument('--reference-position-filter', action='store_true',
                    help='Replace RunPositionFilter: IIR, Kalman, selection and blending')
    reference_options.add_argument('--reference-pen-postprocess', action='store_true',
                    help='Replace position filtering, offsets, jitter, angles, interpolation math and mode transitions')
    speed_options = ap.add_mutually_exclusive_group()
    speed_options.add_argument('--speed-history-init', action='store_true', default=True,
                    help='Run original speed-history ELF initializer')
    speed_options.add_argument('--legacy-no-speed-history', action='store_false', dest='speed_history_init',
                               help='Reproduce older incomplete startup state')
    model_options = ap.add_mutually_exclusive_group()
    model_options.add_argument('--project-models', action='store_true', default=True,
                    help='Run stock project metadata/database/model selection initialization')
    model_options.add_argument('--legacy-no-project-models', action='store_false', dest='project_models',
                               help='Reproduce the incomplete older fixture; not a parity baseline')
    ap.add_argument('--trace-process', action='store_true')
    ap.add_argument('--android-libm', type=Path, help='Hash-pinned stock acosf oracle')
    ap.add_argument('--stock-pow', action='store_true',
                    help='Also execute bounded pow from the hash-pinned Android libm')
    ap.add_argument('--stock-trig', action='store_true',
                    help='Audit stock processing with hash-pinned Android double trig')
    ap.add_argument('--panel-offsets', type=float, nargs=2, default=(0.0, 0.0),
                    help='Experimental post-reader offsets; not verified live configuration')
    ap.add_argument('--inspect-smoothing-ns', type=int, nargs=2,
                    help='Record pre-smoothing structures in an inclusive capture-clock range')
    ap.add_argument('--inspect-digital-ns', type=int, nargs=2,
                    help='Read-only entry/return snapshots for bounded digital stages')
    ap.add_argument('--inspect-position-ns', type=int, nargs=2,
                    help='Read-only FindPosition state/output snapshots in an inclusive clock range')
    ap.add_argument('--inspect-filter-ns', type=int, nargs=2,
                    help='Read-only filter entry/return coordinates in an inclusive clock range')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--diagnostic-lift-reset-gap-ms', type=int,
                    help='Experiment only: stock lift reset before first pen report and after input gaps')
    args = ap.parse_args()
    if args.include_pen_recontact_control and not args.include_pen_control:
        ap.error('--include-pen-recontact-control requires --include-pen-control')
    accepted_pen_reports = (0x0b, 0x0d, 0x1a)
    if args.include_pen_control:
        accepted_pen_reports += (0x07,)
    if args.include_pen_recontact_control:
        accepted_pen_reports += (0x39,)
    if args.diagnostic_lift_reset_gap_ms is not None and (
            not args.process or not 100 <= args.diagnostic_lift_reset_gap_ms <= 10000):
        ap.error('diagnostic lift reset needs --process and gap 100..10000 ms')
    if args.stock_trig and (not args.android_libm or any(
            value for key, value in vars(args).items() if key.startswith('reference_'))):
        ap.error('stock trig audit requires Android libm and no independent substitutions')
    if args.inspect_filter_ns and (not args.process or
                                  not 0 <= args.inspect_filter_ns[0] <= args.inspect_filter_ns[1]):
        ap.error('filter inspection requires --process and an ordered nonnegative range')
    if args.stock_pow and (not args.android_libm or args.reference_active_centroids):
        ap.error('stock pow requires Android libm and is not yet wired into reference active centroids')
    # The 160-second perimeter capture contains 41,860 selected reports.
    # Keep an explicit bound while permitting complete replay of that capture.
    if not 1 <= args.limit <= 50000:
        ap.error('limit must be 1..50000')
    if args.output.exists():
        ap.error('output exists')
    if not all(math.isfinite(x) and abs(x) <= 1 for x in args.panel_offsets):
        ap.error('experimental offsets must be finite and within [-1, 1]')
    if args.inspect_smoothing_ns and (not args.process or
                                      not 0 <= args.inspect_smoothing_ns[0] <= args.inspect_smoothing_ns[1]):
        ap.error('smoothing inspection requires --process and an ordered nonnegative range')
    if args.inspect_digital_ns and (not args.process or
                                    not 0 <= args.inspect_digital_ns[0] <= args.inspect_digital_ns[1]):
        ap.error('digital inspection requires --process and an ordered nonnegative range')
    if args.tracking_feedback and not args.process:
        ap.error('tracking feedback requires --process')
    if args.inspect_position_ns and (not args.process or
                                    not 0 <= args.inspect_position_ns[0] <= args.inspect_position_ns[1]):
        ap.error('position inspection requires --process and an ordered nonnegative range')
    recent_pens = None
    if args.recent_pens_snapshot:
        from pen_history_fixture import from_snapshot
        recent_pens = from_snapshot(json.loads(args.recent_pens_snapshot.read_text()), SHA256)
    r, manager, _ = module.initialize(args.library, stats_counters=args.process,
                                      project_models=args.project_models,
                                      speed_history=args.speed_history_init, recent_pens=recent_pens,
                                      heap_capacity_mib=args.heap_mib)
    voltage_seed = None
    voltage_seed_step = None
    captured_voltage_seed = None
    if args.voltage_state_snapshot:
        if args.diagnostic_voltage_warm_start or not args.process or not args.recent_pens_snapshot:
            ap.error('captured voltage requires processing/recent-pen snapshot and excludes inferred voltage')
        from pen_voltage_fixture import install
        snapshot_bytes = args.voltage_state_snapshot.read_bytes()
        snapshot = json.loads(snapshot_bytes)
        if from_snapshot(snapshot, SHA256) != recent_pens:
            ap.error('captured voltage and recent-pen seed must use matching storage')
        with args.capture.open() as stream:
            metadata = json.loads(next(stream))
        if datetime.fromisoformat(snapshot['utc']) > datetime.fromisoformat(metadata['wall_utc'].replace('Z', '+00:00')):
            ap.error('voltage snapshot must predate capture')
        captured_voltage_seed, voltage_seed_step = install(r, manager, snapshot, SHA256)
        captured_voltage_seed['snapshot_sha256'] = hashlib.sha256(snapshot_bytes).hexdigest()
    if args.diagnostic_voltage_warm_start:
        if not args.process or not args.recent_pens_snapshot:
            ap.error('voltage warm-start requires processing and a recent-pen snapshot')
        from diagnostic_voltage_seed import install
        snapshot = json.loads(args.recent_pens_snapshot.read_text())
        with args.capture.open() as stream:
            metadata = json.loads(next(stream))
        if datetime.fromisoformat(snapshot['utc']) > datetime.fromisoformat(metadata['wall_utc'].replace('Z', '+00:00')):
            ap.error('voltage snapshot must predate capture')
        voltage_seed, voltage_seed_step = install(r, snapshot, manager + 0x530 + 0xcb8)
    position_seed = None
    if args.position_state_snapshot:
        from pen_position_fixture import seed_position
        snapshot_bytes = args.position_state_snapshot.read_bytes()
        snapshot = json.loads(snapshot_bytes)
        with args.capture.open() as stream:
            metadata = json.loads(next(stream))
        if datetime.fromisoformat(snapshot['utc']) > datetime.fromisoformat(metadata['wall_utc'].replace('Z', '+00:00')):
            ap.error('position snapshot must predate capture')
        position_seed = seed_position(r, manager, snapshot, SHA256, args.position_state_group)
        position_seed['snapshot_sha256'] = hashlib.sha256(snapshot_bytes).hexdigest()
    alignment = r.read(manager + 0x34e8, '<Q')[0]
    r.write(alignment, '<ff', *args.panel_offsets)
    stats_fixture = r.research_stats_fixture
    reference_alpha = None
    reference_iir = None
    reference_position = None
    reference_postprocess = None
    reference_tip_offset = None
    reference_owned_flows = {}
    reference_smoothing_suspension = None
    reference_pen_parser = None
    reference_pen_pipeline = None
    reference_pen_core = None
    reference_interpolation_flow = None
    reference_interpolation_stages = None
    reference_triangle_state = None
    reference_interpolation_correction = None
    reference_centroid = None
    reference_active_centroids = None
    reference_ring_history = None
    reference_border = None
    reference_combine = None
    reference_ring_features = None
    reference_model_area = None
    reference_near_edge = None
    reference_tip_normalizer = None
    reference_cross_features = None
    reference_coarse_angles = None
    reference_voltage_normalization = None
    reference_edge_ratios = None
    reference_edge_position = None
    reference_edge_gate = None
    reference_antenna_region = None
    reference_edge_pipeline = None
    reference_signal_pipeline = None
    reference_near_border_models = None
    reference_position_models = None
    reference_predictor_models = None
    if args.reference_predictor_models:
        if not args.process:
            ap.error('reference predictor models require --process')
        from reference_near_border_models_hook import install_reference_predictor_models
        reference_predictor_models = install_reference_predictor_models(r)
    if args.reference_position_models:
        if not args.process:
            ap.error('reference position models require --process')
        from reference_near_border_models_hook import install_reference_position_models
        reference_position_models = install_reference_position_models(r)
    if args.reference_near_border_models:
        if not args.process:
            ap.error('reference near-border models require --process')
        from reference_near_border_models_hook import install_reference_near_border_models
        reference_near_border_models = install_reference_near_border_models(r)
    reference_power_signal_pipeline = None
    if args.reference_power_signal_pipeline:
        if not args.process:
            ap.error('reference power signal pipeline requires --process')
        from reference_edge_pipeline_hook import install_reference_power_signal_pipeline
        reference_power_signal_pipeline = install_reference_power_signal_pipeline(r)
    if args.reference_signal_pipeline:
        if not args.process:
            ap.error('reference signal pipeline requires --process')
        from reference_edge_pipeline_hook import install_reference_signal_pipeline
        reference_signal_pipeline = install_reference_signal_pipeline(r)
    reference_edge_bounds = None
    reference_dft_peak = None
    reference_dft_window = None
    reference_power_assembly = None
    if args.reference_power_assembly:
        if not args.process:
            ap.error('--reference-power-assembly requires --process')
        from reference_power_assembly_hook import install_reference_power_assembly
        reference_power_assembly = install_reference_power_assembly(r)
    if args.reference_dft_window:
        if not args.process:
            ap.error('reference DFT window requires --process')
        from reference_dft_window_hook import install_reference_dft_window
        reference_dft_window = install_reference_dft_window(r)
    if args.reference_dft_peak:
        if not args.process:
            ap.error('reference DFT peak requires --process')
        from reference_dft_peak_hook import install_reference_dft_peak
        reference_dft_peak = install_reference_dft_peak(r)
    reference_edge_pre_bounds = None
    if args.reference_edge_pre_bounds:
        if not args.process:
            ap.error('reference pre-gate edge bounds requires --process')
        from reference_edge_bounds_hook import install_reference_edge_bounds
        reference_edge_pre_bounds = install_reference_edge_bounds(r, before_gate=True)
    if args.reference_edge_bounds:
        if not args.process:
            ap.error('reference edge bounds requires --process')
        from reference_edge_bounds_hook import install_reference_edge_bounds
        reference_edge_bounds = install_reference_edge_bounds(r)
    reference_edge_samples = None
    reference_edge_sampling_pipeline = None
    if args.reference_edge_samples or args.reference_edge_sampling_pipeline:
        if not args.process:
            ap.error('reference edge sampling requires --process')
        from reference_edge_samples_hook import install_reference_edge_samples
        if args.reference_edge_sampling_pipeline:
            from reference_edge_pipeline_hook import install_reference_edge_pipeline
            reference_edge_sampling_pipeline = install_reference_edge_pipeline(r)
            reference_edge_sampling_pipeline['edge_samples'] = install_reference_edge_samples(r)
        else:
            reference_edge_samples = install_reference_edge_samples(r)
    edge_sample_audit = None
    if args.audit_edge_samples:
        if not args.process:
            ap.error('--audit-edge-samples requires --process')
        if (args.reference_edge_samples or args.reference_edge_sampling_pipeline or
                args.reference_signal_pipeline or args.reference_power_signal_pipeline):
            ap.error('Audit stock sample selection separately from its replacement')
        from audit_edge_samples import install_edge_sample_audit
        edge_sample_audit = install_edge_sample_audit(r)
    if args.reference_antenna_region:
        if not args.process:
            ap.error('reference antenna region requires --process')
        from reference_antenna_region_hook import install_reference_antenna_region
        reference_antenna_region = install_reference_antenna_region(r)
    if args.reference_edge_pipeline:
        if not args.process:
            ap.error('reference edge pipeline requires --process')
        from reference_edge_pipeline_hook import install_reference_edge_pipeline
        reference_edge_pipeline = install_reference_edge_pipeline(r)
    if args.reference_edge_gate:
        if not args.process:
            ap.error('reference edge gate requires --process')
        from reference_edge_gate_hook import install_reference_edge_gate
        reference_edge_gate = install_reference_edge_gate(r)
    if args.reference_edge_position:
        if not args.process:
            ap.error('reference edge position requires --process')
        from reference_edge_position_hook import install_reference_edge_position
        reference_edge_position = install_reference_edge_position(r)
    if args.reference_edge_ratios:
        if not args.process:
            ap.error('reference edge ratios requires --process')
        from reference_edge_ratios_hook import install_reference_edge_ratios
        reference_edge_ratios = install_reference_edge_ratios(r)
    if args.reference_voltage_normalization:
        if not args.process:
            ap.error('reference voltage normalization requires --process')
        from reference_voltage_normalization_hook import install_reference_voltage_normalization
        reference_voltage_normalization = install_reference_voltage_normalization(r)
    if args.reference_coarse_angles:
        if not args.process:
            ap.error('reference coarse angles requires --process')
        from reference_coarse_angles_hook import install_reference_coarse_angles
        reference_coarse_angles = install_reference_coarse_angles(r)
    reference_model_features = None
    if args.reference_model_features:
        if not args.process:
            ap.error('reference model features requires --process')
        from reference_model_features_hook import install_reference_model_features
        reference_model_features = install_reference_model_features(r)
    reference_boundary_crop = None
    if args.reference_boundary_crop:
        if not args.process:
            ap.error('reference boundary crop requires --process')
        from reference_boundary_crop_hook import install_reference_boundary_crop
        reference_boundary_crop = install_reference_boundary_crop(r)
    if args.reference_cross_features:
        if not args.process:
            ap.error('reference cross features requires --process')
        from reference_cross_features_hook import install_reference_cross_features
        reference_cross_features = install_reference_cross_features(r)
    if args.reference_tip_normalizer:
        if not args.process:
            ap.error('reference tip normalizer requires --process')
        from reference_tip_normalizer_hook import install_reference_tip_normalizer
        reference_tip_normalizer = install_reference_tip_normalizer(r)
    if args.reference_near_edge:
        if not args.process:
            ap.error('reference near edge requires --process')
        from reference_model_area_hook import install_reference_model_area
        reference_near_edge = install_reference_model_area(r, near_edge=True)
    if args.reference_model_area:
        if not args.process:
            ap.error('reference model area requires --process')
        from reference_model_area_hook import install_reference_model_area
        reference_model_area = install_reference_model_area(r)
    if args.reference_ring_features:
        if not args.process:
            ap.error('reference ring features requires --process')
        from reference_ring_features_hook import install_reference_ring_features
        reference_ring_features = install_reference_ring_features(r)
    if args.reference_combine:
        if not args.process:
            ap.error('reference combine requires --process')
        from reference_combine_hook import install_reference_combine
        reference_combine = install_reference_combine(r)
    if args.reference_border:
        if not args.process:
            ap.error('reference border requires --process')
        from reference_border_hook import install_reference_border
        reference_border = install_reference_border(r)
    if args.reference_ring_history:
        if not args.process:
            ap.error('reference ring history requires --process')
        from reference_ring_history_hook import install_reference_ring_history
        reference_ring_history = install_reference_ring_history(r)
    if args.reference_active_centroids:
        if not args.process:
            ap.error('reference active centroids requires --process')
        from reference_active_centroid_hook import install_reference_active_centroids
        reference_active_centroids = install_reference_active_centroids(r)
    if args.reference_centroid:
        if not args.process:
            ap.error('reference centroid requires --process')
        from reference_centroid_hook import install_reference_centroid
        reference_centroid = install_reference_centroid(r)
    for stage, hook_module, function in (
        ('manager_report', 'reference_pen_manager_report_hook', 'install_reference_pen_manager_report'),
        ('manager_prepare', 'reference_pen_manager_prepare_hook', 'install_reference_pen_manager_prepare'),
        ('manager_identity', 'reference_pen_manager_identity_hook', 'install_reference_pen_manager_identity'),
        ('manager_output', 'reference_pen_manager_output_hook', 'install_reference_pen_manager_output'),
        ('recent_history', 'reference_pen_recent_history_hook', 'install_reference_pen_recent_history'),
        ('stats_counters', 'reference_pen_stats_counters_hook', 'install_reference_pen_stats_counters'),
        ('manager_stats', 'reference_pen_manager_stats_hook', 'install_reference_pen_manager_stats'),
        ('feedback_data', 'reference_pen_feedback_data_hook', 'install_reference_pen_feedback_data'),
        ('manager_feedback', 'reference_pen_manager_feedback_hook', 'install_reference_pen_manager_feedback'),
        ('manager_persistence', 'reference_pen_manager_persistence_hook', 'install_reference_pen_manager_persistence'),
        ('manager_flow', 'reference_pen_manager_flow_hook', 'install_reference_pen_manager_flow'),

        ('amplitude_criteria', 'reference_pen_amplitude_criteria_hook', 'install_reference_pen_amplitude_criteria'),
        ('analog_pressure', 'reference_pen_analog_pressure_hook', 'install_reference_pen_analog_pressure'),
        ('analog_zero_calculators', 'reference_pen_analog_zero_calculators_hook', 'install_reference_pen_analog_zero_calculators'),
        ('analog_zero_features', 'reference_pen_analog_zero_features_hook', 'install_reference_pen_analog_zero_features'),
        ('analog_zero_flow', 'reference_pen_analog_zero_flow_hook', 'install_reference_pen_analog_zero_flow'),
        ('analog_zero_signals', 'reference_pen_analog_zero_signals_hook', 'install_reference_pen_analog_zero_signals'),
        ('ant_convert', 'reference_pen_ant_convert_hook', 'install_reference_pen_ant_convert'),
        ('beacon_flow', 'reference_pen_beacon_flow_hook', 'install_reference_pen_beacon_flow'),
        ('beacon_transfer', 'reference_pen_beacon_transfer_hook', 'install_reference_pen_beacon_transfer'),
        ('border_com', 'reference_pen_border_com_hook', 'install_reference_pen_border_com'),
        ('border_history', 'reference_pen_border_history_hook', 'install_reference_pen_border_history'),
        ('centroid_tilt', 'reference_pen_centroid_tilt_hook', 'install_reference_pen_centroid_tilt'),
        ('clean_flow', 'reference_pen_clean_flow_hook', 'install_reference_pen_clean_flow'),
        ('edge_feature_flow', 'reference_pen_edge_feature_flow_hook', 'install_reference_pen_edge_feature_flow'),
        ('feature_flow', 'reference_pen_feature_flow_hook', 'install_reference_pen_feature_flow'),
        ('highfreq_hover', 'reference_pen_highfreq_hover_hook', 'install_reference_pen_highfreq_hover'),
        ('hover_com', 'reference_pen_hover_com_hook', 'install_reference_pen_hover_com'),
        ('ink_flow', 'reference_pen_ink_flow_hook', 'install_reference_pen_ink_flow'),
        ('ls_transfer', 'reference_pen_ls_transfer_hook', 'install_reference_pen_ls_transfer'),
        ('mag_blocked', 'reference_pen_mag_blocked_hook', 'install_reference_pen_mag_blocked'),
        ('mag_compensation', 'reference_pen_mag_compensation_hook', 'install_reference_pen_mag_compensation'),
        ('mag_flow', 'reference_pen_mag_flow_hook', 'install_reference_pen_mag_flow'),
        ('mag_free', 'reference_pen_mag_free_hook', 'install_reference_pen_mag_free'),
        ('mag_helpers', 'reference_pen_mag_helpers_hook', 'install_reference_pen_mag_helpers'),
        ('model_presence', 'reference_pen_model_presence_hook', 'install_reference_pen_model_presence'),
        ('near_model_presence', 'reference_pen_near_model_presence_hook', 'install_reference_pen_near_model_presence'),
        ('phase_criteria', 'reference_pen_phase_criteria_hook', 'install_reference_pen_phase_criteria'),
        ('position_flow', 'reference_pen_position_flow_hook', 'install_reference_pen_position_flow'),
        ('predict_dispatch', 'reference_pen_predict_dispatch_hook', 'install_reference_pen_predict_dispatch'),
        ('prels', 'reference_pen_prels_hook', 'install_reference_pen_prels'),
        ('pressure_flow', 'reference_pen_pressure_flow_hook', 'install_reference_pen_pressure_flow'),
        ('pressure_index', 'reference_pen_pressure_index_hook', 'install_reference_pen_pressure_index'),
        ('process_flow', 'reference_pen_process_flow_hook', 'install_reference_pen_process_flow'),
        ('puc', 'reference_pen_puc_hook', 'install_reference_pen_puc'),
        ('ring_centroid', 'reference_pen_ring_centroid_hook', 'install_reference_pen_ring_centroid'),
        ('ring_centroids_flow', 'reference_pen_ring_centroids_flow_hook', 'install_reference_pen_ring_centroids_flow'),
        ('ring_distance', 'reference_pen_ring_distance_hook', 'install_reference_pen_ring_distance'),
        ('seam_com', 'reference_pen_seam_com_hook', 'install_reference_pen_seam_com'),
        ('signal_clean', 'reference_pen_signal_clean_hook', 'install_reference_pen_signal_clean'),
        ('signal_trend', 'reference_pen_signal_trend_hook', 'install_reference_pen_signal_trend'),
        ('stitched_crop', 'reference_pen_stitched_crop_hook', 'install_reference_pen_stitched_crop'),
        ('tilt_flow', 'reference_pen_tilt_flow_hook', 'install_reference_pen_tilt_flow'),
        ('xgboost_flow', 'reference_pen_xgboost_flow_hook', 'install_reference_pen_xgboost_flow'),
        ('manager_tracking', 'reference_pen_manager_tracking_hook', 'install_reference_pen_manager_tracking'),
        ('legacy_flow', 'reference_pen_legacy_flow_hook', 'install_reference_pen_legacy_flow'),
        ('report_manager', 'reference_pen_report_manager_hook', 'install_reference_pen_report_manager'),
        ('speed', 'reference_pen_speed_hook', 'install_reference_pen_speed'),
        ('track', 'reference_pen_track_hook', 'install_reference_pen_track'),
        ('border_flow', 'reference_pen_border_flow_hook', 'install_reference_pen_border_flow'),
        ('zero_force', 'reference_pen_zero_force_hook', 'install_reference_pen_zero_force'),
        ('hasta', 'reference_pen_hasta_hook', 'install_reference_pen_hasta'),
        ('common_position', 'reference_pen_common_position_hook', 'install_reference_pen_common_position'),
        ('beacon_helpers', 'reference_pen_beacon_helpers_hook', 'install_reference_pen_beacon_helpers'),
        ('pressure_helpers', 'reference_pen_pressure_helpers_hook', 'install_reference_pen_pressure_helpers'),
        ('blackprint', 'reference_pen_blackprint_hook', 'install_reference_pen_blackprint'),
        ('pressure_combine', 'reference_pen_pressure_combine_hook', 'install_reference_pen_pressure_combine'),
        ('snr', 'reference_pen_snr_hook', 'install_reference_pen_snr'),
        ('process_helpers', 'reference_pen_process_helpers_hook', 'install_reference_pen_process_helpers'),
        ('process_init', 'reference_pen_process_init_hook', 'install_reference_pen_process_init'),
        ('legacy_input', 'reference_pen_legacy_input_hook', 'install_reference_pen_legacy_input'),
        ('outer_post', 'reference_pen_outer_post_hook', 'install_reference_pen_outer_post'),
        ('process_reset', 'reference_pen_process_reset_hook', 'install_reference_pen_process_reset'),
        ('digital_post', 'reference_pen_digital_post_hook', 'install_reference_pen_digital_post'),
        ('track_input', 'reference_pen_track_input_hook', 'install_reference_pen_track_input'),
        ('zero_input', 'reference_pen_zero_input_hook', 'install_reference_pen_zero_input'),
        ('post_resets', 'reference_pen_post_resets_hook', 'install_reference_pen_post_resets'),
        ('smoothing_reset', 'reference_pen_smoothing_reset_hook', 'install_reference_pen_smoothing_reset'),
        ('pen_composed', 'reference_pen_composed_hook', 'install_reference_pen_composed'),
    ):
        if getattr(args, 'reference_' + stage):
            if not args.process:
                ap.error('reference ' + stage + ' requires --process')
            from importlib import import_module
            reference_owned_flows[stage] = getattr(import_module(hook_module), function)(r)
    if args.reference_smoothing_suspension:
        if not args.process:
            ap.error('reference smoothing/suspension requires --process')
        from reference_smoothing_flow_hook import install_reference_smoothing_flow
        from reference_pen_suspension_hook import install_reference_pen_suspension
        reference_smoothing_suspension = {
            'smoothing': install_reference_smoothing_flow(r),
            'suspension': install_reference_pen_suspension(r)}
    if args.reference_pen_parser:
        from reference_pen_parser_hook import install_reference_pen_parser
        reference_pen_parser = install_reference_pen_parser(r)
    if args.reference_pen_pipeline:
        if not args.process:
            ap.error('reference pen pipeline requires --process')
        from reference_pen_pipeline_hook import install_reference_pen_pipeline
        reference_pen_pipeline = install_reference_pen_pipeline(r)
    if args.reference_pen_core:
        if not args.process:
            ap.error('reference pen core requires --process')
        from reference_pen_core_hook import install_reference_pen_core
        reference_pen_core = install_reference_pen_core(r)
    if args.reference_interpolation_flow:
        if not args.process:
            ap.error('reference interpolation flow requires --process')
        from reference_interpolation_flow_hook import install_reference_interpolation_flow
        reference_interpolation_flow = install_reference_interpolation_flow(r)
    if args.reference_interpolation_stages:
        if not args.process:
            ap.error('reference interpolation stages require --process')
        from reference_interpolation_stages_hook import install_reference_interpolation_stages
        reference_interpolation_stages = install_reference_interpolation_stages(r)
    if args.reference_triangle_state:
        if not args.process:
            ap.error('reference triangle state requires --process')
        from reference_triangle_hook import install_reference_triangle
        reference_triangle_state = install_reference_triangle(r)
    if args.reference_interpolation_correction:
        if not args.process:
            ap.error('reference interpolation correction requires --process')
        from reference_interpolation_correction_hook import install_reference_interpolation_correction
        reference_interpolation_correction = install_reference_interpolation_correction(r)
    if args.reference_tip_offset:
        if not args.process:
            ap.error('reference tip offset requires --process')
        from reference_tip_offset_hook import install_reference_tip_offset
        reference_tip_offset = install_reference_tip_offset(r)
    if args.reference_pen_postprocess:
        if not args.process:
            ap.error('reference pen postprocess requires --process')
        from reference_postprocess_hook import install_reference_postprocess
        reference_postprocess = install_reference_postprocess(r)
    if args.reference_position_filter:
        if not args.process:
            ap.error('reference position filter requires --process')
        from reference_position_hook import install_reference_position
        reference_position = install_reference_position(r)
    if args.reference_position_iir:
        if not args.process:
            ap.error('reference position IIR requires --process')
        from reference_iir_hook import install_reference_iir
        reference_iir = install_reference_iir(r)
    if args.reference_position_alpha:
        if not args.process:
            ap.error('reference position alpha requires --process')
        from reference_alpha_hook import install_reference_alpha
        reference_alpha = install_reference_alpha(r)
    if args.android_libm:
        StockAcosf(args.android_libm).install(r)
    lengths = {rid: v['bytes'] for (kind, rid), v in report_layout(args.descriptor.read_bytes()).items()
               if kind == 'input'}
    timer, timer_ref = r.alloc(64), r.alloc(16)
    r.write(timer, '<Q', r.symbol('_ZTV8TimerEos') + 16)
    r.write(timer_ref, '<Q', timer)
    r.write(manager + 0x34c8, '<Q', timer)
    timestamp = 0
    position_trace = None
    filter_trace = None
    if args.inspect_filter_ns:
        from pen_filter_trace import install_filter_trace
        filter_trace = install_filter_trace(r, lambda: timestamp, args.inspect_filter_ns)
    if args.inspect_position_ns:
        from pen_position_trace import install_position_trace
        position_trace = install_position_trace(r, lambda: timestamp, args.inspect_position_ns,
                                               manager + 0x1ce8)
    digital_trace = None
    if args.inspect_digital_ns:
        from pen_digital_trace import install_digital_trace
        digital_trace = install_digital_trace(r, lambda: timestamp, args.inspect_digital_ns)
    wall_offset_ns = None

    def clock_gettime(clock, pointer, *unused):
        if clock != 1:
            raise RuntimeError(f'Unmodeled clock {clock}')
        r.write(pointer, '<qq', timestamp // 1000000000, timestamp % 1000000000)
        return 0

    r.callbacks['clock_gettime'] = clock_gettime
    # The interpolation caller stores x0 as a 64-bit duration and divides its
    # difference by 1e9. Keep this clock on the same recorded monotonic timeline.
    r.callbacks['_ZNSt3__16chrono12steady_clock3nowEv'] = lambda *unused: timestamp
    def wall_time(pointer, *unused):
        if wall_offset_ns is None:
            raise RuntimeError('Capture lacks wall/monotonic clock anchor')
        seconds = (timestamp + wall_offset_ns) // 1000000000
        if pointer:
            r.write(pointer, '<q', seconds)
        return seconds

    r.callbacks['time'] = wall_time
    def power(single=False):
        fmt, integer = ('<f', '<I') if single else ('<d', '<Q')
        regs = (arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1) if single else (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)
        values = [struct.unpack(fmt, struct.pack(integer, r.uc.reg_read(reg)))[0]
                  for reg in regs]
        if not all(math.isfinite(value) for value in values):
            raise RuntimeError('Unmodeled non-finite pow input')
        result = math.pow(*values)
        if not math.isfinite(result):
            raise RuntimeError('Unmodeled non-finite pow result')
        r.uc.reg_write(regs[0], struct.unpack(integer, struct.pack(fmt, result))[0])
        return None

    r.callbacks['pow'] = lambda *unused: power()
    r.callbacks['powf'] = lambda *unused: power(single=True)
    stock_pow = None
    if args.stock_pow:
        from stock_pow import StockPow
        stock_pow = StockPow(args.android_libm)
        stock_pow.install(r)
    def atan2(*unused):
        values = [struct.unpack('<d', struct.pack('<Q', r.uc.reg_read(reg)))[0]
                  for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)]
        if not all(math.isfinite(value) for value in values):
            raise RuntimeError('Unmodeled non-finite atan2 input')
        r.uc.reg_write(arm.UC_ARM64_REG_D0,
                       struct.unpack('<Q', struct.pack('<d', math.atan2(*values)))[0])
        return None

    r.callbacks['atan2'] = atan2
    def sincos(sine_pointer, cosine_pointer, *unused):
        value = struct.unpack('<d', struct.pack('<Q', r.uc.reg_read(arm.UC_ARM64_REG_D0)))[0]
        if not math.isfinite(value):
            raise RuntimeError('Unmodeled non-finite sincos input')
        r.write(sine_pointer, '<d', math.sin(value))
        r.write(cosine_pointer, '<d', math.cos(value))
        return None

    r.callbacks['sincos'] = sincos
    stock_trig = None
    if args.stock_trig:
        from stock_trig import StockTrig
        stock_trig = StockTrig(args.android_libm)
        stock_trig.install(r)
    parser, info, raw = r.alloc(0x7000), r.alloc(0xecec), r.alloc(5000)
    r.call(0x33c1d0, parser)
    r.call(0x33c1ec, parser, timer_ref)
    counts, rows, failure = Counter(), [], None
    smoothing_inputs = []
    smoothing_config = None
    def inspect_smoothing(uc, address, size, unused):
        nonlocal smoothing_config
        if not args.inspect_smoothing_ns[0] <= timestamp <= args.inspect_smoothing_ns[1]:
            return
        smoother = uc.reg_read(arm.UC_ARM64_REG_X0)
        pointer = uc.reg_read(arm.UC_ARM64_REG_X1)
        if smoothing_config is None:
            config_pointer = r.read(smoother, '<Q')[0]
            smoothing_config = bytes(uc.mem_read(config_pointer, 0x300)).hex()
        reports, seen = [], set()
        while pointer and len(reports) < 16:
            if pointer in seen:
                raise RuntimeError('Cycle in smoothing input list')
            seen.add(pointer)
            reports.append(bytes(uc.mem_read(pointer, 0xc0)).hex())
            pointer = r.read(pointer + 24, '<Q')[0]
        if pointer:
            raise RuntimeError('Smoothing inspection list exceeds bound')
        smoothing_inputs.append({'timestamp_ns': timestamp, 'reports_hex': reports})
    if args.inspect_smoothing_ns:
        r.uc.hook_add(UC_HOOK_CODE, inspect_smoothing, begin=0x64a19c, end=0x64a19c)
    blocks, recent = Counter(), deque(maxlen=24)
    tracing = False
    def trace_block(uc, address, size, unused):
        if tracing:
            blocks[address] += 1
            recent.append((address, uc.reg_read(arm.UC_ARM64_REG_LR)))
    if args.trace_process:
        r.uc.hook_add(UC_HOOK_BLOCK, trace_block)
    diagnostic_resets = []
    previous_pen_timestamp = None
    try:
        with args.capture.open() as stream:
            for line in stream:
                record = json.loads(line)
                if record['kind'] == 'metadata':
                    wall_offset_ns = int(datetime.fromisoformat(record['wall_utc']).timestamp() * 1e9) - record['mono_ns']
                if record['kind'] != 'hid':
                    continue
                timestamp = record['read_mono_ns']
                for offset, frame in split_bundle(base64.b64decode(record['bytes'], validate=True), lengths):
                    if frame[0] not in accepted_pen_reports:
                        counts[f'skipped_{frame[0]:02x}'] += 1
                        continue
                    if args.diagnostic_lift_reset_gap_ms is not None and (
                            previous_pen_timestamp is None or timestamp - previous_pen_timestamp >
                            args.diagnostic_lift_reset_gap_ms * 1000000):
                        r.call(0x3617ec, manager)
                        diagnostic_resets.append(timestamp)
                    previous_pen_timestamp = timestamp
                    declared = struct.unpack_from('<I', frame, 3)[0] + 3
                    section_size = struct.unpack_from('<I', frame, 10)[0]
                    if (declared > len(frame) or section_size < 7 or declared != 10 + section_size
                            or struct.unpack_from('<H', frame, 14)[0] != 0xff00):
                        raise RuntimeError('Unmodeled pen section envelope')
                    r.uc.mem_write(raw, frame)
                    r.write(info + 0x215c, '<I', struct.unpack_from('<H', frame, 1)[0])
                    r.call(0x349d60, parser, section_size - 7, raw + 17, 0, info, 0)
                    error = r.read(parser + 12, '<I')[0]
                    if error:
                        raise RuntimeError(f'Parser error {error:#x}')
                    row = {'hid_seq': record['seq'], 'offset': offset, 'id': frame[0],
                           'timestamp_ns': timestamp, 'windows': []}
                    rows.append(row)
                    counts['parsed_reports'] += 1
                    for window in range(9):
                        if not r.call(0x34fc38, parser) & 1:
                            break
                        if window == 8:
                            raise RuntimeError('Pen window loop exceeded bound')
                        pen_info = info + 0xd94c
                        row['windows'].append({'type': r.read(pen_info + 0x30, '<I')[0],
                                               'lift': r.read(pen_info + 0x1350, '<B')[0]})
                        counts['ready_windows'] += 1
                        if args.process:
                            blocks.clear()
                            recent.clear()
                            tracing = True
                            if voltage_seed_step is not None:
                                voltage_seed_step()
                            r.call(0x360c84, manager, pen_info, 1)
                            tracing = False
                            counts['processed_windows'] += 1
                            report_count = r.read(manager, '<B')[0]
                            if report_count > 9:
                                raise RuntimeError('Unmodeled pen output count')
                            row['windows'][-1]['report_count'] = report_count
                            row['windows'][-1]['intermediate_reports_hex'] = [
                                bytes(r.uc.mem_read(manager + 4 + index * 32, 32)).hex()
                                for index in range(report_count)]
                            if args.tracking_feedback and report_count:
                                # Core host loop (0x335608) calls this on the last
                                # report after every PenProcessingFlow window.
                                r.call(0x36560c, manager, manager + 4 + (report_count - 1) * 32, 1)
                    if counts['parsed_reports'] >= args.limit:
                        break
                if counts['parsed_reports'] >= args.limit:
                    break
    except (RuntimeError, ValueError) as error:
        failure = str(error)
    result = {'scope': 'bounded raw pen parser/optional processing probe',
              'heap_capacity_mib': args.heap_mib, 'heap_used_bytes': r.heap_used_bytes,
              'position_trace': position_trace,
              'filter_trace': filter_trace,
              'pen_control_reports_enabled': args.include_pen_control,
              'pen_recontact_reports_enabled': args.include_pen_recontact_control,
              'diagnostic_voltage_seed': voltage_seed,
              'captured_voltage_seed': captured_voltage_seed,
              'diagnostic_lift_reset': {'gap_ms': args.diagnostic_lift_reset_gap_ms,
                                        'timestamps_ns': diagnostic_resets,
                                        'scope': 'Hypothetical lifecycle, not observed Android reset timing'},
              'library_sha256': SHA256,
              'acosf_libm_sha256': LIBM_SHA256 if args.android_libm else None,
              'processing_enabled': args.process, 'limit': args.limit,
              'project_model_initialization': args.project_models,
              'speed_history_initialization': args.speed_history_init,
              'tracking_feedback_enabled': args.tracking_feedback,
              'recent_pens_seed_sha256': hashlib.sha256(recent_pens).hexdigest() if recent_pens else None,
              'partial_position_seed': position_seed,
              'reference_alpha_substitution': reference_alpha,
              'reference_iir_substitution': reference_iir,
              'reference_position_substitution': reference_position,
              'reference_postprocess_substitution': reference_postprocess,
              'reference_tip_offset_substitution': reference_tip_offset,
              **{'reference_' + stage + '_substitution': (
                  {'calls': sum(v['calls'] for v in value.values()), 'components': value}
                  if stage == 'pen_composed' else value)
                  for stage, value in reference_owned_flows.items()},
              'reference_smoothing_suspension_substitution': (
                  {'calls': sum(v['calls'] for v in reference_smoothing_suspension.values()),
                   'components': reference_smoothing_suspension} if reference_smoothing_suspension is not None else None),
              'reference_pen_parser_substitution': reference_pen_parser,
              'reference_pen_pipeline_substitution': (
                  {'calls': sum(v['calls'] for v in reference_pen_pipeline.values()),
                   'components': reference_pen_pipeline} if reference_pen_pipeline is not None else None),
              'reference_pen_core_substitution': (
                  {'calls': sum(v['calls'] for v in reference_pen_core.values()),
                   'components': reference_pen_core} if reference_pen_core is not None else None),
              'reference_interpolation_flow_substitution': reference_interpolation_flow,
              'reference_interpolation_stages_substitution': (
                  {'calls': sum(v['calls'] for v in reference_interpolation_stages.values()),
                   'components': reference_interpolation_stages} if reference_interpolation_stages is not None else None),
              'reference_triangle_state_substitution': reference_triangle_state,
              'reference_interpolation_correction_substitution': reference_interpolation_correction,
              'reference_centroid_substitution': reference_centroid,
              'reference_active_centroids_substitution': reference_active_centroids,
              'reference_ring_history_substitution': reference_ring_history,
              'reference_border_substitution': reference_border,
              'reference_combine_substitution': reference_combine,
              'reference_ring_features_substitution': reference_ring_features,
              'reference_model_area_substitution': reference_model_area,
              'reference_near_edge_substitution': reference_near_edge,
              'reference_tip_normalizer_substitution': reference_tip_normalizer,
              'reference_cross_features_substitution': reference_cross_features,
              'reference_coarse_angles_substitution': reference_coarse_angles,
              'reference_voltage_normalization_substitution': reference_voltage_normalization,
              'reference_edge_ratios_substitution': reference_edge_ratios,
              'reference_edge_position_substitution': reference_edge_position,
              'reference_edge_gate_substitution': reference_edge_gate,
              'reference_antenna_region_substitution': reference_antenna_region,
              'edge_sample_audit': edge_sample_audit,
              'reference_signal_pipeline_substitution': (
                  {'calls': sum(v['calls'] for v in reference_signal_pipeline.values()),
                   'components': reference_signal_pipeline} if reference_signal_pipeline is not None else None),
              'reference_edge_bounds_substitution': reference_edge_bounds,
              'reference_dft_peak_substitution': reference_dft_peak,
              'reference_dft_window_substitution': reference_dft_window,
              'reference_power_assembly_substitution': reference_power_assembly,
              'reference_near_border_models_substitution': reference_near_border_models,
              'reference_position_models_substitution': reference_position_models,
              'reference_predictor_models_substitution': reference_predictor_models,
              'reference_power_signal_pipeline_substitution': (
                  {'calls': sum(v['calls'] for v in reference_power_signal_pipeline.values()),
                   'components': reference_power_signal_pipeline} if reference_power_signal_pipeline is not None else None),
              'reference_edge_pre_bounds_substitution': reference_edge_pre_bounds,
              'reference_edge_samples_substitution': reference_edge_samples,
              'reference_edge_sampling_pipeline_substitution': (
                  {'calls': sum(v['calls'] for v in reference_edge_sampling_pipeline.values()),
                   'components': reference_edge_sampling_pipeline}
                  if reference_edge_sampling_pipeline is not None else None),
              'reference_edge_pipeline_substitution': (
                  {'calls': sum(v['calls'] for v in reference_edge_pipeline.values()),
                   'components': reference_edge_pipeline} if reference_edge_pipeline is not None else None),
              'reference_model_features_substitution': reference_model_features,
              'reference_boundary_crop_substitution': reference_boundary_crop,
              'stock_pow_oracle': stock_pow.stats if stock_pow else None,
              'stock_trig_oracle': stock_trig.stats if stock_trig else None,
              'experimental_panel_offsets': list(args.panel_offsets),
              'smoothing_inspection': {'range_ns': args.inspect_smoothing_ns,
                                      'config_prefix_hex': smoothing_config,
                                      'inputs': smoothing_inputs},
              'digital_inspection': digital_trace,
              'stop_reason': 'failure' if failure else (
                  'limit' if counts['parsed_reports'] >= args.limit else 'end_of_capture'),
              'capture_sha256': hashlib.sha256(args.capture.read_bytes()).hexdigest(),
              'descriptor_sha256': hashlib.sha256(args.descriptor.read_bytes()).hexdigest(),
              'summary': dict(counts), 'failure': failure, 'frames': rows,
              'failure_registers': {name: r.uc.reg_read(getattr(arm, 'UC_ARM64_REG_' + name))
                                    for name in ('X0', 'X1', 'X2', 'X8', 'X19', 'X20', 'LR', 'PC')} if failure else None,
              'emulated_storage_writes': r.research_storage_writes,
              'partial_stats_counter_fixture': stats_fixture,
              'last_process_trace': {'blocks': blocks.most_common(12), 'recent': list(recent)},
              'imports': dict(r.hook_counts),
              'assumptions': ['stored Zeta and synthetic persistence from init probe',
                              'explicit experimental alignment (default zero); input region 0',
                              'timer uses HID read time, not actual processing duration',
                              'non-pen reports skipped; no host feedback delivery',
                              'host math is not bit-exact Bionic validation',
                              'intermediate outputs are not compared to Android events']}
    if args.process:
        result['assumptions'].append('partial telemetry counter fixture; no strings/sinks/scheduling, CPU clock zero')
    if recent_pens:
        result['assumptions'].append('private recent-pen snapshot seed; not capture-time or complete runtime state')
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'summary': dict(counts), 'failure': failure}))
    if failure:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
