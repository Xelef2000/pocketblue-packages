//! Model scores and ordered overrides. Numeric classes are not final contacts.
use crate::features::Batch;
#[derive(Clone)]
pub struct QuadraticModel {
    pub mean: [f32; 10],
    pub transform: [[f32; 10]; 10],
    pub normalizer: f32,
    pub prior: f32,
    pub palm_prior: f32,
    pub maximum_count: u16,
}
#[derive(Clone)]
pub struct ThumbModel {
    pub limits: [[f32; 2]; 3],
    pub minimum_signal: f32,
}
pub struct Profile {
    pub base_masks: [u8; 10],
    pub mode_masks: [u8; 10],
    pub models: [QuadraticModel; 4],
    pub penalties: [f32; 2],
    pub small_limits: [f32; 3],
    pub small_scores: [f32; 4],
    pub thumbs: [ThumbModel; 3],
    pub edge_penalty: i32,
    pub thumb_biases: [i32; 4],
}
#[derive(Debug)]
pub struct Classified {
    pub index: usize,
    pub scores: [f32; 4],
    pub path: Vec<&'static str>,
}
#[derive(Debug)]
pub struct Classification {
    pub blobs: Vec<Classified>,
    pub occupied_rows: Vec<u8>,
    pub occupied: bool,
}
#[derive(Default)]
pub struct Context {
    pub high_noise: u8,
    pub palm_active: u8,
    pub bias: f32,
    pub virtual_region: Option<[f32; 5]>,
}
fn quadratic(
    values: [f32; 10],
    masks: [u8; 10],
    m: &QuadraticModel,
    c: &Context,
    count: u16,
) -> f32 {
    if count > m.maximum_count {
        return -9999.;
    }
    let delta: [f32; 10] = std::array::from_fn(|i| {
        if masks[i] == 0 {
            values[i] - m.mean[i]
        } else {
            0.
        }
    });
    let mut energy = 0f32;
    for i in 0..10 {
        let mut projection = 0f32;
        for (j, value) in delta.iter().enumerate().skip(i) {
            projection += m.transform[i][j] * value;
        }
        energy += projection * projection;
    }
    let prior = if c.palm_active == 1 {
        m.palm_prior
    } else {
        m.prior
    };
    let base = c.bias + (prior - m.normalizer * 0.5);
    base - energy * 0.5
}
pub fn classify(
    features: &Batch,
    signals: &[f32; 256],
    p: &Profile,
    height: usize,
    c: &Context,
) -> Result<Classification, &'static str> {
    if height == 0 || height > 288 {
        return Err("Invalid classification height");
    }
    let mut result = Classification {
        blobs: Vec::new(),
        occupied_rows: vec![0; height.div_ceil(8)],
        occupied: false,
    };
    for (index, feature) in features.blobs.iter().enumerate() {
        let blob = &feature.component;
        if blob.label == 0 || blob.state & 254 == 4 {
            continue;
        }
        let [x0, y0, x1, y1] = blob.bounds;
        if y0 > y1 || y1 >= height {
            return Err("Invalid classification bounds");
        }
        for row in y0..=y1 {
            result.occupied_rows[row >> 3] |= 1 << (row & 7);
        }
        let t = feature.topography;
        let values = [
            feature.area as f32,
            t[0][1] as f32,
            t[1][1] as f32,
            t[2][1] as f32,
            t[0][0] as f32,
            t[1][0] as f32,
            t[2][0] as f32,
            feature.shape[0],
            feature.shape[1],
            feature.halo,
        ];
        let mut masks = std::array::from_fn(|i| p.base_masks[i] | (p.mode_masks[i] & c.high_noise));
        if values[9] == 100. {
            masks[9] = 1;
        }
        let mut scores =
            std::array::from_fn(|i| quadratic(values, masks, &p.models[i], c, blob.count));
        let mut path = Vec::new();
        let signal = signals[blob.minimum as usize];
        let primary = feature.peaks.len();
        let kind = feature.active_peaks;
        if primary == 1 || kind == 1 {
            scores[3] -= p.penalties[usize::from(primary != 1)];
            path.push("penalty");
        }
        if c.palm_active == 0 {
            if ((x1 - x0) as f32) < p.small_limits[0]
                && ((y1 - y0) as f32) < p.small_limits[1]
                && blob.count < 7
                && signal > p.small_limits[2]
            {
                scores = p.small_scores;
                path.push("small");
            }
            for k in [2usize, 1, 0] {
                if (k == 2 && feature.flags[2] != 1) || (k == 1 && feature.flags[1] != 1) {
                    continue;
                }
                path.push(["thumb-0", "thumb-1", "thumb-2"][k]);
                let model = &p.thumbs[k];
                let f = [feature.area as f32, feature.shape[1], feature.shape[0]];
                if f.iter()
                    .zip(model.limits)
                    .all(|(value, [low, high])| low <= *value && *value <= high)
                    && signal >= model.minimum_signal
                    && kind < 2
                {
                    let penalty = if feature.flags[0] == 1 {
                        p.edge_penalty as f32
                    } else {
                        0.
                    };
                    scores = std::array::from_fn(|i| {
                        let value = if i == 2 {
                            (-(p.thumb_biases[i] as i64)) as f32
                        } else {
                            -0.5 - p.thumb_biases[i] as f32
                        };
                        value - penalty
                    });
                    break;
                }
            }
        }
        let inside = c
            .virtual_region
            .is_some_and(|[enabled, xmin, xmax, ymin, ymax]| {
                enabled == 1.
                    && xmin <= feature.position[0]
                    && feature.position[0] <= xmax
                    && ymin <= feature.position[1]
                    && feature.position[1] <= ymax
            });
        if inside && kind == 2 && (t[1][0], t[2][0]) == (2, 2) {
            scores[3] += 100.;
            path.push("virtual");
        }
        result.blobs.push(Classified {
            index,
            scores,
            path,
        });
    }
    result.occupied = !result.blobs.is_empty();
    Ok(result)
}
