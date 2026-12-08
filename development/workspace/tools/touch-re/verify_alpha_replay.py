"""Validate a matched stock/reference-stage replay pair; never infer full parity."""
import argparse
import json
from pathlib import Path

STAGES = ('stats_counters', 'manager_stats', 'feedback_data', 'manager_feedback', 'manager_persistence', 'manager_flow', 'manager_report', 'manager_prepare', 'manager_identity', 'manager_output', 'recent_history', 'amplitude_criteria', 'analog_pressure', 'analog_zero_calculators', 'analog_zero_features', 'analog_zero_flow', 'analog_zero_signals', 'ant_convert', 'beacon_flow', 'beacon_transfer', 'border_com', 'border_history', 'centroid_tilt', 'clean_flow', 'edge_feature_flow', 'feature_flow', 'highfreq_hover', 'hover_com', 'ink_flow', 'ls_transfer', 'mag_blocked', 'mag_compensation', 'mag_flow', 'mag_free', 'mag_helpers', 'model_presence', 'near_model_presence', 'phase_criteria', 'position_flow', 'predict_dispatch', 'prels', 'pressure_flow', 'pressure_index', 'process_flow', 'puc', 'ring_centroid', 'ring_centroids_flow', 'ring_distance', 'seam_com', 'signal_clean', 'signal_trend', 'stitched_crop', 'tilt_flow', 'xgboost_flow', 'manager_tracking', 'common_position', 'beacon_helpers', 'pressure_helpers', 'blackprint', 'pressure_combine', 'snr', 'process_helpers', 'process_init', 'legacy_input', 'outer_post', 'process_reset', 'digital_post', 'track_input', 'zero_input', 'post_resets', 'smoothing_reset', 'zero_force', 'hasta', 'legacy_flow', 'report_manager', 'speed', 'track', 'border_flow', 'pen_composed', 'smoothing_suspension', 'pen_parser', 'pen_pipeline', 'pen_core', 'alpha', 'iir', 'position', 'postprocess', 'tip_offset', 'interpolation_flow', 'interpolation_stages', 'triangle_state', 'interpolation_correction', 'centroid',
          'active_centroids', 'ring_history', 'border', 'combine', 'ring_features', 'model_area',
          'near_edge', 'tip_normalizer', 'cross_features', 'boundary_crop', 'model_features', 'coarse_angles',
          'voltage_normalization', 'edge_ratios', 'edge_position', 'edge_gate',
          'antenna_region', 'edge_pipeline', 'edge_samples', 'edge_sampling_pipeline', 'edge_bounds',
          'edge_pre_bounds', 'dft_peak', 'dft_window', 'signal_pipeline', 'power_assembly',
          'power_signal_pipeline', 'near_border_models', 'position_models', 'predictor_models')
INTERPOLATION_COMPONENTS = ('triangle', 'pressure', 'pressure_exit', 'angles', 'retained_correction')
EDGE_COMPONENTS = ('voltage_normalization', 'edge_gate', 'edge_ratios', 'edge_position')
SIGNAL_COMPONENTS = EDGE_COMPONENTS + ('edge_samples', 'edge_pre_bounds', 'edge_bounds', 'dft_peak', 'dft_window')
POWER_SIGNAL_COMPONENTS = SIGNAL_COMPONENTS[:-1] + ('power_assembly',)

PEN_CORE_COMPONENTS = POWER_SIGNAL_COMPONENTS + (
    'active_centroids', 'antenna_region', 'boundary_crop', 'coarse_angles',
    'combine', 'cross_features', 'model_area', 'model_features', 'predictor_models',
    'ring_features', 'ring_history', 'tip_normalizer', 'tip_offset',
    'interpolation_flow', 'near_edge', 'postprocess', 'position')

PEN_PIPELINE_COMPONENTS = PEN_CORE_COMPONENTS + ('parser', 'pressure', 'button_state',
    'pulse', 'button_signal', 'button_port', 'button_hysteresis')

