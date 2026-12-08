"""Compose the reconstructed pen stages inside the private stock replay harness.

Parser, remaining orchestration and ABI still run stock. Predictor execution is
independent but its model programs/parameters remain privately vendor-derived.
"""

from reference_edge_pipeline_hook import install_reference_power_signal_pipeline
from reference_active_centroid_hook import install_reference_active_centroids
from reference_antenna_region_hook import install_reference_antenna_region
from reference_boundary_crop_hook import install_reference_boundary_crop
from reference_coarse_angles_hook import install_reference_coarse_angles
from reference_combine_hook import install_reference_combine
from reference_cross_features_hook import install_reference_cross_features
from reference_model_area_hook import install_reference_model_area
from reference_model_features_hook import install_reference_model_features
from reference_near_border_models_hook import install_reference_predictor_models
from reference_ring_features_hook import install_reference_ring_features
from reference_ring_history_hook import install_reference_ring_history
from reference_tip_normalizer_hook import install_reference_tip_normalizer
from reference_tip_offset_hook import install_reference_tip_offset
from reference_postprocess_hook import install_reference_postprocess
from reference_interpolation_flow_hook import install_reference_interpolation_flow


def install_reference_pen_core(runtime):
    components = install_reference_power_signal_pipeline(runtime)
    for name, install in (
        ("active_centroids", install_reference_active_centroids),
        ("antenna_region", install_reference_antenna_region),
        ("boundary_crop", install_reference_boundary_crop),
        ("coarse_angles", install_reference_coarse_angles),
        ("combine", install_reference_combine),
        ("cross_features", install_reference_cross_features),
        ("model_area", install_reference_model_area),
        ("model_features", install_reference_model_features),
        ("predictor_models", install_reference_predictor_models),
        ("ring_features", install_reference_ring_features),
        ("ring_history", install_reference_ring_history),
        ("tip_normalizer", install_reference_tip_normalizer),
        ("tip_offset", install_reference_tip_offset),
        ("interpolation_flow", install_reference_interpolation_flow),
    ):
        components[name] = install(runtime)
    components["near_edge"] = install_reference_model_area(runtime, near_edge=True)
    components["postprocess"] = install_reference_postprocess(
        runtime, include_interpolation=False
    )
    # Position has its own entry point and counter; expose it independently.
    components["position"] = components["postprocess"].pop("position")
    return components
