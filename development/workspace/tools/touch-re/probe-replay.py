#!/usr/bin/env python3
"""Replay captured full heat frames through the stock parser, core and reporter.

Uses stored Zeta configuration, neutral alignment and zero pen/posture inputs.
Separate topologies by default, or experimental stock stitching for flat-open
posture. Does not run full Android initialization, feedback delivery, telemetry
consumers or uinput. Unsupported imports and layouts abort.
"""
import argparse
import importlib.util
import struct
import json
import hashlib
from collections import Counter
from pathlib import Path
from unicorn import UC_HOOK_CODE
from touch_capture import paired_records, heat_sections, TOUCH_REPORT_REGIONS
spec = importlib.util.spec_from_file_location('probe_core', Path(__file__).with_name('probe-core.py'))
core_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core_module)


def records(path):
    data = Path(path).read_bytes()
    pos = 0
    while pos < len(data):
        if len(data)-pos < 10:
            raise ValueError('Truncated record header')
        ns, length = struct.unpack_from('<QH', data, pos)
        pos += 10
        frame = data[pos:pos+length]
        if len(frame) != length:
            raise ValueError('Truncated capture')
        pos += length
        yield ns, frame


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('library')
    ap.add_argument('capture')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--output', required=True)
    ap.add_argument('--trace-stages', action='store_true')
    ap.add_argument('--reference-geometry', action='store_true',
                    help='Replace antenna-to-mm leaf with independent math; otherwise stock replay')
    ap.add_argument('--reference-stretch', action='store_true',
                    help='Replace radius-dependent edge stretch with independent math')
    ap.add_argument('--reference-radius-history', action='store_true',
                    help='Replace track-radius temporal update with independent math')
    ap.add_argument('--reference-blob-radius', action='store_true',
                    help='Replace active blob-radius estimator with independent profile math')
    ap.add_argument('--reference-border', action='store_true',
                    help='Replace geometric blob border classification')
    ap.add_argument('--reference-likelihood', action='store_true',
                    help='Replace four-class quadratic score calculation')
    ap.add_argument('--reference-thumb', action='store_true',
                    help='Replace bounded thumb score override heuristic')
    ap.add_argument('--reference-classifier-input', action='store_true',
                    help='Replace classifier feature ordering and ignore masks')
    ap.add_argument('--reference-classifier-tree', action='store_true',
                    help='Replace tree score overrides including independent thumb evaluation')
    ap.add_argument('--reference-blob-moments', action='store_true',
                    help='Replace blob creation, accumulation and merged statistics')
    ap.add_argument('--reference-blob-labels', action='store_true',
                    help='Replace label equivalence merging and post-merge eligibility')
    ap.add_argument('--reference-peak-saddle', action='store_true',
                    help='Replace short-saddle peak suppression')
    ap.add_argument('--reference-long-saddle', action='store_true',
                    help='Replace long-saddle peak suppression')
    ap.add_argument('--reference-peak-detection', action='store_true',
                    help='Replace per-cell peak selection including neighbor tests')
    ap.add_argument('--reference-cell-grouping', action='store_true',
                    help='Replace CCL junction decisions including independent blob creation/addition')
    ap.add_argument('--reference-ccl-scan', action='store_true',
                    help='Replace CCL scan including independent grouping and blob creation/addition')
    ap.add_argument('--reference-topography', action='store_true',
                    help='Replace three-level topography including independent scan and merging')
    ap.add_argument('--reference-kalman-setup', action='store_true',
                    help='Replace regional SNR selection and covariance initialization')
    ap.add_argument('--reference-backward-gates', action='store_true',
                    help='Replace backward border threshold and direction selection')
    ap.add_argument('--reference-history-line', action='store_true',
                    help='Replace history line setup and border coordinates')
    ap.add_argument('--reference-detection-report', action='store_true',
                    help='replace detector report field construction')
    ap.add_argument('--reference-detection-peak-com', action='store_true',
                    help='replace weighted centers of split blob peaks')
    ap.add_argument('--reference-detection-fill', action='store_true',
                    help='replace detector input report decisions')
    ap.add_argument('--reference-detection-fill-routing', action='store_true',
                    help='replace detector input traversal and dispatch')
    ap.add_argument('--reference-detection-sequence', action='store_true',
                    help='replace detector frame gaps and callback routing')
    ap.add_argument('--reference-region', action='store_true',
                    help='replace shared region selection')
    ap.add_argument('--reference-detection-match-input', action='store_true',
                    help='replace detector assignment coordinate preparation')
    ap.add_argument('--reference-feature-moments', action='store_true',
                    help='replace feature covariance scan and peak selection')
    ap.add_argument('--reference-feature-policy', action='store_true',
                    help='replace feature admission and segmentation policy')
    ap.add_argument('--reference-feature-routing', action='store_true',
                    help='replace feature traversal and rejected-label cleanup')
    ap.add_argument('--reference-detection-padding', action='store_true',
                    help='replace padded center recalculation')
    ap.add_argument('--reference-detection-palm-state', action='store_true',
                    help='replace palm state and map decay')
    ap.add_argument('--reference-detection-init', action='store_true',
                    help='replace per-frame detector initialization')
    ap.add_argument('--reference-ccl-policy', action='store_true',
                    help='replace CCL threshold setup and error policy')
    ap.add_argument('--reference-detection-suspension', action='store_true',
                    help='replace detection suspension behavior')
    ap.add_argument('--reference-detection-post-tracks', action='store_true',
                    help='replace detection post tracks behavior')
    ap.add_argument('--reference-close-blobs', action='store_true',
                    help='replace close blobs behavior')
    ap.add_argument('--reference-detection-postprocess', action='store_true',
                    help='replace detection postprocess behavior')
    ap.add_argument('--reference-detection-proximity', action='store_true',
                    help='replace detection proximity behavior')
    ap.add_argument('--reference-detection-proximity-flow', action='store_true',
                    help='replace detection proximity flow behavior')
    ap.add_argument('--reference-grip', action='store_true',
                    help='replace grip behavior')
    ap.add_argument('--reference-detection-pen-flow', action='store_true',
                    help='replace detection pen flow behavior')
    ap.add_argument('--reference-detection-pen-border', action='store_true',
                    help='replace detection pen border behavior')
    ap.add_argument('--reference-pen-learning', action='store_true',
                    help='replace pen learning behavior')
    ap.add_argument('--reference-pen-radial', action='store_true',
                    help='replace pen radial behavior')
    ap.add_argument('--reference-detection-process', action='store_true',
                    help='replace detection process behavior')
    ap.add_argument('--reference-manager-frame', action='store_true',
                    help='replace manager frame behavior')
    ap.add_argument('--reference-virtual-heat', action='store_true',
                    help='replace virtual heat behavior')
    ap.add_argument('--reference-tracking-init', action='store_true',
                    help='replace tracking init behavior')
    ap.add_argument('--reference-tracking-process', action='store_true',
                    help='replace tracking process behavior')
    ap.add_argument('--reference-tracking-input', action='store_true',
                    help='replace tracking input behavior')
    ap.add_argument('--reference-tracking-events', action='store_true',
                    help='replace tracking events behavior')
    ap.add_argument('--reference-coordinate-policy', action='store_true',
                    help='replace coordinate policy behavior')
    ap.add_argument('--reference-weak-reports', action='store_true',
                    help='replace weak reports behavior')
    ap.add_argument('--reference-offset-flow', action='store_true',
                    help='replace offset flow behavior')
    ap.add_argument('--reference-detected-flow', action='store_true',
                    help='replace detected flow behavior')
    ap.add_argument('--reference-tracking-flags', action='store_true',
                    help='replace tracking flags behavior')
    ap.add_argument('--reference-array-close', action='store_true',
                    help='replace array close behavior')
    ap.add_argument('--reference-os-report', action='store_true',
                    help='replace os report behavior')
    ap.add_argument('--reference-split-report', action='store_true',
                    help='replace split report behavior')
    ap.add_argument('--reference-gap-policy', action='store_true',
                    help='replace gap policy behavior')
    ap.add_argument('--reference-fast-split', action='store_true',
                    help='replace fast split behavior')
    ap.add_argument('--reference-false-split', action='store_true',
                    help='replace false split behavior')
    ap.add_argument('--reference-separation-groups', action='store_true',
                    help='replace separation groups behavior')
    ap.add_argument('--reference-match-candidates', action='store_true',
                    help='replace match candidates behavior')
    ap.add_argument('--reference-heat-stitch', action='store_true',
                    help='replace heat stitch behavior')
    ap.add_argument('--reference-raw-heat', action='store_true',
                    help='replace raw heat behavior')
    ap.add_argument('--reference-parser-state', action='store_true',
                    help='replace parser state behavior')
    ap.add_argument('--reference-firmware-blobs', action='store_true',
                    help='replace firmware blobs behavior')
    ap.add_argument('--reference-receive-flow', action='store_true',
                    help='replace receive flow behavior')
    ap.add_argument('--reference-section-dispatch', action='store_true',
                    help='replace section dispatch behavior')
    ap.add_argument('--reference-auxiliary-fields', action='store_true',
                    help='replace auxiliary fields behavior')
    ap.add_argument('--reference-host-packet', action='store_true',
                    help='replace host packet behavior')
    ap.add_argument('--reference-classification-flow', action='store_true',
                    help='replace blob classification traversal and row masks')
    ap.add_argument('--reference-detection-classify-input', action='store_true',
                    help='replace classifier input gates and candidate preparation')
    ap.add_argument('--reference-detection-classify-policy', action='store_true',
                    help='replace classifier application and final overrides')
    ap.add_argument('--reference-detection-classify-routing', action='store_true',
                    help='replace classifier traversal and callback routing')
    ap.add_argument('--reference-detection-relief', action='store_true',
                    help='replace relief-zone likelihood and rectangle updates')
    ap.add_argument('--reference-detection-palm-write', action='store_true',
                    help='replace standalone and inline palm-map writes')
    ap.add_argument('--reference-detection-cleaner', action='store_true',
                    help='replace uncertain-contact cleanup decisions')
    ap.add_argument('--reference-detection-inline-counters', action='store_true',
                    help='replace active inlined detection counters')
    ap.add_argument('--reference-detection-transition', action='store_true',
                    help='replace direct and historical detection class transitions')
    ap.add_argument('--reference-detection-palm-map', action='store_true',
                    help='replace detector palm-map coordinate lookup')
    ap.add_argument('--reference-detection-tap', action='store_true',
                    help='replace detector tap-history gates and aggregation')
    ap.add_argument('--reference-detection-unmatched', action='store_true',
                    help='replace detector unmatched-track decisions')
    ap.add_argument('--reference-detection-lifecycle', action='store_true',
                    help='replace detection status, type and counter updates')
    ap.add_argument('--reference-detection-track-open', action='store_true',
                    help='replace detection track admission and initialization')
    ap.add_argument('--reference-detection-otfc', action='store_true',
                    help='replace detection per-track force-OTFC policy')
    ap.add_argument('--reference-detection-track-update', action='store_true',
                    help='replace detection track statistics and history update')
    ap.add_argument('--reference-track-unmatched', action='store_true',
                    help='replace unmatched candidate decisions and array add routing')
    ap.add_argument('--reference-track-report-state', action='store_true',
                    help='replace eligibility, area and trailing report state')
    ap.add_argument('--reference-track-ingest', action='store_true',
                    help='replace report ingestion before motion processing')
    ap.add_argument('--reference-track-initialize', action='store_true',
                    help='replace track initialization fields and classification')
    ap.add_argument('--reference-track-open', action='store_true',
                    help='replace track admission, slot selection and array bookkeeping')
    ap.add_argument('--reference-match-policy', action='store_true',
                    help='replace single-finger match gates and routing')
    ap.add_argument('--reference-group-assignment', action='store_true',
                    help='replace separated-finger group assignment routing')
    ap.add_argument('--reference-assignment-apply', action='store_true',
                    help='replace detection assignment routing')
    ap.add_argument('--reference-assignment-solver', action='store_true',
                    help='Replace bounded Hungarian solver including deterministic tie order')
    ap.add_argument('--reference-assignment-cost', action='store_true',
                    help='Replace Hungarian coordinate quantization and cost matrix initialization')
    ap.add_argument('--reference-history-queue', action='store_true',
                    help='Replace history mode transitions and queue payload writes')
    ap.add_argument('--reference-history-preparation', action='store_true',
                    help='Replace history startup gates, border mask and interpolation math')
    ap.add_argument('--reference-prediction-apply', action='store_true',
                    help='Replace prediction application routing and track updates')
    ap.add_argument('--reference-backward-prediction', action='store_true',
                    help='Replace backward history policy and position consumption; retain native allocation')
    ap.add_argument('--reference-forward-prediction', action='store_true',
                    help='Replace forward edge candidate decision')
    ap.add_argument('--reference-kalman', action='store_true',
                    help='Replace velocity/SNR selection and per-axis Kalman gains')
    ap.add_argument('--reference-velocity', action='store_true',
                    help='Replace track motion/error and reported-position updates')
    ap.add_argument('--reference-jitter', action='store_true',
                    help='replace jitter state machine after stock region routing')
    ap.add_argument('--reference-match-limit', action='store_true',
                    help='replace matching-radius limits')
    ap.add_argument('--reference-track-filter-selection', action='store_true',
                    help='replace separation hysteresis and IIR parameter selection')
    ap.add_argument('--reference-track-filters', action='store_true',
                    help='replace size/IIR filters and movement/distance history')
    ap.add_argument('--reference-track-lifecycle', action='store_true',
                    help='replace status, missed-contact closure and irregular history')
    ap.add_argument('--reference-report', action='store_true',
                    help='replace tracker-to-reporter record conversion')
    ap.add_argument('--reference-shape', action='store_true',
                    help='Replace interior ellipse descriptor block (host-libm atan)')
    ap.add_argument('--reference-halo', action='store_true',
                    help='Replace halo initialization, meat expansion and two halo passes')
    ap.add_argument('--stitched', action='store_true',
                    help='Experimental stock stitching with fixed flat-open posture; not capture-time state')
    ap.add_argument('--stock-stitch-fallback', action='store_true',
                    help='Use native source classification and host buffering predicate (requires --stitched)')
    ap.add_argument('--descriptor', type=Path,
                    help='Read paired Android JSONL with descriptor-defined bundle splitting')
    args = ap.parse_args()
    if Path(args.output).exists():
        ap.error('output exists')
    if args.limit < 0:
        ap.error('limit must be nonnegative')
    if args.stock_stitch_fallback and not args.stitched:
        ap.error('--stock-stitch-fallback requires --stitched')
    descriptor = args.descriptor.read_bytes() if args.descriptor else None
    if descriptor is not None:
        # Validate the entire recording, including footer/loss, even for prefix runs.
        for _ in paired_records(args.capture, descriptor):
            pass
    r, core, projects = core_module.initialize_core(args.library)
    reference_geometry = None
    if args.reference_geometry:
        from reference_touch_geometry_hook import install_reference_touch_geometry
        reference_geometry = install_reference_touch_geometry(r)
    reference_stretch = None
    if args.reference_stretch:
        from reference_touch_stretch_hook import install_reference_touch_stretch
        reference_stretch = install_reference_touch_stretch(r)
    reference_radius_history = None
    if args.reference_radius_history:
        from reference_touch_radius_history_hook import install_reference_touch_radius_history
        reference_radius_history = install_reference_touch_radius_history(r)
    reference_blob_radius = None
    if args.reference_blob_radius:
        from reference_touch_blob_radius_hook import install_reference_touch_blob_radius
        reference_blob_radius = install_reference_touch_blob_radius(r)
    reference_border = None
    if args.reference_border:
        from reference_touch_border_hook import install_reference_touch_border
        reference_border = install_reference_touch_border(r)
    reference_likelihood = None
    if args.reference_likelihood:
        from reference_touch_likelihood_hook import install_reference_touch_likelihood
        reference_likelihood = install_reference_touch_likelihood(r)
    reference_thumb = None
    if args.reference_thumb:
        from reference_touch_thumb_hook import install_reference_touch_thumb
        reference_thumb = install_reference_touch_thumb(r)
    reference_classifier_input = None
    if args.reference_classifier_input:
        from reference_touch_classifier_input_hook import install_reference_touch_classifier_input
        reference_classifier_input = install_reference_touch_classifier_input(r)
    reference_classifier_tree = None
    if args.reference_classifier_tree:
        from reference_touch_classifier_tree_hook import install_reference_touch_classifier_tree
        reference_classifier_tree = install_reference_touch_classifier_tree(r)
    reference_blob_moments = None
    if args.reference_blob_moments:
        from reference_touch_blob_moments_hook import install_reference_touch_blob_moments
        reference_blob_moments = install_reference_touch_blob_moments(r)
    reference_blob_labels = None
    if args.reference_blob_labels:
        from reference_touch_blob_labels_hook import install_reference_touch_blob_labels
        reference_blob_labels = install_reference_touch_blob_labels(r)
    reference_peak_saddle = None
    if args.reference_peak_saddle:
        from reference_touch_peak_saddle_hook import install_reference_touch_peak_saddle
        reference_peak_saddle = install_reference_touch_peak_saddle(r)
    reference_long_saddle = None
    if args.reference_long_saddle:
        from reference_touch_long_saddle_hook import install_reference_touch_long_saddle
        reference_long_saddle = install_reference_touch_long_saddle(r)
    reference_peak_detection = None
    if args.reference_peak_detection:
        from reference_touch_peak_detection_hook import install_reference_touch_peak_detection
        reference_peak_detection = install_reference_touch_peak_detection(r)
    reference_cell_grouping = None
    if args.reference_cell_grouping:
        from reference_touch_cell_grouping_hook import install_reference_touch_cell_grouping
        reference_cell_grouping = install_reference_touch_cell_grouping(r)
    reference_ccl_scan = None
    if args.reference_ccl_scan:
        from reference_touch_ccl_scan_hook import install_reference_touch_ccl_scan
        reference_ccl_scan = install_reference_touch_ccl_scan(r)
    reference_topography = None
    if args.reference_topography:
        from reference_touch_topography_hook import install_reference_touch_topography
        reference_topography = install_reference_touch_topography(r)
    reference_halo = None
    if args.reference_halo:
        from reference_touch_halo_hook import install_reference_touch_halo
        reference_halo = install_reference_touch_halo(r)
    reference_shape = None
    if args.reference_shape:
        from reference_touch_shape_hook import install_reference_touch_shape
        reference_shape = install_reference_touch_shape(r)
    reference_report = None
    if args.reference_report:
        from reference_touch_report_hook import install_reference_touch_report
        reference_report = install_reference_touch_report(r)
    reference_track_lifecycle = None
    if args.reference_track_lifecycle:
        from reference_touch_track_lifecycle_hook import install_reference_touch_track_lifecycle
        reference_track_lifecycle = install_reference_touch_track_lifecycle(r)
    reference_track_filters = None
    if args.reference_track_filters:
        from reference_touch_track_filters_hook import install_reference_touch_track_filters
        reference_track_filters = install_reference_touch_track_filters(r)
    reference_track_filter_selection = None
    if args.reference_track_filter_selection:
        from reference_touch_track_filter_selection_hook import install_reference_touch_track_filter_selection
        reference_track_filter_selection = install_reference_touch_track_filter_selection(r)
    reference_match_limit = None
    if args.reference_match_limit:
        from reference_touch_match_limit_hook import install_reference_touch_match_limit
        reference_match_limit = install_reference_touch_match_limit(r)
    reference_kalman_setup = None
    if args.reference_kalman_setup:
        from reference_touch_kalman_setup_hook import install_reference_touch_kalman_setup
        reference_kalman_setup = install_reference_touch_kalman_setup(r)
    reference_backward_gates = None
    if args.reference_backward_gates:
        from reference_touch_backward_gates_hook import install_reference_touch_backward_gates
        reference_backward_gates = install_reference_touch_backward_gates(r)
    reference_history_line = None
    if args.reference_history_line:
        from reference_touch_history_line_hook import install_reference_touch_history_line
        reference_history_line = install_reference_touch_history_line(r)
    reference_detection_report = None
    if args.reference_detection_report:
        from reference_touch_detection_report_hook import install_reference_touch_detection_report
        reference_detection_report = install_reference_touch_detection_report(r)
    reference_detection_peak_com = None
    if args.reference_detection_peak_com:
        from reference_touch_detection_peak_com_hook import install_reference_touch_detection_peak_com
        reference_detection_peak_com = install_reference_touch_detection_peak_com(r)
    reference_detection_fill = None
    if args.reference_detection_fill:
        from reference_touch_detection_fill_hook import install_reference_touch_detection_fill
        reference_detection_fill = install_reference_touch_detection_fill(r)
    reference_detection_fill_routing = None
    if args.reference_detection_fill_routing:
        from reference_touch_detection_fill_routing_hook import install_reference_touch_detection_fill_routing
        reference_detection_fill_routing = install_reference_touch_detection_fill_routing(r)
    reference_detection_sequence = None
    if args.reference_detection_sequence:
        from reference_touch_detection_sequence_hook import install_reference_touch_detection_sequence
        reference_detection_sequence = install_reference_touch_detection_sequence(r)
    reference_region = None
    if args.reference_region:
        from reference_touch_region_hook import install_reference_touch_region
        reference_region = install_reference_touch_region(r)
    reference_detection_match_input = None
    if args.reference_detection_match_input:
        from reference_touch_detection_match_input_hook import install_reference_touch_detection_match_input
        reference_detection_match_input = install_reference_touch_detection_match_input(r)
    reference_feature_moments = None
    if args.reference_feature_moments:
        from reference_touch_feature_moments_hook import install_reference_touch_feature_moments
        reference_feature_moments = install_reference_touch_feature_moments(r)
    reference_feature_policy = None
    if args.reference_feature_policy:
        from reference_touch_feature_policy_hook import install_reference_touch_feature_policy
        reference_feature_policy = install_reference_touch_feature_policy(r)
    reference_feature_routing = None
    if args.reference_feature_routing:
        from reference_touch_feature_routing_hook import install_reference_touch_feature_routing
        reference_feature_routing = install_reference_touch_feature_routing(r)
    reference_detection_padding = None
    if args.reference_detection_padding:
        from reference_touch_detection_padding_hook import install_reference_touch_detection_padding
        reference_detection_padding = install_reference_touch_detection_padding(r)
    reference_detection_palm_state = None
    if args.reference_detection_palm_state:
        from reference_touch_detection_palm_state_hook import install_reference_touch_detection_palm_state
        reference_detection_palm_state = install_reference_touch_detection_palm_state(r)
    reference_detection_init = None
    if args.reference_detection_init:
        from reference_touch_detection_init_hook import install_reference_touch_detection_init
        reference_detection_init = install_reference_touch_detection_init(r)
    reference_ccl_policy = None
    if args.reference_ccl_policy:
        from reference_touch_ccl_policy_hook import install_reference_touch_ccl_policy
        reference_ccl_policy = install_reference_touch_ccl_policy(r)
    reference_detection_suspension = None
    if args.reference_detection_suspension:
        from reference_touch_detection_suspension_hook import install_reference_touch_detection_suspension
        reference_detection_suspension = install_reference_touch_detection_suspension(r)
    reference_detection_post_tracks = None
    if args.reference_detection_post_tracks:
        from reference_touch_detection_post_tracks_hook import install_reference_touch_detection_post_tracks
        reference_detection_post_tracks = install_reference_touch_detection_post_tracks(r)
    reference_close_blobs = None
    if args.reference_close_blobs:
        from reference_touch_close_blobs_hook import install_reference_touch_close_blobs
        reference_close_blobs = install_reference_touch_close_blobs(r)
    reference_detection_postprocess = None
    if args.reference_detection_postprocess:
        from reference_touch_detection_postprocess_hook import install_reference_touch_detection_postprocess
        reference_detection_postprocess = install_reference_touch_detection_postprocess(r)
    reference_detection_proximity = None
    if args.reference_detection_proximity:
        from reference_touch_detection_proximity_hook import install_reference_touch_detection_proximity
        reference_detection_proximity = install_reference_touch_detection_proximity(r)
    reference_detection_proximity_flow = None
    if args.reference_detection_proximity_flow:
        from reference_touch_detection_proximity_flow_hook import install_reference_touch_detection_proximity_flow
        reference_detection_proximity_flow = install_reference_touch_detection_proximity_flow(r)
    reference_grip = None
    if args.reference_grip:
        from reference_touch_grip_hook import install_reference_touch_grip
        reference_grip = install_reference_touch_grip(r)
    reference_detection_pen_flow = None
    if args.reference_detection_pen_flow:
        from reference_touch_detection_pen_flow_hook import install_reference_touch_detection_pen_flow
        reference_detection_pen_flow = install_reference_touch_detection_pen_flow(r)
    reference_detection_pen_border = None
    if args.reference_detection_pen_border:
        from reference_touch_detection_pen_border_hook import install_reference_touch_detection_pen_border
        reference_detection_pen_border = install_reference_touch_detection_pen_border(r)
    reference_pen_learning = None
    if args.reference_pen_learning:
        from reference_touch_pen_learning_hook import install_reference_touch_pen_learning
        reference_pen_learning = install_reference_touch_pen_learning(r)
    reference_pen_radial = None
    if args.reference_pen_radial:
        from reference_touch_pen_radial_hook import install_reference_touch_pen_radial
        reference_pen_radial = install_reference_touch_pen_radial(r)
    reference_detection_process = None
    if args.reference_detection_process:
        from reference_touch_detection_process_hook import install_reference_touch_detection_process
        reference_detection_process = install_reference_touch_detection_process(r)
    reference_manager_frame = None
    if args.reference_manager_frame:
        from reference_touch_manager_frame_hook import install_reference_touch_manager_frame
        reference_manager_frame = install_reference_touch_manager_frame(r)
    reference_virtual_heat = None
    if args.reference_virtual_heat:
        from reference_touch_virtual_heat_hook import install_reference_touch_virtual_heat
        reference_virtual_heat = install_reference_touch_virtual_heat(r)
    reference_tracking_init = None
    if args.reference_tracking_init:
        from reference_touch_tracking_init_hook import install_reference_touch_tracking_init
        reference_tracking_init = install_reference_touch_tracking_init(r)
    reference_tracking_process = None
    if args.reference_tracking_process:
        from reference_touch_tracking_process_hook import install_reference_touch_tracking_process
        reference_tracking_process = install_reference_touch_tracking_process(r)
    reference_tracking_input = None
    if args.reference_tracking_input:
        from reference_touch_tracking_input_hook import install_reference_touch_tracking_input
        reference_tracking_input = install_reference_touch_tracking_input(r)
    reference_tracking_events = None
    if args.reference_tracking_events:
        from reference_touch_tracking_events_hook import install_reference_touch_tracking_events
        reference_tracking_events = install_reference_touch_tracking_events(r)
    reference_coordinate_policy = None
    if args.reference_coordinate_policy:
        from reference_touch_coordinate_policy_hook import install_reference_touch_coordinate_policy
        reference_coordinate_policy = install_reference_touch_coordinate_policy(r)
    reference_weak_reports = None
    if args.reference_weak_reports:
        from reference_touch_weak_reports_hook import install_reference_touch_weak_reports
        reference_weak_reports = install_reference_touch_weak_reports(r)
    reference_offset_flow = None
    if args.reference_offset_flow:
        from reference_touch_offset_flow_hook import install_reference_touch_offset_flow
        reference_offset_flow = install_reference_touch_offset_flow(r)
    reference_detected_flow = None
    if args.reference_detected_flow:
        from reference_touch_detected_flow_hook import install_reference_touch_detected_flow
        reference_detected_flow = install_reference_touch_detected_flow(r)
    reference_tracking_flags = None
    if args.reference_tracking_flags:
        from reference_touch_tracking_flags_hook import install_reference_touch_tracking_flags
        reference_tracking_flags = install_reference_touch_tracking_flags(r)
    reference_array_close = None
    if args.reference_array_close:
        from reference_touch_array_close_hook import install_reference_touch_array_close
        reference_array_close = install_reference_touch_array_close(r)
    reference_os_report = None
    if args.reference_os_report:
        from reference_touch_os_report_hook import install_reference_touch_os_report
        reference_os_report = install_reference_touch_os_report(r)
    reference_split_report = None
    if args.reference_split_report:
        from reference_touch_split_report_hook import install_reference_touch_split_report
        reference_split_report = install_reference_touch_split_report(r)
    reference_gap_policy = None
    if args.reference_gap_policy:
        from reference_touch_gap_policy_hook import install_reference_touch_gap_policy
        reference_gap_policy = install_reference_touch_gap_policy(r)
    reference_fast_split = None
    if args.reference_fast_split:
        from reference_touch_fast_split_hook import install_reference_touch_fast_split
        reference_fast_split = install_reference_touch_fast_split(r)
    reference_false_split = None
    if args.reference_false_split:
        from reference_touch_false_split_hook import install_reference_touch_false_split
        reference_false_split = install_reference_touch_false_split(r)
    reference_separation_groups = None
    if args.reference_separation_groups:
        from reference_touch_separation_groups_hook import install_reference_touch_separation_groups
        reference_separation_groups = install_reference_touch_separation_groups(r)
    reference_match_candidates = None
    if args.reference_match_candidates:
        from reference_touch_match_candidates_hook import install_reference_touch_match_candidates
        reference_match_candidates = install_reference_touch_match_candidates(r)
    reference_heat_stitch = None
    if args.reference_heat_stitch:
        from reference_touch_heat_stitch_hook import install_reference_touch_heat_stitch
        reference_heat_stitch = install_reference_touch_heat_stitch(r)
    reference_raw_heat = None
    if args.reference_raw_heat:
        from reference_touch_raw_heat_hook import install_reference_touch_raw_heat
        reference_raw_heat = install_reference_touch_raw_heat(r)
    reference_parser_state = None
    if args.reference_parser_state:
        from reference_touch_parser_state_hook import install_reference_touch_parser_state
        reference_parser_state = install_reference_touch_parser_state(r)
    reference_firmware_blobs = None
    if args.reference_firmware_blobs:
        from reference_touch_firmware_blobs_hook import install_reference_touch_firmware_blobs
        reference_firmware_blobs = install_reference_touch_firmware_blobs(r)
    reference_receive_flow = None
    if args.reference_receive_flow:
        from reference_touch_receive_flow_hook import install_reference_touch_receive_flow
        reference_receive_flow = install_reference_touch_receive_flow(r)
    reference_section_dispatch = None
    if args.reference_section_dispatch:
        from reference_touch_section_dispatch_hook import install_reference_touch_section_dispatch
        reference_section_dispatch = install_reference_touch_section_dispatch(r)
    reference_auxiliary_fields = None
    if args.reference_auxiliary_fields:
        from reference_touch_auxiliary_fields_hook import install_reference_touch_auxiliary_fields
        reference_auxiliary_fields = install_reference_touch_auxiliary_fields(r)
    reference_host_packet = None
    if args.reference_host_packet:
        from reference_touch_host_packet_hook import install_reference_touch_host_packet
        reference_host_packet = install_reference_touch_host_packet(r)
    reference_classification_flow = None
    if args.reference_classification_flow:
        from reference_touch_classification_flow_hook import install_reference_touch_classification_flow
        reference_classification_flow = install_reference_touch_classification_flow(r)
    reference_detection_classify_input = None
    if args.reference_detection_classify_input:
        from reference_touch_detection_classify_input_hook import install_reference_touch_detection_classify_input
        reference_detection_classify_input = install_reference_touch_detection_classify_input(r)
    reference_detection_classify_policy = None
    if args.reference_detection_classify_policy:
        from reference_touch_detection_classify_policy_hook import install_reference_touch_detection_classify_policy
        reference_detection_classify_policy = install_reference_touch_detection_classify_policy(r)
    reference_detection_classify_routing = None
    if args.reference_detection_classify_routing:
        from reference_touch_detection_classify_routing_hook import install_reference_touch_detection_classify_routing
        reference_detection_classify_routing = install_reference_touch_detection_classify_routing(r)
    reference_detection_relief = None
    if args.reference_detection_relief:
        from reference_touch_detection_relief_hook import install_reference_touch_detection_relief
        reference_detection_relief = install_reference_touch_detection_relief(r)
    reference_detection_palm_write = None
    if args.reference_detection_palm_write:
        from reference_touch_detection_palm_write_hook import install_reference_touch_detection_palm_write
        reference_detection_palm_write = install_reference_touch_detection_palm_write(r)
    reference_detection_cleaner = None
    if args.reference_detection_cleaner:
        from reference_touch_detection_cleaner_hook import install_reference_touch_detection_cleaner
        reference_detection_cleaner = install_reference_touch_detection_cleaner(r)
    reference_detection_inline_counters = None
    if args.reference_detection_inline_counters:
        from reference_touch_detection_inline_counters_hook import install_reference_touch_detection_inline_counters
        reference_detection_inline_counters = install_reference_touch_detection_inline_counters(r)
    reference_detection_transition = None
    if args.reference_detection_transition:
        from reference_touch_detection_transition_hook import install_reference_touch_detection_transition
        reference_detection_transition = install_reference_touch_detection_transition(r)
    reference_detection_palm_map = None
    if args.reference_detection_palm_map:
        from reference_touch_detection_palm_map_hook import install_reference_touch_detection_palm_map
        reference_detection_palm_map = install_reference_touch_detection_palm_map(r)
    reference_detection_tap = None
    if args.reference_detection_tap:
        from reference_touch_detection_tap_hook import install_reference_touch_detection_tap
        reference_detection_tap = install_reference_touch_detection_tap(r)
    reference_detection_unmatched = None
    if args.reference_detection_unmatched:
        from reference_touch_detection_unmatched_hook import install_reference_touch_detection_unmatched
        reference_detection_unmatched = install_reference_touch_detection_unmatched(r)
    reference_detection_lifecycle = None
    if args.reference_detection_lifecycle:
        from reference_touch_detection_lifecycle_hook import install_reference_touch_detection_lifecycle
        reference_detection_lifecycle = install_reference_touch_detection_lifecycle(r)
    reference_detection_track_open = None
    if args.reference_detection_track_open:
        from reference_touch_detection_track_open_hook import install_reference_touch_detection_track_open
        reference_detection_track_open = install_reference_touch_detection_track_open(r)
    reference_detection_otfc = None
    if args.reference_detection_otfc:
        from reference_touch_detection_otfc_hook import install_reference_touch_detection_otfc
        reference_detection_otfc = install_reference_touch_detection_otfc(r)
    reference_detection_track_update = None
    if args.reference_detection_track_update:
        from reference_touch_detection_track_update_hook import install_reference_touch_detection_track_update
        reference_detection_track_update = install_reference_touch_detection_track_update(r)
    reference_track_unmatched = None
    if args.reference_track_unmatched:
        from reference_touch_track_unmatched_hook import install_reference_touch_track_unmatched
        reference_track_unmatched = install_reference_touch_track_unmatched(r)
    reference_track_report_state = None
    if args.reference_track_report_state:
        from reference_touch_track_report_state_hook import install_reference_touch_track_report_state
        reference_track_report_state = install_reference_touch_track_report_state(r)
    reference_track_ingest = None
    if args.reference_track_ingest:
        from reference_touch_track_ingest_hook import install_reference_touch_track_ingest
        reference_track_ingest = install_reference_touch_track_ingest(r)
    reference_track_initialize = None
    if args.reference_track_initialize:
        from reference_touch_track_initialize_hook import install_reference_touch_track_initialize
        reference_track_initialize = install_reference_touch_track_initialize(r)
    reference_track_open = None
    if args.reference_track_open:
        from reference_touch_track_open_hook import install_reference_touch_track_open
        reference_track_open = install_reference_touch_track_open(r)
    reference_match_policy = None
    if args.reference_match_policy:
        from reference_touch_match_policy_hook import install_reference_touch_match_policy
        reference_match_policy = install_reference_touch_match_policy(r)
    reference_group_assignment = None
    if args.reference_group_assignment:
        from reference_touch_group_assignment_hook import install_reference_touch_group_assignment
        reference_group_assignment = install_reference_touch_group_assignment(r)
    reference_assignment_apply = None
    if args.reference_assignment_apply:
        from reference_touch_assignment_apply_hook import install_reference_touch_assignment_apply
        reference_assignment_apply = install_reference_touch_assignment_apply(r)
    reference_assignment_solver = None
    if args.reference_assignment_solver:
        from reference_touch_assignment_solver_hook import install_reference_touch_assignment_solver
        reference_assignment_solver = install_reference_touch_assignment_solver(r)
    reference_assignment_cost = None
    if args.reference_assignment_cost:
        from reference_touch_assignment_cost_hook import install_reference_touch_assignment_cost
        reference_assignment_cost = install_reference_touch_assignment_cost(r)
    reference_history_queue = None
    if args.reference_history_queue:
        from reference_touch_history_queue_hook import install_reference_touch_history_queue
        reference_history_queue = install_reference_touch_history_queue(r)
    reference_history_preparation = None
    if args.reference_history_preparation:
        from reference_touch_history_preparation_hook import install_reference_touch_history_preparation
        reference_history_preparation = install_reference_touch_history_preparation(r)
    reference_prediction_apply = None
    if args.reference_prediction_apply:
        from reference_touch_prediction_apply_hook import install_reference_touch_prediction_apply
        reference_prediction_apply = install_reference_touch_prediction_apply(r)
    reference_backward_prediction = None
    if args.reference_backward_prediction:
        from reference_touch_backward_prediction_hook import install_reference_touch_backward_prediction
        reference_backward_prediction = install_reference_touch_backward_prediction(r)
    reference_forward_prediction = None
    if args.reference_forward_prediction:
        from reference_touch_forward_prediction_hook import install_reference_touch_forward_prediction
        reference_forward_prediction = install_reference_touch_forward_prediction(r)
    reference_kalman = None
    if args.reference_kalman:
        from reference_touch_kalman_hook import install_reference_touch_kalman
        reference_kalman = install_reference_touch_kalman(r)
    reference_velocity = None
    if args.reference_velocity:
        from reference_touch_velocity_hook import install_reference_touch_velocity
        reference_velocity = install_reference_touch_velocity(r)
    reference_jitter = None
    if args.reference_jitter:
        from reference_touch_jitter_hook import install_reference_touch_jitter
        reference_jitter = install_reference_touch_jitter(r)
    stages = Counter()
    if args.trace_stages:
        entries = {0x337d0c: 'ParseFullFrame', 0x349d60: 'ProcessReceiveMessage',
                   0x5d07bc: 'ProcessFrame', 0x5d982c: 'ProcessTouch',
                   0x5d9e64: 'CclLogic', 0x5da0a0: 'FeatureExtraction',
                   0x5da890: 'Classification', 0x5daa38: 'TouchDetectionTracking',
                   0x5dbca4: 'SetBlobRadius', 0x5e7cf8: 'SetTrackRadius',
                   0x5e3704: 'CalculateBlobRadius', 0x5e027c: 'CopyBlobToFingerInput',
                   0x5db5cc: 'RunCcl', 0x5db720: 'MergeSameBlobsData',
                   0x5e3830: 'MergePeaksByShortSaddle', 0x5e3a18: 'MergePeaksByLongSaddle',
                   0x5e3d28: 'RunTopographySegmentationFeature',
                   0x5c1480: 'RunTrackingProcess', 0x395b60: 'Reporter.SendTouchReports',
                   0x2d99d4: 'HeatAdaptorEos.SendTouchReports'}
        def count_stage(uc, address, size, unused):
            stages[entries[address]] += 1
        for address in entries:
            r.uc.hook_add(UC_HOOK_CODE, count_stage, begin=address, end=address)
    parser = r.alloc(0x7000)
    r.call(0x33c1d0, parser)
    r.call(0x33c1ec, parser, r.alloc(16))
    print('Parser initialized', flush=True)
    raw = r.alloc(4096)
    logic, parsed = r.alloc(0x2c760), r.alloc(16)
    infos = [logic + i*0xecec for i in range(2)]
    for info in infos:
        # Stock host initializes the telemetry vector before auxiliary dispatch.
        r.call(0x335304, logic, info)
    feedback, output, campo = r.alloc(32), r.alloc(16), r.alloc(32)
    # Model missing persistent preference: stock Init keeps touch reporting enabled.
    storage, storage_vt, shared = r.alloc(16), r.alloc(24), r.alloc(16)
    r.write(storage, '<Q', storage_vt)
    r.callbacks['research_storage_read_missing'] = lambda *a: 1
    r.write(storage_vt+16, '<Q', r._external_address('research_storage_read_missing'))
    r.write(shared, '<QQ', storage, 0)
    reporter, adaptor, adaptor_vt = r.alloc(0x600), r.alloc(32), r.alloc(32)
    r.write(adaptor, '<Q', adaptor_vt)
    batches = []
    def receive(this, pointer, count, *unused):
        if count > 20:
            raise RuntimeError(f'Unexpected contact count {count}')
        batch = []
        for i in range(count):
            b = bytes(r.uc.mem_read(pointer+i*31, 31))
            cid, state = struct.unpack_from('<HB', b, 2)
            x, y, sx, sy, angle = struct.unpack_from('<iiiiH', b, 5)
            batch.append(dict(id=cid, state=state, x=x, y=y,
                              size_x=sx, size_y=sy, angle_degrees=angle))
        batches.append(batch)
        return 0
    service, service_vt = r.alloc(8), r.alloc(48)
    r.write(service, '<Q', service_vt)
    r.callbacks['research_receive_touch_reports'] = receive
    r.write(service_vt+40, '<Q', r._external_address('research_receive_touch_reports'))
    r.write(adaptor_vt+24, '<Q', 0x2d99d4)
    r.call(0x2d4678, adaptor, service)
    r.call(0x2d4680, adaptor)
    r.call(0x3925e4, reporter, adaptor, shared)
    posture = r.symbol('_ZZN14PostureManager8InstanceEvE9mInstance')
    r.write(r.symbol('_ZGVZN14PostureManager8InstanceEvE9mInstance'), '<B', 1)
    r.write(posture+8, '<BB', 1, 1)  # both screens enabled; separate topologies
    if args.stitched:
        r.write(posture, '<II', 2, 1)  # current topology, left physical region
        r.write(posture+0x20, '<B', 1)
        r.write(posture+0x24, '<I', 180)
        r.write(posture+0x30, '<I', 420)
    devices = [r.alloc(16), r.alloc(16)]
    for region, dev in enumerate(devices):
        r.write(dev, '<B3xIQ', region+1, 2-region, 0)
        r.write(posture+16+region*8, '<Q', dev)
    n = 0
    counts = Counter()
    rows = []
    pending = None
    # Isolated native lookup object; do not reset the core's live singleton.
    source_lookup = r.alloc(0x30)
    r.call(0x5ccacc, source_lookup)
    source = paired_records(args.capture, descriptor) if descriptor is not None else records(args.capture)
    for ns, frame in source:
        if not frame or frame[0] not in TOUCH_REPORT_REGIONS:
            counts['skipped_nonheat_records'] += 1
            continue
        if not 10 <= len(frame) <= 4096:
            raise ValueError(f'Unexpected heat report length {len(frame)}')
        heat_offset, (aux_offset, aux_size) = heat_sections(frame)
        region = TOUCH_REPORT_REGIONS[frame[0]]  # service attaches right first, left second
        info = infos[region]
        r.uc.mem_write(raw, frame)
        r.write(parsed, '<QI', 0, 0)
        heat = 0
        if heat_offset is not None:
            status = r.call(0x337d0c, logic, raw+heat_offset, region, parsed, parsed+8)
            heat, size = r.read(parsed, '<QI')
            if (status, heat, size) != (0, raw+heat_offset+16, 630):
                raise RuntimeError('Unexpected ParseFullFrame result')
        scan = struct.unpack_from('<H', frame, 1)[0]
        r.write(info+0x215c, '<I', scan)
        r.call(0x349d60, parser, aux_size, raw+aux_offset, heat, info, region)
        error = r.read(parser+12, '<I')[0]
        if error:
            raise RuntimeError(f'Parser error {error} on frame {n}')
        if heat_offset is None:
            counts['auxiliary_only_reports'] += 1
            forced = r.read(info+2, '<B')[0] or r.read(info+0x12, '<B')[0]
            if forced and not args.stock_stitch_fallback:
                raise RuntimeError('Auxiliary-only report requests unmodeled forced touch pass')
            if not forced:
                continue
            counts['auxiliary_forced_passes'] += 1
        r.write(info+0x2160, '<I', region)
        topology = 2 if args.stitched else region
        r.write(info+0xd930, '<I', topology)
        if args.stitched:
            if not r.read(info, '<B')[0]:
                raise RuntimeError('Unmodeled disabled touch processing in stitched replay')
            counts['heat_reports_before_stitch'] += 1
            if pending is not None:
                saved_region, saved_header, saved_body = pending
                if saved_body[0xd80c-0x215c:0xd80e-0x215c] == bytes(r.uc.mem_read(info+0xd80c, 2)):
                    r.uc.mem_write(infos[saved_region], saved_header)
                    r.uc.mem_write(infos[saved_region]+0x215c, saved_body)
                    counts['pending_restored'] += 1
                pending = None
            valid = r.call(0x350b00, parser, logic)
            if not valid & 1:
                has_heat = r.read(info+0xd0e4, '<B')[0]
                should_buffer = True
                if args.stock_stitch_fallback:
                    state = r.read(info+0xd80e, '<B')[0]
                    if state >= 6:
                        raise RuntimeError('Source lookup outside recovered six-entry table')
                    source_kind = r.call(0x5cca88, source_lookup, state)
                    counts[f'invalid_stitch_source_{source_kind}'] += 1
                    should_buffer = source_kind != 1 and (
                        not r.read(info+0xd815, '<B')[0]
                        or not r.read(info+0xd810, '<I')[0] or has_heat)
                elif not has_heat:
                    raise RuntimeError('Unmodeled no-heat stitching fallback')
                if should_buffer:
                    pending = (region, bytes(r.uc.mem_read(info, 0x2144)),
                               bytes(r.uc.mem_read(info+0x215c, 0xcb90)))
                    counts['stitch_waits'] += 1
                    continue
                counts['unstitched_fallback_frames'] += 1
            else:
                selected = r.call(0x351888, parser, logic)
                if selected not in (0, 1):
                    raise RuntimeError('Unexpected stitched source region')
                info = infos[selected]
                counts['stitched_frames'] += 1
            r.call(0x3925c8, posture, info+0xd940, info+0xd944, info+0xd946)
        r.uc.mem_write(feedback, bytes(32))
        result = r.call(0x5d07bc, core+topology*0x19770, feedback, info+0x2164, output, campo)
        if result & 0xffffffff:
            raise RuntimeError(f'Core error {result:#x} on frame {n}')
        batches.clear()
        r.call(0x395b60, reporter, output, topology, region, ns)
        row = dict(frame=n, timestamp_ns=ns, scan_time=scan, region=region,
                   tracker_count=r.read(r.read(output, '<Q')[0], '<B')[0], batches=list(batches))
        rows.append(row)
        counts['frames'] += 1
        counts['reported_contacts'] += sum(len(batch) for batch in batches)
        for batch in batches:
            for contact in batch:
                counts[f'state_{contact["state"]}'] += 1
        if n % 100 == 0:
            print('Progress', n, dict(counts), flush=True)
        n += 1
        if args.limit and n >= args.limit:
            break
    Path(args.output).write_text(json.dumps(dict(
        assumptions=['stored Zeta', 'neutral panel alignment', 'zero pen/posture inputs',
                     'both screens on',
                     'experimental stitched flat-open topology' if args.stitched else 'separate panel topologies',
                     'missing reporting preference'],
        pending_stitch_frame=pending is not None,
        stock_stitch_fallback=args.stock_stitch_fallback,
        reference_geometry=reference_geometry,
        reference_stretch=reference_stretch,
        reference_radius_history=reference_radius_history,
        reference_blob_radius=reference_blob_radius,
        reference_border=reference_border,
        reference_likelihood=reference_likelihood,
        reference_thumb=reference_thumb,
        reference_classifier_input=reference_classifier_input,
        reference_classifier_tree=reference_classifier_tree,
        reference_blob_moments=reference_blob_moments,
        reference_blob_labels=reference_blob_labels,
        reference_peak_saddle=reference_peak_saddle,
        reference_long_saddle=reference_long_saddle,
        reference_peak_detection=reference_peak_detection,
        reference_cell_grouping=reference_cell_grouping,
        reference_ccl_scan=reference_ccl_scan,
        reference_topography=reference_topography,
        reference_halo=reference_halo,
        reference_shape=reference_shape,
        reference_report=reference_report,
        reference_track_lifecycle=reference_track_lifecycle,
        reference_track_filters=reference_track_filters,
        reference_track_filter_selection=reference_track_filter_selection,
        reference_match_limit=reference_match_limit,
        reference_jitter=reference_jitter,
        reference_velocity=reference_velocity,
        reference_kalman=reference_kalman,
        reference_kalman_setup=reference_kalman_setup,
        reference_forward_prediction=reference_forward_prediction,
        reference_backward_prediction=reference_backward_prediction,
        reference_backward_gates=reference_backward_gates,
        reference_history_line=reference_history_line,
        reference_history_preparation=reference_history_preparation,
        reference_history_queue=reference_history_queue,
        reference_assignment_cost=reference_assignment_cost,
        reference_assignment_solver=reference_assignment_solver,
        reference_assignment_apply=reference_assignment_apply,
        reference_group_assignment=reference_group_assignment,
        reference_match_policy=reference_match_policy,
        reference_track_open=reference_track_open,
        reference_track_initialize=reference_track_initialize,
        reference_track_ingest=reference_track_ingest,
        reference_track_report_state=reference_track_report_state,
        reference_track_unmatched=reference_track_unmatched,
        reference_detection_track_update=reference_detection_track_update,
        reference_detection_otfc=reference_detection_otfc,
        reference_detection_track_open=reference_detection_track_open,
        reference_detection_lifecycle=reference_detection_lifecycle,
        reference_detection_unmatched=reference_detection_unmatched,
        reference_detection_tap=reference_detection_tap,
        reference_detection_palm_map=reference_detection_palm_map,
        reference_detection_transition=reference_detection_transition,
        reference_detection_inline_counters=reference_detection_inline_counters,
        reference_detection_cleaner=reference_detection_cleaner,
        reference_detection_palm_write=reference_detection_palm_write,
        reference_detection_relief=reference_detection_relief,
        reference_detection_classify_routing=reference_detection_classify_routing,
        reference_detection_classify_policy=reference_detection_classify_policy,
        reference_detection_report=reference_detection_report,
        reference_detection_peak_com=reference_detection_peak_com,
        reference_detection_fill=reference_detection_fill,
        reference_detection_fill_routing=reference_detection_fill_routing,
        reference_detection_sequence=reference_detection_sequence,
        reference_region=reference_region,
        reference_detection_match_input=reference_detection_match_input,
        reference_feature_moments=reference_feature_moments,
        reference_feature_policy=reference_feature_policy,
        reference_feature_routing=reference_feature_routing,
        reference_detection_padding=reference_detection_padding,
        reference_detection_palm_state=reference_detection_palm_state,
        reference_detection_init=reference_detection_init,
        reference_ccl_policy=reference_ccl_policy,
        reference_classification_flow=reference_classification_flow,
        reference_coordinate_policy=reference_coordinate_policy,
        reference_weak_reports=reference_weak_reports,
        reference_offset_flow=reference_offset_flow,
        reference_tracking_flags=reference_tracking_flags,
        reference_array_close=reference_array_close,
        reference_os_report=reference_os_report,
        reference_split_report=reference_split_report,
        reference_gap_policy=reference_gap_policy,
        reference_fast_split=reference_fast_split,
        reference_false_split=reference_false_split,
        reference_separation_groups=reference_separation_groups,
        reference_match_candidates=reference_match_candidates,
        reference_heat_stitch=reference_heat_stitch,
        reference_raw_heat=reference_raw_heat,
        reference_parser_state=reference_parser_state,
        reference_firmware_blobs=reference_firmware_blobs,
        reference_receive_flow=reference_receive_flow,
        reference_section_dispatch=reference_section_dispatch,
        reference_auxiliary_fields=reference_auxiliary_fields,
        reference_host_packet=reference_host_packet,
        reference_detected_flow=reference_detected_flow,
        reference_detection_process=reference_detection_process,
        reference_manager_frame=reference_manager_frame,
        reference_virtual_heat=reference_virtual_heat,
        reference_tracking_init=reference_tracking_init,
        reference_tracking_process=reference_tracking_process,
        reference_tracking_input=reference_tracking_input,
        reference_tracking_events=reference_tracking_events,
        reference_detection_proximity=reference_detection_proximity,
        reference_detection_proximity_flow=reference_detection_proximity_flow,
        reference_grip=reference_grip,
        reference_detection_pen_flow=reference_detection_pen_flow,
        reference_detection_pen_border=reference_detection_pen_border,
        reference_pen_learning=reference_pen_learning,
        reference_pen_radial=reference_pen_radial,
        reference_detection_suspension=reference_detection_suspension,
        reference_detection_post_tracks=reference_detection_post_tracks,
        reference_close_blobs=reference_close_blobs,
        reference_detection_postprocess=reference_detection_postprocess,
        reference_detection_classify_input=reference_detection_classify_input,
        reference_prediction_apply=reference_prediction_apply,
        library_sha256=hashlib.sha256(Path(args.library).read_bytes()).hexdigest(),
        capture_sha256=hashlib.sha256(Path(args.capture).read_bytes()).hexdigest(),
        descriptor_sha256=hashlib.sha256(descriptor).hexdigest() if descriptor is not None else None,
        capture_format='paired-android-jsonl' if descriptor is not None else 'legacy-binary',
        requested_limit=args.limit,
        output_boundary='IEosHeatService::SendTouchReports, 31-byte records',
        summary=dict(counts), stages=dict(stages), imports=dict(r.hook_counts), frames=rows), indent=2)+'\n')
    print('Summary:', dict(counts))
    print('Imports called:', dict(r.hook_counts))


if __name__ == '__main__':
    main()