PEN_COMPOSED_COMPONENTS = PEN_PIPELINE_COMPONENTS + ('stats_counters', 'manager_stats', 'feedback_data', 'manager_feedback', 'manager_persistence', 'manager_flow', 'manager_report', 'manager_prepare', 'manager_identity', 'manager_output', 'recent_history', 'amplitude_criteria', 'analog_pressure', 'analog_zero_calculators', 'analog_zero_features', 'analog_zero_flow', 'analog_zero_signals', 'ant_convert', 'beacon_flow', 'beacon_transfer', 'border_com', 'border_history', 'centroid_tilt', 'clean_flow', 'edge_feature_flow', 'feature_flow', 'highfreq_hover', 'hover_com', 'ink_flow', 'ls_transfer', 'mag_blocked', 'mag_compensation', 'mag_flow', 'mag_free', 'mag_helpers', 'model_presence', 'near_model_presence', 'phase_criteria', 'position_flow', 'predict_dispatch', 'prels', 'pressure_flow', 'pressure_index', 'process_flow', 'puc', 'ring_centroid', 'ring_centroids_flow', 'ring_distance', 'seam_com', 'signal_clean', 'signal_trend', 'stitched_crop', 'tilt_flow', 'xgboost_flow', 'manager_tracking', 'smoothing_flow', 'suspension',
    'legacy_flow', 'report_manager', 'speed', 'track', 'border_flow',
    'digital_post', 'track_input', 'zero_input', 'post_resets', 'smoothing_reset', 'snr', 'process_helpers', 'process_init', 'legacy_input', 'outer_post', 'process_reset', 'common_position', 'beacon_helpers', 'pressure_helpers', 'blackprint', 'pressure_combine')

