//! Validation-only normalized tracker profile loading.
#![allow(dead_code)]
use duo2_touch_core::tracker_motion::{Kalman, Profile, Reported};
use serde_json::Value;
fn n(v: &Value, k: &str) -> u64 {
    v[k].as_u64().unwrap()
}
fn f(v: &Value, k: &str) -> f32 {
    v[k].as_f64().unwrap() as f32
}
pub fn floats<const N: usize>(v: &Value) -> [f32; N] {
    std::array::from_fn(|i| v[i].as_f64().unwrap() as f32)
}
pub fn motion(v: &Value) -> Profile {
    let r = &v["reported"];
    Profile {
        size_limit: n(v, "size_limit") as u16,
        streak_limit: n(v, "streak_limit") as u8,
        size_weight: f(v, "size_weight"),
        size_smoothing: n(v, "size_smoothing") as u8,
        velocity_period: n(v, "velocity_period") as u8,
        velocity_half_period: n(v, "velocity_half_period") as u8,
        separation_limit: n(v, "separation_limit") as u8,
        iir_configured: v["iir"][0].as_u64().unwrap() as u8,
        iir_velocity_limit: v["iir"][1].as_f64().unwrap() as f32,
        iir_initial_alpha: v["iir"][2].as_f64().unwrap() as f32,
        iir_decay: v["iir"][3].as_f64().unwrap() as f32,
        reported: Reported {
            initial_threshold: f(r, "initial_threshold"),
            previous_source: n(r, "previous_source") as u8,
            bounds: floats(&r["bounds"]),
            edge_scale: f(r, "edge_scale"),
            noise: n(r, "noise") as u8,
            noise_threshold: f(r, "noise_threshold"),
            direct_threshold: f(r, "direct_threshold"),
        },
    }
}
pub fn kalman(v: &Value) -> Kalman {
    Kalman {
        period: n(v, "period") as u8,
        half_period: n(v, "half_period") as u8,
        speed_thresholds: floats(&v["speed_thresholds"]),
        snr_thresholds: std::array::from_fn(|i| v["snr_thresholds"][i].as_u64().unwrap() as u16),
        process_variances: floats(&v["process_variances"]),
        measurements: std::array::from_fn(|i| floats(&v["measurements"][i])),
        single_measurement: f(v, "single_measurement"),
        separation_floor: f(v, "separation_floor"),
        single_snr: n(v, "single_snr") as u16,
        region_mode: n(v, "region_mode") as u8,
        row_map: v["row_map"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as u8)
            .collect(),
    }
}
pub fn jitter(v: &Value) -> duo2_touch_core::tracker_filters::Jitter {
    duo2_touch_core::tracker_filters::Jitter {
        tables: std::array::from_fn(|i| std::array::from_fn(|j| floats(&v["tables"][i][j]))),
        region_flags: std::array::from_fn(|i| v["region_flags"][i].as_u64().unwrap() as u8),
        axis: n(v, "axis") as usize,
        length: f(v, "length"),
        minimum: f(v, "minimum"),
        settling_limit: n(v, "settling_limit") as u8,
        enabled: n(v, "enabled") as u8,
    }
}
pub fn history(v: &Value) -> duo2_touch_core::tracker_filters::History {
    duo2_touch_core::tracker_filters::History {
        bounds: floats(&v["bounds"]),
        border_bases: floats(&v["border_bases"]),
        border_step: f(v, "border_step"),
        direction_limits: floats(&v["direction_limits"]),
        line_thresholds: floats(&v["line_thresholds"]),
    }
}

