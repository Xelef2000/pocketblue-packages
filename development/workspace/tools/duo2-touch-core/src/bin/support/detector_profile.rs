//! Validation-only seeded private profile loader. Not the live startup format.
#[path = "policy.rs"]
mod policy;
use duo2_touch_core::{
    assignment,
    classifier::{Profile as ClassifierProfile, QuadraticModel, ThumbModel},
    detection::Otfc,
    detector::{Detector, PostProfile, Profile as DetectorProfile},
    features::Profile as FeatureProfile,
    pen_rejection, postpolicy, reports,
    segmentation::Profile,
};
use serde_json::Value;
fn floats(v: &Value) -> Vec<f32> {
    v.as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_f64().unwrap() as f32)
        .collect()
}
fn n(v: &Value, k: &str) -> u64 {
    v[k].as_u64().unwrap()
}
fn scalar(v: &Value, k: &str) -> f32 {
    v[k].as_f64().unwrap() as f32
}
fn bytes(v: &Value) -> Vec<u8> {
    policy::hex(&v["__bytes__"])
}
pub fn load(profile: &Value) -> Detector {
    let v = &profile["profile"]["segmentation"];
    let f = |k: &str| v[k].as_f64().unwrap() as f32;
    let u = |k: &str| v[k].as_u64().unwrap() as usize;
    let p = Profile {
        levels: v["levels"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| (v[0].as_f64().unwrap() as f32, v[1].as_u64().unwrap() as u32))
            .collect(),
        lower: f("lower"),
        upper: f("upper"),
        signals: floats(&v["signals"]).try_into().unwrap(),
        junction_threshold: f("junction_threshold"),
        eligibility_threshold: f("eligibility_threshold"),
        pixel_limit: u("pixel_limit") as u32,
        encoding_offset: f("encoding_offset"),
        encoding_step: f("encoding_step"),
        moment_step: f("moment_step"),
        moment_floor: f("moment_floor"),
        vectors: std::array::from_fn(|i| {
            std::array::from_fn(|j| v["vectors"][i][j].as_i64().unwrap() as i32)
        }),
        blob_limit: u("blob_limit"),
        pair_capacity: u("pair_capacity"),
    };
    let fv = &profile["profile"]["features"];
    let ff = |k: &str| fv[k].as_f64().unwrap() as f32;
    let fu = |k: &str| fv[k].as_u64().unwrap() as usize;
    let fp = FeatureProfile {
        area_limit: fu("area_limit") as u16,
        large_limit: fu("large_limit") as u16,
        palm_large_limit: fu("palm_large_limit") as u16,
        margin: ff("margin"),
        topology: fu("topology") as u8,
        seam_enabled: fu("seam_enabled") as u8,
        seam: fu("seam"),
        pitches: floats(&fv["pitches"]).try_into().unwrap(),
        radius_gain: ff("radius_gain"),
        peak_tolerance: ff("peak_tolerance"),
        short_saddles: floats(&fv["short_saddles"]).try_into().unwrap(),
        long_distance: fu("long_distance"),
        long_ratio: ff("long_ratio"),
        topology_offset: ff("topology_offset"),
        topology_base: ff("topology_base"),
        topology_gains: floats(&fv["topology_gains"]).try_into().unwrap(),
        halo_scale: ff("halo_scale"),
        halo_ratios: floats(&fv["halo_ratios"]).try_into().unwrap(),
        axis_mode: fu("axis_mode") as u8,
        large_area: fu("large_area") as u16,
        large_topography: std::array::from_fn(|i| {
            std::array::from_fn(|j| fv["large_topography"][i][j].as_u64().unwrap() as u8)
        }),
        large_shape: floats(&fv["large_shape"]).try_into().unwrap(),
        peak_capacity: fu("peak_capacity"),
        topography_blob_limit: fu("topography_blob_limit"),
        topography_pair_capacity: fu("topography_pair_capacity"),
        eligibility_threshold: ff("eligibility_threshold"),
    };
    let cv = &profile["profile"]["classifier"];
    let cp = ClassifierProfile {
        base_masks: std::array::from_fn(|i| cv["base_masks"][i].as_u64().unwrap() as u8),
        mode_masks: std::array::from_fn(|i| cv["mode_masks"][i].as_u64().unwrap() as u8),
        models: std::array::from_fn(|i| {
            let m = &cv["models"][i];
            QuadraticModel {
                mean: floats(&m["mean"]).try_into().unwrap(),
                transform: std::array::from_fn(|row| {
                    std::array::from_fn(|col| {
                        if col < row {
                            0.
                        } else {
                            m["transform"][row][col - row].as_f64().unwrap() as f32
                        }
                    })
                }),
                normalizer: m["normalizer"].as_f64().unwrap() as f32,
                prior: m["prior"].as_f64().unwrap() as f32,
                palm_prior: m["palm_prior"].as_f64().unwrap() as f32,
                maximum_count: m["maximum_count"].as_u64().unwrap() as u16,
            }
        }),
        penalties: floats(&cv["penalties"]).try_into().unwrap(),
        small_limits: floats(&cv["small_limits"]).try_into().unwrap(),
        small_scores: floats(&cv["small_scores"]).try_into().unwrap(),
        thumbs: std::array::from_fn(|i| {
            let m = &cv["thumbs"][i];
            ThumbModel {
                limits: std::array::from_fn(|j| floats(&m["limits"][j]).try_into().unwrap()),
                minimum_signal: m["minimum_signal"].as_f64().unwrap() as f32,
            }
        }),
        edge_penalty: cv["edge_penalty"].as_i64().unwrap() as i32,
        thumb_biases: std::array::from_fn(|i| cv["thumb_biases"][i].as_i64().unwrap() as i32),
    };

    let all = &profile["profile"];
    let post = &all["post"];
    let pv = &post["pen"];
    let gv = &post["grip"];
    let rv = &post["reports"];
    let mv = &all["matching"];
    let pen = pen_rejection::Profile {
        radial_enabled: pv["radial_enabled"].as_bool().unwrap(),
        border_enabled: pv["border_enabled"].as_bool().unwrap(),
        flips: std::array::from_fn(|i| pv["flips"][i].as_u64().unwrap() != 0),
        dimensions: std::array::from_fn(|i| pv["dimensions"][i].as_u64().unwrap() as usize),
        bounds: std::array::from_fn(|i| pv["bounds"][i].as_f64().unwrap() as f32),
        angle_mode: n(pv, "angle_mode") as u8,
        sector_offsets: std::array::from_fn(|i| pv["sector_offsets"][i].as_i64().unwrap() as i32),
        margin: n(pv, "margin") as u8,
    };
    let grip = postpolicy::Grip {
        enabled: gv["enabled"].as_bool().unwrap(),
        width: n(gv, "width") as i32,
        top: n(gv, "top") as i32,
        short: n(gv, "short") as i32,
        long: n(gv, "long") as i32,
        ignored_bottom: n(gv, "ignored_bottom") as i32,
    };
    let reports = reports::Profile {
        dimensions: std::array::from_fn(|i| rv["dimensions"][i].as_u64().unwrap() as usize),
        signals: floats(&rv["signals"]).try_into().unwrap(),
        row_map: rv["row_map"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as usize)
            .collect(),
        terminal_age: n(rv, "terminal_age") as u16,
        history_delay: n(rv, "history_delay") as u8,
        noise_delay: n(rv, "noise_delay") as u16,
        threshold: scalar(rv, "threshold"),
        alternate_threshold: scalar(rv, "alternate_threshold"),
        match_threshold: scalar(rv, "match_threshold"),
    };
    let matching = assignment::Profile {
        scale: floats(&mv["scale"]).try_into().unwrap(),
        cost_squared_limit: n(mv, "cost_squared_limit") as u32,
        normal_limit: scalar(mv, "normal_limit"),
        special_limit: scalar(mv, "special_limit"),
        open_threshold: scalar(mv, "open_threshold"),
        update_weight: scalar(mv, "update_weight"),
        signals: floats(&mv["signals"]).try_into().unwrap(),
    };
    let post = PostProfile {
        pen,
        grip,
        reports,
        suspension: bytes(&post["suspension"]),
        proximity_radii: floats(&post["proximity_radii"]).try_into().unwrap(),
        proximity_age: n(post, "proximity_age") as u16,
        padding_ratio: scalar(post, "padding_ratio"),
        padding_baselines: floats(&post["padding_baselines"]).try_into().unwrap(),
        virtual_baseline: scalar(post, "virtual_baseline"),
        close_limits: floats(&post["close_limits"]).try_into().unwrap(),
        palm_mode: n(post, "palm_mode") as u8,
    };
    let profile_value = DetectorProfile {
        segmentation: p,
        features: fp,
        classifier: cp,
        matching,
        classification: policy::policy(&all["classification"]),
        tap: policy::tap(&all["tap"]),
        palm: policy::palm(&all["palm"]),
        post,
        high_noise_threshold: n(all, "high_noise_threshold") as u16,
        pending_limit: n(all, "pending_limit") as u16,
        pending_gate: n(all, "pending_gate") as u16,
        pending_reset: n(all, "pending_reset") as u8,
        bias: scalar(all, "bias"),
        virtual_region: all["virtual_region"]
            .as_array()
            .map(|v| std::array::from_fn(|i| v[i].as_f64().unwrap() as f32)),
    };
    let initial = &profile["initial_state"];
    let ov = &initial["otfc"];
    let otfc = Otfc {
        enabled: ov["enabled"].as_bool().unwrap(),
        threshold: scalar(ov, "threshold"),
        delay: n(ov, "delay") as u8,
        limits: std::array::from_fn(|i| ov["limits"][i].as_u64().unwrap() as u16),
        quality_limit: n(ov, "quality_limit") as u8,
        aggregate: std::array::from_fn(|i| ov["aggregate"][i].as_u64().unwrap() as u16),
        allowed: std::array::from_fn(|i| ov["allowed"][i].as_u64().unwrap() as u8),
    };
    let mut d = Detector::new(profile_value, otfc).unwrap();
    d.previous_sequence = n(initial, "previous_sequence") as u16;
    d.blob_count = n(initial, "blob_count") as usize;
    d.store.active = n(initial, "active") as u8;
    d.store.allocated = n(initial, "allocated") as u8;
    for (i, v) in initial["tracks"].as_array().unwrap().iter().enumerate() {
        d.store.records[i] = bytes(v).try_into().unwrap();
    }
    d.pending.counter = n(&initial["pending"], "counter") as u16;
    d.tap.palm_gate = n(&initial["tap"], "palm_gate") as u8;
    let v = &initial["pen"];
    d.pen.total = n(v, "total") as u32;
    d.pen.count = n(v, "count") as u32;
    d.pen.learned = v["learned"].as_i64().unwrap() as i16;
    d.pen.active = n(v, "active") as u8;
    let v = &initial["palm"];
    d.palm.first = bytes(&v["first"]).try_into().unwrap();
    d.palm.second = bytes(&v["second"]).try_into().unwrap();
    d.palm.map_remaining = n(v, "map_remaining") as u8;
    d.palm.map_previous = n(v, "map_previous") as u16;
    d.palm.remaining = n(v, "remaining") as u16;
    d.palm.previous = n(v, "previous") as u16;
    d.palm.current = n(v, "current") as u16;
    d.palm.active = n(v, "active") as u8;
    d.post.state = bytes(&initial["post"]).try_into().unwrap();
    d.reports.data = bytes(&initial["reports"]);
    d
}