def verify(baseline, candidate, stage='alpha'):
    if stage not in STAGES:
        raise ValueError('Unsupported reference stage')
    for result in (baseline, candidate):
        if result.get('failure') is not None or result.get('stop_reason') != 'end_of_capture':
            raise ValueError('Both replays must finish the capture without failure')
        if not result.get('processing_enabled') or not result.get('frames'):
            raise ValueError('Both replays must contain processed frame data')
    for key in ('library_sha256', 'capture_sha256', 'descriptor_sha256',
                'acosf_libm_sha256', 'project_model_initialization',
                'speed_history_initialization', 'experimental_panel_offsets'):
        if key not in baseline or key not in candidate or baseline[key] != candidate[key]:
            raise ValueError('Replay setup differs or is missing: ' + key)
    # Historical artifacts predate this opt-in host-loop update.
    if baseline.get('tracking_feedback_enabled', False) != candidate.get('tracking_feedback_enabled', False):
        raise ValueError('Replay setup differs: tracking_feedback_enabled')
    if baseline.get('recent_pens_seed_sha256') != candidate.get('recent_pens_seed_sha256'):
        raise ValueError('Replay setup differs: recent_pens_seed_sha256')
    if baseline.get('partial_position_seed') != candidate.get('partial_position_seed'):
        raise ValueError('Replay setup differs: partial_position_seed')
    if baseline.get('captured_voltage_seed') != candidate.get('captured_voltage_seed'):
        raise ValueError('Replay setup differs: captured_voltage_seed')
    for result in (baseline, candidate):
        if result.get('captured_voltage_seed') is not None and result['captured_voltage_seed'].get('applications') != 1:
            raise ValueError('Captured voltage seed was not applied exactly once')
    if baseline.get('pen_control_reports_enabled', False) != candidate.get('pen_control_reports_enabled', False):
        raise ValueError('Replay setup differs: pen_control_reports_enabled')
    if baseline.get('pen_recontact_reports_enabled', False) != candidate.get('pen_recontact_reports_enabled', False):
        raise ValueError('Replay setup differs: pen_recontact_reports_enabled')
    for result in (baseline, candidate):
        if result.get('diagnostic_voltage_seed') is not None:
            raise ValueError('Diagnostic voltage experiments are not parity baselines')
        if (result.get('diagnostic_lift_reset') or {}).get('gap_ms') is not None:
            raise ValueError('Diagnostic reset experiments are not parity baselines')
    if baseline.get('heap_capacity_mib', 32) != candidate.get('heap_capacity_mib', 32):
        raise ValueError('Replay setup differs: heap_capacity_mib')
    if (baseline.get('stock_pow_oracle') is not None) != (candidate.get('stock_pow_oracle') is not None):
        raise ValueError('Replay setup differs: stock_pow_oracle')
    if (baseline.get('stock_trig_oracle') is not None) != (candidate.get('stock_trig_oracle') is not None):
        raise ValueError('Replay setup differs: stock_trig_oracle')
    for name in STAGES:
        key = 'reference_' + name + '_substitution'
        if baseline.get(key) is not None:
            raise ValueError('Baseline must not substitute a reference stage')
        if name != stage and candidate.get(key) is not None:
            raise ValueError('Candidate substitutes a different stage')
    calls = (candidate.get('reference_' + stage + '_substitution') or {}).get('calls', 0)
    if not isinstance(calls, int) or calls <= 0:
        raise ValueError('Candidate must actually execute the reference stage')
    if stage in ('edge_pipeline', 'edge_sampling_pipeline', 'signal_pipeline', 'power_signal_pipeline'):
        names = (POWER_SIGNAL_COMPONENTS if stage == 'power_signal_pipeline' else
                 SIGNAL_COMPONENTS if stage == 'signal_pipeline' else
                 EDGE_COMPONENTS + (('edge_samples',) if stage == 'edge_sampling_pipeline' else ()))
        components = candidate['reference_' + stage + '_substitution'].get('components', {})
        if set(components) != set(names):
            raise ValueError('Wrong edge pipeline composition')
        counts = [components[name].get('calls', 0) for name in names]
        if any(type(n) is not int or n <= 0 for n in counts) or sum(counts) != calls:
            raise ValueError('Every composed edge stage must execute; counts must match')
    if stage == 'smoothing_suspension':
        components = candidate['reference_smoothing_suspension_substitution'].get('components', {})
        if set(components) != {'smoothing', 'suspension'}:
            raise ValueError('Wrong smoothing/suspension composition')
        counts = [value.get('calls', 0) for value in components.values()]
        if any(type(n) is not int or n <= 0 for n in counts) or sum(counts) != calls:
            raise ValueError('Both smoothing/suspension stages must execute; counts must match')
    if stage == 'interpolation_stages':
        components = candidate['reference_interpolation_stages_substitution'].get('components', {})
        if set(components) != set(INTERPOLATION_COMPONENTS):
            raise ValueError('Wrong interpolation stage composition')
        counts = [components[name].get('calls', 0) for name in INTERPOLATION_COMPONENTS]
        if any(type(n) is not int or n <= 0 for n in counts) or sum(counts) != calls:
            raise ValueError('Every interpolation stage must execute; counts must match')
    if stage in ('pen_core', 'pen_pipeline', 'pen_composed'):
        components = candidate['reference_' + stage + '_substitution'].get('components', {})
        names = {'pen_core': PEN_CORE_COMPONENTS, 'pen_pipeline': PEN_PIPELINE_COMPONENTS,
                 'pen_composed': PEN_COMPOSED_COMPONENTS}[stage]
        if set(components) != set(names):
            raise ValueError('Wrong pen core composition')
        counts = [components[name].get('calls', 0) for name in names]
        if any(type(n) is not int or n < 0 for n in counts) or sum(counts) != calls:
            raise ValueError('Pen core counts must be nonnegative and match their sum')
        # Central strokes need not execute edge components. Coverage is reported
        # explicitly; aggregate checks must establish any broader coverage claim.
    if baseline['frames'] != candidate['frames']:
        raise ValueError('Recorded frame data differs')
    if baseline.get('summary') != candidate.get('summary'):
        raise ValueError('Processing counts differ')
    result = {'equal_recorded_frames': len(baseline['frames']),
            'reference_calls': calls, 'stage': stage, 'capture_sha256': baseline['capture_sha256'],
            'scope': 'bounded stage substitution, not complete middleware parity'}
    if stage in ('pen_core', 'pen_pipeline', 'pen_composed'):
        result['executed_components'] = [name for name in names if components[name]['calls']]
        result['unexercised_components'] = [name for name in names if not components[name]['calls']]
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--stage', choices=STAGES, default='alpha')
    args = parser.parse_args()
    print(json.dumps(verify(json.loads(args.baseline.read_text()),
                            json.loads(args.candidate.read_text()), args.stage), indent=2))
