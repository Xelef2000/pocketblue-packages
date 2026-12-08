//! Offline differential harness; never opens a device.
use duo2_touch_core::classifier::{
    self, Context, Profile as ClassifierProfile, QuadraticModel, ThumbModel,
};
use duo2_touch_core::features::{self, Profile as FeatureProfile};
use duo2_touch_core::segmentation::{segment, Profile};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn floats(v: &Value) -> Vec<f32> {
    v.as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_f64().unwrap() as f32)
        .collect()
}
fn main() {
    let profile: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).expect("profile")).unwrap())
            .unwrap();
    let v = &profile["profile"]["segmentation"];
    let f = |k: &str| v[k].as_f64().unwrap() as f32;
    let u = |k: &str| v[k].as_u64().unwrap() as usize;
    let mut p = Profile {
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
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let heat: Vec<u8> = q["heat"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as u8)
            .collect();
        p.blob_limit = q["blob_limit"]
            .as_u64()
            .map(|v| v as usize)
            .unwrap_or(u("blob_limit"));
        p.pair_capacity = q["pair_capacity"]
            .as_u64()
            .map(|v| v as usize)
            .unwrap_or(u("pair_capacity"));
        p.pixel_limit = q["pixel_limit"]
            .as_u64()
            .map(|v| v as u32)
            .unwrap_or(u("pixel_limit") as u32);
        let result = match segment(
            &heat,
            q["width"].as_u64().unwrap() as usize,
            q["height"].as_u64().unwrap() as usize,
            q["noise"].as_u64().unwrap() as u32,
            &p,
        ) {
            Err(e) => json!({"error":e}),
            Ok(s) => {
                if s.status != 0 {
                    json!({"segmentation_status":s.status})
                } else {
                    let pen = q["pen"]
                        .as_array()
                        .map(|v| [v[0].as_f64().unwrap() as f32, v[1].as_f64().unwrap() as f32]);
                    match features::extract(
                        &s,
                        &heat,
                        [
                            q["width"].as_u64().unwrap() as usize,
                            q["height"].as_u64().unwrap() as usize,
                        ],
                        &p,
                        &fp,
                        q["palm"].as_u64().unwrap_or(0) as u8,
                        pen,
                    ) {
                        Err(e) => json!({"error":e}),
                        Ok(batch) => {
                            let mut value = json!({"status":batch.status,"boundary_error":batch.boundary_error,"roots":batch.roots.to_vec(),"active_count":batch.active_count,"vectors":batch.vectors,"blobs":batch.blobs.iter().map(|b|json!({"component":{"moments":b.component.moments.map(f32::to_bits),"bounds":b.component.bounds,"count":b.component.count,"max_count":b.component.max_count,"index":b.component.index,"label":b.component.label,"minimum":b.component.minimum,"state":b.component.state},"position":b.position.map(f32::to_bits),"radius":b.radius.to_bits(),"border":b.border,"flags":b.flags,"angle":b.angle,"peaks":b.peaks,"active_peaks":b.active_peaks,"pen_rejected":b.pen_rejected,"forced":b.forced,"halo_sum":b.halo_sum.to_bits(),"halo":b.halo.to_bits(),"shape":b.shape.map(f32::to_bits),"topography":b.topography,"area":b.area})).collect::<Vec<_>>()});
                            if q["classify"] == true {
                                let context = Context {
                                    high_noise: q["high_noise"].as_u64().unwrap_or(0) as u8,
                                    palm_active: q["palm"].as_u64().unwrap_or(0) as u8,
                                    bias: q["bias"].as_f64().unwrap_or(0.) as f32,
                                    virtual_region: q["virtual_region"].as_array().map(|v| {
                                        std::array::from_fn(|i| v[i].as_f64().unwrap() as f32)
                                    }),
                                };
                                let c = classifier::classify(
                                    &batch,
                                    &p.signals,
                                    &cp,
                                    q["height"].as_u64().unwrap() as usize,
                                    &context,
                                )
                                .unwrap();
                                value["classification"] = json!({"blobs":c.blobs.iter().map(|b|json!({"index":b.index,"scores":b.scores.map(f32::to_bits),"path":b.path})).collect::<Vec<_>>(),"occupied_rows":c.occupied_rows,"occupied":c.occupied});
                                let encoded: Vec<_> = batch
                                    .blobs
                                    .iter()
                                    .enumerate()
                                    .map(|(i, b)| {
                                        let scores = c
                                            .blobs
                                            .iter()
                                            .find(|b| b.index == i)
                                            .map(|b| b.scores)
                                            .unwrap_or([0.; 4]);
                                        let bytes =
                                            duo2_touch_core::detection::encode(b, scores).unwrap();
                                        bytes.iter().map(|b| format!("{b:02x}")).collect::<String>()
                                    })
                                    .collect();
                                value["encoded"] = json!(encoded);
                            }
                            value
                        }
                    }
                }
            }
        };
        writeln!(out, "{result}").unwrap();
    }
}
