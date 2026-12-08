//! Validation-only profile loader; panics on malformed research fixture.
use duo2_touch_core::{
    palm, tap,
    transition::{Cleaner, Policy, Relief, Transition},
};
use serde_json::Value;
fn f(v: &Value, k: &str) -> f32 {
    v[k].as_f64().unwrap() as f32
}
fn n(v: &Value, k: &str) -> i64 {
    v[k].as_i64().unwrap()
}
fn floats<const N: usize>(v: &Value) -> [f32; N] {
    std::array::from_fn(|i| v[i].as_f64().unwrap() as f32)
}
fn ints<const N: usize>(v: &Value) -> [i32; N] {
    std::array::from_fn(|i| v[i].as_i64().unwrap() as i32)
}
pub fn policy(v: &Value) -> Policy {
    let c = &v["cleaner"];
    Policy {
        transitions: std::array::from_fn(|i| {
            std::array::from_fn(|j| {
                let t = &v["transitions"][i][j];
                Transition {
                    direct_margins: floats(&t["direct_margins"]),
                    history_margins: floats(&t["history_margins"]),
                    minimum: n(t, "minimum") as i32,
                    local_offset: n(t, "local_offset") as i32,
                    depth: n(t, "depth") as u8,
                    direct_age: n(t, "direct_age") as u16,
                    permitted: n(t, "permitted") as u8,
                    extra_depth: n(t, "extra_depth") as u8,
                }
            })
        }),
        relief: std::array::from_fn(|i| {
            let r = &v["relief"][i];
            Relief {
                offsets: ints(&r["offsets"]),
                enabled: n(r, "enabled") as u8,
                age_limit: n(r, "age_limit") as u16,
                double_age: n(r, "double_age") as u16,
                padding: n(r, "padding") as i32,
            }
        }),
        cleaner: Cleaner {
            posture_extra: n(c, "posture_extra") as u8,
            min_age: n(c, "min_age") as u8,
            max_age: n(c, "max_age") as u8,
            evidence_threshold: f(c, "evidence_threshold"),
            pen_evidence_threshold: f(c, "pen_evidence_threshold"),
            distance_limit: f(c, "distance_limit"),
            contrast_blob: n(c, "contrast_blob") as i32,
            contrast_normal: n(c, "contrast_normal") as i32,
            contrast_posture: n(c, "contrast_posture") as i32,
            contrast_pen: n(c, "contrast_pen") as i32,
            minimum_area: n(c, "minimum_area") as u16,
            low_threshold: n(c, "low_threshold") as i32,
            streak_limit: n(c, "streak_limit") as u16,
            age_limit: n(c, "age_limit") as u16,
        },
        delay: n(v, "delay") as u16,
        initial_area: n(v, "initial_area") as u16,
        initial_strength: f(v, "initial_strength"),
        pen_offsets: ints(&v["pen_offsets"]),
        history_offsets: ints(&v["history_offsets"]),
        area_ranges: std::array::from_fn(|i| {
            std::array::from_fn(|j| v["area_ranges"][i][j].as_u64().unwrap() as u16)
        }),
        single_mode: n(v, "single_mode") as u8,
        strength_limit: f(v, "strength_limit"),
        age_limit: n(v, "age_limit") as u16,
        posture_offset: n(v, "posture_offset") as i32,
        pen_distance: n(v, "pen_distance") as u32,
        pen_override: n(v, "pen_override") as u8,
        pen_age: n(v, "pen_age") as u16,
        posture_gate: n(v, "posture_gate") as u8,
    }
}
pub fn hex(v: &Value) -> Vec<u8> {
    let s = v.as_str().unwrap();
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}
pub fn tap(v: &Value) -> tap::Profile {
    tap::Profile {
        single_mode: n(v, "single_mode") as u8,
        modes: std::array::from_fn(|i| hex(&v["modes"][i]["__bytes__"]).try_into().unwrap()),
        posture_base: n(v, "posture_base") as u8,
    }
}
pub fn palm(v: &Value) -> palm::Profile {
    palm::Profile {
        enabled: v["enabled"].as_bool().unwrap(),
        decay_limit: n(v, "decay_limit") as u16,
        rows: n(v, "rows") as usize,
        columns: n(v, "columns") as usize,
        shift: n(v, "shift") as u32,
        dimensions: std::array::from_fn(|i| v["dimensions"][i].as_u64().unwrap() as u32),
        spacing: n(v, "spacing") as u32,
        duration: n(v, "duration") as u16,
        configured: n(v, "configured") as u8,
    }
}
