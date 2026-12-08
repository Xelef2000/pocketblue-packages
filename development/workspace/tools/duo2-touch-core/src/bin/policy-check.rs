#[path = "support/policy.rs"]
mod loader;
use duo2_touch_core::{
    detection::{EncodedBlob, Otfc, Store},
    palm, tap, transition,
};
use duo2_touch_core::{pen_rejection, postpolicy, reports};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let profile = &root["profile"];
    let policy = loader::policy(&profile["classification"]);
    let tap_profile = loader::tap(&profile["tap"]);
    let palm_profile = loader::palm(&profile["palm"]);
    let signals =
        std::array::from_fn(|i| profile["segmentation"]["signals"][i].as_f64().unwrap() as f32);
    let rv = &profile["post"]["reports"];
    let rp = reports::Profile {
        dimensions: std::array::from_fn(|i| rv["dimensions"][i].as_u64().unwrap() as usize),
        signals,
        row_map: rv["row_map"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as usize)
            .collect(),
        terminal_age: rv["terminal_age"].as_u64().unwrap() as u16,
        history_delay: rv["history_delay"].as_u64().unwrap() as u8,
        noise_delay: rv["noise_delay"].as_u64().unwrap() as u16,
        threshold: rv["threshold"].as_f64().unwrap() as f32,
        alternate_threshold: rv["alternate_threshold"].as_f64().unwrap() as f32,
        match_threshold: rv["match_threshold"].as_f64().unwrap() as f32,
    };
    let pv = &profile["post"]["pen"];
    let pp = pen_rejection::Profile {
        radial_enabled: pv["radial_enabled"].as_bool().unwrap(),
        border_enabled: pv["border_enabled"].as_bool().unwrap(),
        flips: std::array::from_fn(|i| pv["flips"][i].as_u64().unwrap() != 0),
        dimensions: std::array::from_fn(|i| pv["dimensions"][i].as_u64().unwrap() as usize),
        bounds: std::array::from_fn(|i| pv["bounds"][i].as_f64().unwrap() as f32),
        angle_mode: pv["angle_mode"].as_u64().unwrap() as u8,
        sector_offsets: std::array::from_fn(|i| pv["sector_offsets"][i].as_i64().unwrap() as i32),
        margin: pv["margin"].as_u64().unwrap() as u8,
    };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let mut store = Store::default();
        for (i, v) in q["records"].as_array().unwrap().iter().enumerate() {
            store.records[i] = loader::hex(v).try_into().unwrap();
        }
        store.active = q["active"].as_u64().unwrap() as u8;
        store.allocated = q["allocated"].as_u64().unwrap() as u8;
        let blobs: Vec<EncodedBlob> = q["blobs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| loader::hex(v).try_into().unwrap())
            .collect();
        let frame = transition::Context {
            posture: q["posture"].as_u64().unwrap() as u8,
            high_noise: q["high_noise"].as_u64().unwrap() as u8,
            frame_flag: q["frame_flag"].as_u64().unwrap() as u8,
            frame_position: [15., 21.],
            detection_count: q["detection_count"].as_u64().unwrap() as usize,
            virtual_region: Some([1., 0., 30., 0., 42.]),
        };
        let mut writes = Vec::new();
        let palm_hit = q["palm_hit"] == true;
        let result = match q["op"].as_str().unwrap() {
            "pen" => {
                let mut state = pen_rejection::State {
                    total: q["pen_total"].as_u64().unwrap() as u32,
                    count: q["pen_count"].as_u64().unwrap() as u32,
                    learned: q["pen_learned"].as_i64().unwrap() as i16,
                    active: q["pen_active"].as_u64().unwrap() as u8,
                };
                let mut pen = pen_rejection::Frame {
                    present: frame.frame_flag,
                    position: frame.frame_position,
                    orientation: q["orientation"].as_i64().unwrap() as i32,
                    side: q["side"].as_u64().unwrap() as u8,
                    angle: q["angle"].as_u64().unwrap() as u16,
                    valid: q["valid"].as_u64().unwrap() as u8,
                    category: q["category"].as_u64().unwrap() as u32,
                    ..Default::default()
                };
                pen_rejection::reject(&mut store, &pp, &mut state, &mut pen);
                json!({"state":[state.total as i64,state.count as i64,state.learned as i64,state.active as i64],"counts":[pen.radial_count,pen.border_count,pen.processed_count],"histogram":pen.histogram})
            }
            "postpolicies" => {
                let heat = vec![q["heat_value"].as_u64().unwrap() as u8; 43 * 288];
                let mut labels = vec![1; 43 * 288];
                let parents = std::array::from_fn(|i| i as u8);
                let post = &profile["post"];
                let proximity = postpolicy::Proximity {
                    radii: std::array::from_fn(|i| {
                        post["proximity_radii"][i].as_f64().unwrap() as f32
                    }),
                    age_limit: post["proximity_age"].as_u64().unwrap() as u16,
                    source: frame.posture,
                    orientation_count: 2,
                    frame_mode: 1,
                    labels: &labels,
                    parents: &parents,
                    palm_count: 1,
                    proximity_count: 1,
                };
                let passes =
                    postpolicy::proximity(&mut store, &blobs, &proximity, |_| palm_hit).unwrap();
                postpolicy::grip(
                    &mut store,
                    frame.detection_count,
                    &postpolicy::Grip {
                        enabled: true,
                        width: 4,
                        top: 4,
                        short: 30,
                        long: 42,
                        ignored_bottom: 4,
                    },
                );
                postpolicy::terminal(&mut store);
                let suspension = loader::hex(&post["suspension"]["__bytes__"]);
                postpolicy::suspend(
                    &mut store,
                    &blobs,
                    &suspension,
                    frame.posture,
                    frame.frame_position,
                    frame.frame_flag,
                    |_| palm_hit,
                )
                .unwrap();
                let padding = postpolicy::Padding {
                    heat: &heat,
                    parents: &parents,
                    signals: &signals,
                    dimensions: [30, 42],
                    ratio: post["padding_ratio"].as_f64().unwrap() as f32,
                    baseline: post["padding_baselines"][usize::from(frame.high_noise == 1)]
                        .as_f64()
                        .unwrap() as f32,
                    virtual_baseline: post["virtual_baseline"].as_f64().unwrap() as f32,
                    high_noise: frame.high_noise,
                    virtual_region: frame.virtual_region,
                };
                postpolicy::pad(&mut store, &blobs, &mut labels, &padding).unwrap();
                json!({"passes":passes,"labels":format!("{:x}",Sha256::digest(&labels))})
            }
            "reports" => {
                let heat = vec![q["heat_value"].as_u64().unwrap() as u8; 43 * 288];
                let labels = vec![1; 43 * 288];
                let parents = std::array::from_fn(|i| i as u8);
                let rows = std::array::from_fn(|i| (i % 10) as u8);
                let rf = reports::Frame {
                    heat: &heat,
                    labels: &labels,
                    parents: &parents,
                    rows: &rows,
                    noise: q["noise"].as_u64().unwrap() as u16,
                    source: frame.detection_count,
                    posture: frame.posture,
                    virtual_region: frame.virtual_region,
                };
                let mut reports = reports::Reports {
                    data: loader::hex(&q["report_data"]),
                };
                reports::assemble(&mut store, &blobs, &mut reports, &rp, &rf, |_| palm_hit)
                    .unwrap();
                let pairs = reports.group(&mut store, 4.).unwrap();
                json!({"data":reports.data.iter().map(|b|format!("{b:02x}")).collect::<String>(),"pairs":pairs})
            }
            "classify" => {
                transition::classify(
                    &mut store,
                    &blobs,
                    &policy,
                    &signals,
                    &frame,
                    |_| palm_hit,
                    |b, flag| writes.push(json!([b[0x41], flag])),
                )
                .unwrap();
                Value::Null
            }
            "unmatched" => {
                let mut context = tap::Context::default();
                let frame = tap::Frame {
                    posture: frame.posture,
                    frame_flag: frame.frame_flag,
                    detection_count: frame.detection_count,
                    virtual_region: frame.virtual_region,
                };
                let decisions = tap::unmatched(
                    &mut store,
                    &tap_profile,
                    &mut context,
                    &frame,
                    &signals,
                    |_, _| palm_hit,
                )
                .unwrap();
                json!({"decisions":decisions,"palm_gate":context.palm_gate})
            }
            "postprocess" => {
                let mut palm = palm::Palm::new(palm_profile.clone()).unwrap();
                palm.remaining = 50;
                palm.current = 100;
                palm.previous = 90;
                palm.active = frame.posture;
                let mut post = palm::Postprocess::default();
                let counts = post.run(&mut store, &mut palm);
                json!({"counts":counts,"state":post.state.to_vec(),"palm":[palm.remaining,palm.current,palm.previous,palm.active as u16]})
            }
            "prepare" => {
                let mut palm = palm::Palm::new(palm_profile.clone()).unwrap();
                palm.remaining = 50;
                palm.current = 100;
                palm.previous = 90;
                let mut pending = palm::Pending {
                    counter: q["counter"].as_u64().unwrap() as u16,
                };
                let mut otfc = Otfc {
                    enabled: true,
                    threshold: 0.1,
                    delay: 3,
                    limits: [10; 2],
                    quality_limit: 100,
                    aggregate: [1, 2, 3, 4],
                    allowed: [0; 3],
                };
                let prep = palm::Preparation {
                    pending_limit: 20,
                    pending_gate: 5,
                    high_noise_threshold: 100,
                };
                let result = palm::prepare(
                    &mut store,
                    &mut palm,
                    &mut otfc,
                    &mut pending,
                    q["sequence"].as_u64().unwrap() as u16,
                    &[10, q["noise"].as_u64().unwrap() as u16],
                    frame.frame_flag,
                    frame.posture,
                    &prep,
                );
                json!({"result":result,"pending":pending.counter,"allowed":otfc.allowed,"aggregate":otfc.aggregate,"palm":[palm.remaining,palm.current,palm.previous,palm.active as u16]})
            }
            _ => panic!("invalid operation"),
        };
        let mut hash = Sha256::new();
        for t in store.records.iter() {
            hash.update(t);
        }
        writeln!(out,"{}",json!({"result":result,"active":store.active,"allocated":store.allocated,"records_sha256":format!("{:x}",hash.finalize()),"writes":writes})).unwrap();
        out.flush().unwrap();
    }
}
