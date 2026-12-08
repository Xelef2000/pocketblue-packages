//! Physical sensor coordinates before tracking. Desktop mapping is separate.
use crate::detection::{float, putf};
use crate::tracker_store::Report;
pub struct Geometry {
    pub pitches: [f32; 2],
    pub lengths: [f32; 2],
    pub counts: [u16; 2],
    pub edge_counts: [u16; 2],
    pub edge_pitches: [f64; 2],
    pub flips: [u8; 2],
    pub topology: u8,
    pub seam_axis: usize,
    pub seam_threshold: f32,
    pub seam_index: u16,
    pub seam_origin: f32,
}
pub struct Aspect {
    pub scales: [f32; 2],
    pub origins: [f32; 2],
    pub lengths: [f32; 2],
    pub enabled: u8,
}
pub struct Stretch {
    pub coefficients: [[f32; 8]; 2],
    pub panel_lengths: [f32; 2],
    pub total_lengths: [f32; 2],
    pub gap: f32,
    pub stitch_axis: usize,
    pub topology: u8,
    pub stitched: u8,
    pub region_axis: usize,
    pub region_length: f32,
    pub gain: f64,
    pub offset: f64,
}
pub struct Crop {
    pub lengths: [f32; 2],
    pub thresholds: [f32; 4],
    pub allowance: f32,
    pub enabled: u8,
}
pub struct Profile {
    pub geometry: Geometry,
    pub aspect: Aspect,
    pub offsets: [f32; 2],
    pub sine: f32,
    pub cosine: f32,
    pub rotate: u8,
    pub offset: u8,
    pub region_offsets: Vec<f32>,
    pub offset_axis: usize,
    pub topology: u8,
    pub region_axis: usize,
    pub region_length: f32,
    pub stretch: Option<Stretch>,
    pub crop: Crop,
    pub weak_limit: u16,
    pub weak_mode: u8,
    pub weak_thresholds: Vec<f32>,
    pub weak_rows: Vec<u8>,
}
fn region(xy: [f32; 2], topology: u8, axis: usize, length: f32) -> Result<usize, &'static str> {
    if topology > 2 || axis > 1 || !xy.iter().chain([length].iter()).all(|v| v.is_finite()) {
        return Err("Invalid physical region");
    }
    Ok(if topology == 2 {
        usize::from(xy[axis] > length * 0.5)
    } else {
        topology as usize
    })
}
pub fn antenna(position: f32, axis: usize, p: &Geometry) -> Result<f32, &'static str> {
    if axis > 1 || p.seam_axis > 1 || !position.is_finite() {
        return Err("Invalid antenna coordinate");
    }
    let mut x = position;
    if p.edge_counts.iter().any(|v| *v != 0) {
        x += 0.5;
    }
    let pitch = p.pitches[axis];
    let n = p.edge_counts[axis];
    let mut result = if n != 0 {
        let near = x.min(n as f32);
        let middle = (x - near).min((i32::from(p.counts[axis]) - 2 * i32::from(n)) as f32);
        let far = (x - (near + middle)).min(n as f32);
        (p.edge_pitches[axis] * f64::from(near + far) + f64::from(pitch * middle)) as f32
    } else {
        x * pitch
    };
    if p.topology == 2 && p.seam_axis == axis && x > p.seam_threshold {
        result = p.seam_origin + pitch * (x - p.seam_index as f32);
    }
    if p.flips[axis] == 1 {
        result = p.lengths[axis] - result;
    }
    Ok(result)
}
pub fn stretch(mut xy: [f32; 2], radius: f32, p: &Stretch) -> Result<[f32; 2], &'static str> {
    if p.stitch_axis > 1 || !radius.is_finite() {
        return Err("Invalid stretch input");
    }
    let selected = region(xy, p.topology, p.region_axis, p.region_length)?;
    let joined = p.topology == 2 && p.stitched == 1;
    let origin = p.panel_lengths[p.stitch_axis] + p.gap;
    if joined && selected == 1 {
        xy[p.stitch_axis] -= origin;
    }
    let cfg = p.coefficients[selected];
    for axis in 0..2 {
        let mut extent = cfg[axis * 4] + radius;
        let mut distance = xy[axis];
        let far = distance >= extent;
        if far {
            distance = p.panel_lengths[axis] - xy[axis];
            extent = radius + cfg[axis * 4 + 2];
        }
        if distance < extent {
            let shift = ((radius as f64 * p.gain + p.offset)
                + cfg[axis * 4 + if far { 3 } else { 1 }] as f64) as f32;
            let denominator = extent - shift;
            if denominator == 0. {
                return Err("Singular stretch configuration");
            }
            let corrected = (extent * distance - extent * shift) / denominator;
            xy[axis] = if far {
                p.panel_lengths[axis] - corrected
            } else {
                corrected
            };
        }
    }
    if joined {
        if selected == 1 {
            xy[p.stitch_axis] += origin;
        }
        if region(xy, p.topology, p.region_axis, p.region_length)? != selected {
            xy[p.stitch_axis] = p.total_lengths[p.stitch_axis] * 0.5;
        }
    }
    Ok(xy)
}
#[derive(Default)]
pub struct Detected {
    pub dropped: u8,
}
impl Detected {
    pub fn prepare(
        &mut self,
        reports: &[Report],
        p: &Profile,
        noise: &[u16],
        single: u8,
    ) -> Result<Vec<Report>, &'static str> {
        if reports.is_empty() {
            self.dropped = 0;
            return Ok(Vec::new());
        }
        let mut incoming = reports.to_vec();
        for r in &mut incoming {
            r.copy_within(0..8, 8);
            let mut x = antenna(float(r, 0), 0, &p.geometry)?;
            let mut y = antenna(float(r, 4), 1, &p.geometry)?;
            if p.aspect.enabled != 0 {
                if p.aspect.enabled & 1 != 0 {
                    x = (x - p.aspect.origins[0]) * p.aspect.scales[0];
                }
                if p.aspect.enabled & 2 != 0 {
                    y = (y - p.aspect.origins[1]) * p.aspect.scales[1];
                }
                if x < 0. || x > p.aspect.lengths[0] || y < 0. || y > p.aspect.lengths[1] {
                    x = 9999.9;
                    y = 9999.9;
                    r[0x2d] = 0;
                    self.dropped = 1;
                }
            }
            putf(r, 0, x);
            putf(r, 4, y);
        }
        if p.rotate != 0 || p.offset != 0 {
            for r in &mut incoming {
                if r[0x2d] == 0 {
                    continue;
                }
                let (mut x, mut y) = (float(r, 0), float(r, 4));
                let mut offsets = p.offsets;
                if !p.region_offsets.is_empty() {
                    let selected = region([x, y], p.topology, p.region_axis, p.region_length)?;
                    if p.offset_axis > 1 {
                        return Err("Invalid offset axis");
                    }
                    offsets[p.offset_axis] += *p
                        .region_offsets
                        .get(selected)
                        .ok_or("Missing region offset")?;
                }
                if p.offset == 1 {
                    x -= offsets[0];
                    y -= offsets[1];
                }
                if p.rotate == 1 {
                    (x, y) = (x * p.cosine + y * p.sine, y * p.cosine - x * p.sine);
                }
                putf(r, 0, x);
                putf(r, 4, y);
            }
        }
        if let Some(stretch_profile) = &p.stretch {
            for r in &mut incoming {
                if r[0x2d] != 0 {
                    let xy = stretch([float(r, 0), float(r, 4)], float(r, 0x10), stretch_profile)?;
                    putf(r, 0, xy[0]);
                    putf(r, 4, xy[1]);
                }
            }
        }
        for r in &mut incoming {
            let (mut x, mut y) = (float(r, 0), float(r, 4));
            let mut boundary = 4;
            let mut distance = -1.;
            let c = &p.crop;
            if x < 0. {
                boundary = 0;
                distance = -x;
                x = 0.;
            } else if x > c.lengths[0] {
                boundary = 2;
                distance = x - c.lengths[0];
                x = c.lengths[0];
            }
            if y < 0. {
                boundary = 1;
                distance = -y;
                y = 0.;
            } else if y > c.lengths[1] {
                boundary = 3;
                distance = y - c.lengths[1];
                y = c.lengths[1];
            }
            let rejected = c.enabled == 1
                && single == 0
                && boundary != 4
                && distance
                    > c.thresholds[boundary] - if self.dropped == 1 { c.allowance } else { 0. };
            putf(r, 0, x);
            putf(r, 4, y);
            if rejected {
                r[0x2d] = 0;
            }
            self.dropped = u8::from(rejected);
        }
        if single != 1 {
            for r in &mut incoming {
                if r[0x29] != 0 {
                    continue;
                }
                let band = if matches!(p.weak_mode, 0 | 2) {
                    let y = float(r, 4);
                    p.weak_thresholds
                        .iter()
                        .position(|v| *v < y)
                        .unwrap_or(p.weak_thresholds.len())
                } else {
                    let row = ((float(r, 12) + 0.5) as i32) as u32 as usize;
                    *p.weak_rows.get(row).ok_or("Invalid weak-signal row")? as usize
                };
                if p.weak_limit < *noise.get(band).ok_or("Missing weak-signal noise")? {
                    r[0x2d] = 0;
                }
            }
        }
        Ok(incoming)
    }
}
