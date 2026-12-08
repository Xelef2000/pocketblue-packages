"""Exact recorded-output regression for independently substituted touch stages.

Unlike Android projection comparisons, this compares complete replay frame
objects, including report ordering, IDs, states, geometry and timestamps.
It does not compare all internal memory or prove independent end-to-end touch.
"""
import argparse
import hashlib
import json
from pathlib import Path


def verify(stock, candidate):
    for field in ('library_sha256', 'capture_sha256', 'descriptor_sha256'):
        if not stock.get(field) or stock.get(field) != candidate.get(field):
            raise ValueError(f'Missing or different {field}')
    left, right = stock['frames'], candidate['frames']
    first = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), None)
    same = len(left) == len(right) and first is None
    return dict(equal=same, stock_frames=len(left), candidate_frames=len(right),
                first_mismatch_index=first,
                replacements={k: candidate.get(k) for k in
                              ('reference_geometry', 'reference_stretch', 'reference_radius_history',
                               'reference_blob_radius', 'reference_border',
                               'reference_likelihood', 'reference_thumb',
                               'reference_classifier_input', 'reference_classifier_tree',
                               'reference_blob_moments', 'reference_blob_labels',
                               'reference_peak_saddle', 'reference_long_saddle',
                               'reference_peak_detection', 'reference_cell_grouping',
                               'reference_ccl_scan', 'reference_topography', 'reference_halo',
                               'reference_shape', 'reference_report', 'reference_track_lifecycle', 'reference_track_filters', 'reference_track_filter_selection', 'reference_match_limit', 'reference_jitter', 'reference_velocity', 'reference_kalman', 'reference_kalman_setup', 'reference_forward_prediction', 'reference_backward_prediction', 'reference_prediction_apply', 'reference_backward_gates', 'reference_history_line', 'reference_history_preparation', 'reference_history_queue', 'reference_assignment_cost', 'reference_assignment_solver', 'reference_assignment_apply', 'reference_group_assignment', 'reference_match_policy', 'reference_track_open', 'reference_track_initialize', 'reference_track_ingest', 'reference_track_report_state', 'reference_track_unmatched', 'reference_detection_track_update', 'reference_detection_otfc', 'reference_detection_track_open', 'reference_detection_lifecycle', 'reference_detection_unmatched', 'reference_detection_tap', 'reference_detection_palm_map', 'reference_detection_transition', 'reference_detection_cleaner', 'reference_detection_inline_counters', 'reference_detection_relief', 'reference_detection_palm_write', 'reference_detection_classify_input', 'reference_detection_classify_policy', 'reference_detection_classify_routing', 'reference_detection_report', 'reference_detection_peak_com', 'reference_detection_fill', 'reference_detection_fill_routing', 'reference_detection_sequence', 'reference_region', 'reference_detection_match_input', 'reference_feature_moments', 'reference_feature_policy', 'reference_feature_routing', 'reference_detection_padding', 'reference_detection_palm_state', 'reference_detection_init', 'reference_ccl_policy', 'reference_classification_flow', 'reference_detection_suspension', 'reference_detection_post_tracks', 'reference_close_blobs', 'reference_detection_postprocess', 'reference_detection_proximity', 'reference_detection_proximity_flow', 'reference_grip', 'reference_detection_pen_flow', 'reference_detection_pen_border', 'reference_pen_learning', 'reference_pen_radial', 'reference_detection_process', 'reference_manager_frame', 'reference_virtual_heat', 'reference_tracking_init', 'reference_tracking_process', 'reference_tracking_input', 'reference_tracking_events', 'reference_coordinate_policy', 'reference_weak_reports', 'reference_offset_flow', 'reference_detected_flow', 'reference_tracking_flags', 'reference_array_close', 'reference_os_report', 'reference_split_report', 'reference_gap_policy', 'reference_fast_split', 'reference_false_split', 'reference_separation_groups', 'reference_match_candidates', 'reference_heat_stitch', 'reference_raw_heat', 'reference_parser_state', 'reference_firmware_blobs', 'reference_receive_flow', 'reference_section_dispatch', 'reference_auxiliary_fields', 'reference_host_packet') },
                limitation='Recorded outputs only; not complete internal state or independent pipeline')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stock', type=Path)
    ap.add_argument('candidate', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    stock, candidate = (json.loads(p.read_text()) for p in (args.stock, args.candidate))
    result = verify(stock, candidate)
    result.update(stock_sha256=hashlib.sha256(args.stock.read_bytes()).hexdigest(),
                  candidate_sha256=hashlib.sha256(args.candidate.read_bytes()).hexdigest(),
                  capture_sha256=stock['capture_sha256'])
    with args.output.open('x') as target:
        json.dump(result, target, indent=2)
    print(json.dumps(result))
    if not result['equal']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