pub fn unsigned<const N: usize>(v: &Value) -> [u32; N] {
    std::array::from_fn(|i| v[i].as_u64().unwrap() as u32)
}
pub fn optional(v: &Value) -> Option<[f32; 5]> {
    if v.is_null() {
        None
    } else {
        Some(floats(v))
    }
}
pub fn limits(v: &Value) -> duo2_touch_core::tracker_update::MatchLimits {
    duo2_touch_core::tracker_update::MatchLimits {
        fallback: f(v, "fallback"),
        separation_extra: f(v, "separation_extra"),
        new_extra: f(v, "new_extra"),
        stationary_noise: f(v, "stationary_noise"),
        stationary: f(v, "stationary"),
        error_threshold: f(v, "error_threshold"),
        speed_threshold: f(v, "speed_threshold"),
        speed_extra: f(v, "speed_extra"),
        noise_extra: f(v, "noise_extra"),
        width: f(v, "width"),
        height: f(v, "height"),
        edge_extra: f(v, "edge_extra"),
        maximum: f(v, "maximum"),
        minimum: f(v, "minimum"),
        noise: n(v, "noise") as u8,
        edge_duration: n(v, "edge_duration") as u8,
        minimum_duration: n(v, "minimum_duration") as u8,
        table: std::array::from_fn(|i| floats(&v["table"][i])),
    }
}
pub fn update(v: &Value) -> duo2_touch_core::tracker_update::Profile {
    duo2_touch_core::tracker_update::Profile {
        motion: motion(&v["motion"]),
        history: history(&v["history"]),
        jitter: jitter(&v["jitter"]),
        kalman: kalman(&v["kalman"]),
        match_limits: limits(&v["match_limits"]),
        source_delays: unsigned(&v["source_delays"]),
        noise_delay: n(v, "noise_delay") as u32,
        virtual_region: optional(&v["virtual_region"]),
    }
}
pub fn closure(v: &Value) -> duo2_touch_core::tracker_update::Closure {
    duo2_touch_core::tracker_update::Closure {
        width: f(v, "width"),
        height: f(v, "height"),
        fast_threshold: f(v, "fast_threshold"),
        radius_step: f(v, "radius_step"),
        noise_limit: n(v, "noise_limit") as u8,
        fast_limit: n(v, "fast_limit") as u8,
        high_noise: 0,
        small_limit: 4,
    }
}
pub fn geometry(v: &Value) -> duo2_touch_core::tracker_coordinates::Geometry {
    duo2_touch_core::tracker_coordinates::Geometry {
        pitches: floats(&v["pitches"]),
        lengths: floats(&v["lengths"]),
        counts: std::array::from_fn(|i| v["counts"][i].as_u64().unwrap() as u16),
        edge_counts: std::array::from_fn(|i| v["edge_counts"][i].as_u64().unwrap() as u16),
        flips: std::array::from_fn(|i| v["flips"][i].as_u64().unwrap() as u8),
        edge_pitches: std::array::from_fn(|i| v["edge_pitches"][i].as_f64().unwrap()),
        topology: n(v, "topology") as u8,
        seam_axis: n(v, "seam_axis") as usize,
        seam_index: n(v, "seam_index") as u16,
        seam_threshold: f(v, "seam_threshold"),
        seam_origin: f(v, "seam_origin"),
    }
}
pub fn aspect(v: &Value) -> duo2_touch_core::tracker_coordinates::Aspect {
    duo2_touch_core::tracker_coordinates::Aspect {
        scales: floats(&v["scales"]),
        origins: floats(&v["origins"]),
        lengths: floats(&v["lengths"]),
        enabled: n(v, "enabled") as u8,
    }
}
pub fn stretch(v: &Value) -> duo2_touch_core::tracker_coordinates::Stretch {
    duo2_touch_core::tracker_coordinates::Stretch {
        coefficients: std::array::from_fn(|i| floats(&v["coefficients"][i])),
        panel_lengths: floats(&v["panel_lengths"]),
        total_lengths: floats(&v["total_lengths"]),
        gap: f(v, "gap"),
        region_length: f(v, "region_length"),
        stitch_axis: n(v, "stitch_axis") as usize,
        topology: n(v, "topology") as u8,
        stitched: n(v, "stitched") as u8,
        region_axis: n(v, "region_axis") as usize,
        gain: v["gain"].as_f64().unwrap(),
        offset: v["offset"].as_f64().unwrap(),
    }
}
pub fn crop(v: &Value) -> duo2_touch_core::tracker_coordinates::Crop {
    duo2_touch_core::tracker_coordinates::Crop {
        lengths: floats(&v["lengths"]),
        thresholds: floats(&v["thresholds"]),
        allowance: f(v, "allowance"),
        enabled: n(v, "enabled") as u8,
    }
}
pub fn detected(v: &Value) -> duo2_touch_core::tracker_coordinates::Profile {
    duo2_touch_core::tracker_coordinates::Profile {
        geometry: geometry(&v["geometry"]),
        aspect: aspect(&v["aspect"]),
        crop: crop(&v["crop"]),
        offsets: floats(&v["offsets"]),
        sine: f(v, "sine"),
        cosine: f(v, "cosine"),
        region_length: f(v, "region_length"),
        rotate: n(v, "rotate") as u8,
        offset: n(v, "offset") as u8,
        offset_axis: n(v, "offset_axis") as usize,
        topology: n(v, "topology") as u8,
        region_axis: n(v, "region_axis") as usize,
        weak_limit: n(v, "weak_limit") as u16,
        weak_mode: n(v, "weak_mode") as u8,
        region_offsets: v["region_offsets"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| x.as_f64().unwrap() as f32)
            .collect(),
        weak_thresholds: v["weak_thresholds"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| x.as_f64().unwrap() as f32)
            .collect(),
        weak_rows: v["weak_rows"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| x.as_u64().unwrap() as u8)
            .collect(),
        stretch: if v["stretch"].is_null() {
            None
        } else {
            Some(stretch(&v["stretch"]))
        },
    }
}
pub fn report(v: &Value) -> duo2_touch_core::tracker_post::ReportProfile {
    duo2_touch_core::tracker_post::ReportProfile {
        pitch: floats(&v["pitch"]),
        scale: floats(&v["scale"]),
        swapped: v["swapped"].as_bool().unwrap(),
        split_disabled: v["split_disabled"].as_bool().unwrap(),
        maximum: n(v, "maximum") as usize,
        topology: n(v, "topology") as u8,
        axis: n(v, "axis") as usize,
        geometry: unsigned(&v["geometry"]),
        gap: f(v, "gap"),
    }
}
pub fn post(v: &Value) -> duo2_touch_core::tracker_post::Profile {
    duo2_touch_core::tracker_post::Profile {
        reports: report(&v["reports"]),
        margin: f(v, "margin"),
        movement_threshold: f(v, "movement_threshold"),
        bounds: std::array::from_fn(|i| floats(&v["bounds"][i])),
        virtual_regions: std::array::from_fn(|i| optional(&v["virtual_regions"][i])),
        geometries: std::array::from_fn(|i| unsigned(&v["geometries"][i])),
    }
}
pub fn pipeline(v: &Value) -> duo2_touch_core::tracker::Profile {
    use duo2_touch_core::{tracker, tracker_matching as matching, tracker_store as store};
    let a = &v["admission"];
    let m = &v["matching"];
    let g = &v["groups"];
    tracker::Profile {
        updates: std::array::from_fn(|i| update(&v["updates"][i])),
        admission: store::Admission {
            initialization: store::Initialization {
                radius: n(&a["profile"], "radius") as i32,
                small_limits: unsigned::<2>(&a["profile"]["small_limits"]).map(|v| v as u16),
            },
            source: 0,
            kind: 0,
            config_byte: 0,
            irregular: 0,
            margin: f(a, "margin"),
            bounds: floats(&a["bounds"]),
            blocked: [0; 2],
        },
        closure: closure(&v["closure"]),
        closure_small_limits: unsigned::<2>(&v["closure_small_limits"]).map(|v| v as u8),
        matching: matching::Policy {
            base_limit: f(m, "base_limit"),
            status_allowance: f(m, "status_allowance"),
            extra_limit: f(m, "extra_limit"),
            secondary_limit: f(m, "secondary_limit"),
            frame_mode: 0,
            interval: 0.,
            full_allowance: 0,
            half_allowance: 0,
        },
        groups: matching::Groups {
            fast_speed: f(g, "fast_speed"),
            fast_age: n(g, "fast_age") as u16,
            fast_bounds: unsigned::<2>(&g["fast_bounds"]).map(|v| v as u16),
            age_limit: f(g, "age_limit"),
            missed_limit: n(g, "missed_limit") as u8,
            radius_step: f(g, "radius_step"),
            delta: f(g, "delta"),
            previous_source: n(g, "previous_source") as u8,
            assignment_limit: f(g, "assignment_limit"),
        },
        post: post(&v["post"]),
        detected: detected(&v["detected"]),
        velocity_threshold: f(v, "velocity_threshold"),
        size_weight: f(v, "size_weight"),
        size_smoothing: n(v, "size_smoothing") as u8,
        regional_count: n(v, "regional_count") as usize,
        blocked_threshold: n(v, "blocked_threshold") as u16,
        palm_gate_window: n(v, "palm_gate_window") as u16,
        thresholds: v["thresholds"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_f64().unwrap() as f32)
            .collect(),
    }
}
pub fn initial(v: &Value) -> duo2_touch_core::tracker::Tracker {
    let mut t = duo2_touch_core::tracker::Tracker::default();
    for (i, r) in v["initial_records"].as_array().unwrap().iter().enumerate() {
        t.store.records[i] = r
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as u8)
            .collect::<Vec<_>>()
            .try_into()
            .unwrap();
    }
    let e = unsigned::<4>(&v["initial_events"]);
    t.events.previous_sequence = e[0] as u16;
    t.events.previous_timing_sequence = e[1] as u16;
    t.events.consecutive = e[2] as u8;
    t.events.carried = e[3] as u8;
    t.state.previous_flag = v["initial_flags"][0].as_u64().unwrap() as u8;
    t.state.current_flag = v["initial_flags"][1].as_u64().unwrap() as u8;
    t.detected.dropped = n(v, "initial_drop") as u8;
    t
}
