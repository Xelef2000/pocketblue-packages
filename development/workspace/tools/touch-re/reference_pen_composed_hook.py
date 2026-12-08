"""Compose reconstructed pen processing and complete postprocessing subflows.

This still requires native initialization and acquisition orchestration and privately
derived predictor data. Nested work is counted within each whole
flow; superseded scalar hooks may receive zero calls and are not coverage claims.
"""
from reference_pen_stats_counters_hook import install_reference_pen_stats_counters
from reference_pen_manager_stats_hook import install_reference_pen_manager_stats
from reference_pen_feedback_data_hook import install_reference_pen_feedback_data
from reference_pen_manager_feedback_hook import install_reference_pen_manager_feedback
from reference_pen_manager_persistence_hook import install_reference_pen_manager_persistence
from reference_pen_manager_flow_hook import install_reference_pen_manager_flow
from reference_pen_pipeline_hook import install_reference_pen_pipeline
from reference_smoothing_flow_hook import install_reference_smoothing_flow
from reference_pen_suspension_hook import install_reference_pen_suspension
from reference_pen_legacy_flow_hook import install_reference_pen_legacy_flow
from reference_pen_report_manager_hook import install_reference_pen_report_manager
from reference_pen_speed_hook import install_reference_pen_speed
from reference_pen_track_hook import install_reference_pen_track
from reference_pen_border_flow_hook import install_reference_pen_border_flow

from reference_pen_digital_post_hook import install_reference_pen_digital_post
from reference_pen_track_input_hook import install_reference_pen_track_input
from reference_pen_zero_input_hook import install_reference_pen_zero_input
from reference_pen_post_resets_hook import install_reference_pen_post_resets
from reference_pen_smoothing_reset_hook import install_reference_pen_smoothing_reset

from reference_pen_snr_hook import install_reference_pen_snr
from reference_pen_process_helpers_hook import install_reference_pen_process_helpers
from reference_pen_process_init_hook import install_reference_pen_process_init
from reference_pen_legacy_input_hook import install_reference_pen_legacy_input
from reference_pen_outer_post_hook import install_reference_pen_outer_post
from reference_pen_process_reset_hook import install_reference_pen_process_reset

from reference_pen_common_position_hook import install_reference_pen_common_position
from reference_pen_beacon_helpers_hook import install_reference_pen_beacon_helpers
from reference_pen_pressure_helpers_hook import install_reference_pen_pressure_helpers
from reference_pen_blackprint_hook import install_reference_pen_blackprint
from reference_pen_pressure_combine_hook import install_reference_pen_pressure_combine

from reference_pen_amplitude_criteria_hook import install_reference_pen_amplitude_criteria
from reference_pen_analog_pressure_hook import install_reference_pen_analog_pressure
from reference_pen_analog_zero_calculators_hook import install_reference_pen_analog_zero_calculators
from reference_pen_analog_zero_features_hook import install_reference_pen_analog_zero_features
from reference_pen_analog_zero_flow_hook import install_reference_pen_analog_zero_flow
from reference_pen_analog_zero_signals_hook import install_reference_pen_analog_zero_signals
from reference_pen_ant_convert_hook import install_reference_pen_ant_convert
from reference_pen_beacon_flow_hook import install_reference_pen_beacon_flow
from reference_pen_beacon_transfer_hook import install_reference_pen_beacon_transfer
from reference_pen_border_com_hook import install_reference_pen_border_com
from reference_pen_border_history_hook import install_reference_pen_border_history
from reference_pen_centroid_tilt_hook import install_reference_pen_centroid_tilt
from reference_pen_clean_flow_hook import install_reference_pen_clean_flow
from reference_pen_edge_feature_flow_hook import install_reference_pen_edge_feature_flow
from reference_pen_feature_flow_hook import install_reference_pen_feature_flow
from reference_pen_highfreq_hover_hook import install_reference_pen_highfreq_hover
from reference_pen_hover_com_hook import install_reference_pen_hover_com
from reference_pen_ink_flow_hook import install_reference_pen_ink_flow
from reference_pen_ls_transfer_hook import install_reference_pen_ls_transfer
from reference_pen_mag_blocked_hook import install_reference_pen_mag_blocked
from reference_pen_mag_compensation_hook import install_reference_pen_mag_compensation
from reference_pen_mag_flow_hook import install_reference_pen_mag_flow
from reference_pen_mag_free_hook import install_reference_pen_mag_free
from reference_pen_mag_helpers_hook import install_reference_pen_mag_helpers
from reference_pen_model_presence_hook import install_reference_pen_model_presence
from reference_pen_near_model_presence_hook import install_reference_pen_near_model_presence
from reference_pen_phase_criteria_hook import install_reference_pen_phase_criteria
from reference_pen_position_flow_hook import install_reference_pen_position_flow
from reference_pen_predict_dispatch_hook import install_reference_pen_predict_dispatch
from reference_pen_prels_hook import install_reference_pen_prels
from reference_pen_pressure_flow_hook import install_reference_pen_pressure_flow
from reference_pen_pressure_index_hook import install_reference_pen_pressure_index
from reference_pen_process_flow_hook import install_reference_pen_process_flow
from reference_pen_puc_hook import install_reference_pen_puc
from reference_pen_ring_centroid_hook import install_reference_pen_ring_centroid
from reference_pen_ring_centroids_flow_hook import install_reference_pen_ring_centroids_flow
from reference_pen_ring_distance_hook import install_reference_pen_ring_distance
from reference_pen_seam_com_hook import install_reference_pen_seam_com
from reference_pen_signal_clean_hook import install_reference_pen_signal_clean
from reference_pen_signal_trend_hook import install_reference_pen_signal_trend
from reference_pen_stitched_crop_hook import install_reference_pen_stitched_crop
from reference_pen_tilt_flow_hook import install_reference_pen_tilt_flow
from reference_pen_xgboost_flow_hook import install_reference_pen_xgboost_flow
from reference_pen_manager_tracking_hook import install_reference_pen_manager_tracking

from reference_pen_manager_report_hook import install_reference_pen_manager_report
from reference_pen_manager_prepare_hook import install_reference_pen_manager_prepare
from reference_pen_manager_identity_hook import install_reference_pen_manager_identity
from reference_pen_manager_output_hook import install_reference_pen_manager_output
from reference_pen_recent_history_hook import install_reference_pen_recent_history


def install_reference_pen_composed(runtime):
    components = install_reference_pen_pipeline(runtime)
    for name, install in (
        ('smoothing_flow', install_reference_smoothing_flow),
        ('suspension', install_reference_pen_suspension),
        ('legacy_flow', install_reference_pen_legacy_flow),
        ('report_manager', install_reference_pen_report_manager),
        ('speed', install_reference_pen_speed),
        ('track', install_reference_pen_track),
        ('border_flow', install_reference_pen_border_flow),
        ('digital_post', install_reference_pen_digital_post),
        ('track_input', install_reference_pen_track_input),
        ('zero_input', install_reference_pen_zero_input),
        ('post_resets', install_reference_pen_post_resets),
        ('smoothing_reset', install_reference_pen_smoothing_reset),
        ('snr', install_reference_pen_snr),
        ('process_helpers', install_reference_pen_process_helpers),
        ('process_init', install_reference_pen_process_init),
        ('legacy_input', install_reference_pen_legacy_input),
        ('outer_post', install_reference_pen_outer_post),
        ('process_reset', install_reference_pen_process_reset),
        ('common_position', install_reference_pen_common_position),
        ('beacon_helpers', install_reference_pen_beacon_helpers),
        ('pressure_helpers', install_reference_pen_pressure_helpers),
        ('blackprint', install_reference_pen_blackprint),
        ('pressure_combine', install_reference_pen_pressure_combine),
        ('amplitude_criteria', install_reference_pen_amplitude_criteria),
        ('analog_pressure', install_reference_pen_analog_pressure),
        ('analog_zero_calculators', install_reference_pen_analog_zero_calculators),
        ('analog_zero_features', install_reference_pen_analog_zero_features),
        ('analog_zero_flow', install_reference_pen_analog_zero_flow),
        ('analog_zero_signals', install_reference_pen_analog_zero_signals),
        ('ant_convert', install_reference_pen_ant_convert),
        ('beacon_flow', install_reference_pen_beacon_flow),
        ('beacon_transfer', install_reference_pen_beacon_transfer),
        ('border_com', install_reference_pen_border_com),
        ('border_history', install_reference_pen_border_history),
        ('centroid_tilt', install_reference_pen_centroid_tilt),
        ('clean_flow', install_reference_pen_clean_flow),
        ('edge_feature_flow', install_reference_pen_edge_feature_flow),
        ('feature_flow', install_reference_pen_feature_flow),
        ('highfreq_hover', install_reference_pen_highfreq_hover),
        ('hover_com', install_reference_pen_hover_com),
        ('ink_flow', install_reference_pen_ink_flow),
        ('ls_transfer', install_reference_pen_ls_transfer),
        ('mag_blocked', install_reference_pen_mag_blocked),
        ('mag_compensation', install_reference_pen_mag_compensation),
        ('mag_flow', install_reference_pen_mag_flow),
        ('mag_free', install_reference_pen_mag_free),
        ('mag_helpers', install_reference_pen_mag_helpers),
        ('model_presence', install_reference_pen_model_presence),
        ('near_model_presence', install_reference_pen_near_model_presence),
        ('phase_criteria', install_reference_pen_phase_criteria),
        ('position_flow', install_reference_pen_position_flow),
        ('predict_dispatch', install_reference_pen_predict_dispatch),
        ('prels', install_reference_pen_prels),
        ('pressure_flow', install_reference_pen_pressure_flow),
        ('pressure_index', install_reference_pen_pressure_index),
        ('process_flow', install_reference_pen_process_flow),
        ('puc', install_reference_pen_puc),
        ('ring_centroid', install_reference_pen_ring_centroid),
        ('ring_centroids_flow', install_reference_pen_ring_centroids_flow),
        ('ring_distance', install_reference_pen_ring_distance),
        ('seam_com', install_reference_pen_seam_com),
        ('signal_clean', install_reference_pen_signal_clean),
        ('signal_trend', install_reference_pen_signal_trend),
        ('stitched_crop', install_reference_pen_stitched_crop),
        ('tilt_flow', install_reference_pen_tilt_flow),
        ('xgboost_flow', install_reference_pen_xgboost_flow),
        ('manager_tracking', install_reference_pen_manager_tracking),
        ('manager_report', install_reference_pen_manager_report),
        ('manager_prepare', install_reference_pen_manager_prepare),
        ('manager_identity', install_reference_pen_manager_identity),
        ('manager_output', install_reference_pen_manager_output),
        ('recent_history', install_reference_pen_recent_history),
        ('stats_counters', install_reference_pen_stats_counters),
        ('manager_stats', install_reference_pen_manager_stats),
        ('feedback_data', install_reference_pen_feedback_data),
        ('manager_feedback', install_reference_pen_manager_feedback),
        ('manager_persistence', install_reference_pen_manager_persistence),
        ('manager_flow', install_reference_pen_manager_flow),

    ):
        components[name] = install(runtime)
    return components
