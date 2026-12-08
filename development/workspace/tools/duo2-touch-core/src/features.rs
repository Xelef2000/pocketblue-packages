//! Owned geometric features. Classification and persistent tracking are separate.
use crate::segmentation::{self, Component, Profile as ScanProfile, Segmentation, Subscan};
type Result<T> = std::result::Result<T, &'static str>;
#[derive(Clone, Debug)]
pub struct Profile {
    pub area_limit: u16,
    pub large_limit: u16,
    pub palm_large_limit: u16,
    pub margin: f32,
    pub topology: u8,
    pub seam_enabled: u8,
    pub seam: usize,
    pub pitches: [f32; 2],
    pub radius_gain: f32,
    pub peak_tolerance: f32,
    pub short_saddles: [f32; 3],
    pub long_distance: usize,
    pub long_ratio: f32,
    pub topology_offset: f32,
    pub topology_base: f32,
    pub topology_gains: [f32; 3],
    pub halo_scale: f32,
    pub halo_ratios: [f32; 2],
    pub axis_mode: u8,
    pub large_area: u16,
    pub large_topography: [[u8; 2]; 3],
    pub large_shape: [f32; 2],
    pub peak_capacity: usize,
    pub topography_blob_limit: usize,
    pub topography_pair_capacity: usize,
    pub eligibility_threshold: f32,
}
#[derive(Clone, Debug)]
pub struct Blob {
    pub component: Component,
    pub position: [f32; 2],
    pub radius: f32,
    pub border: u8,
    pub flags: [u8; 4],
    pub angle: i16,
    pub peaks: Vec<[usize; 3]>,
    pub active_peaks: usize,
    pub pen_rejected: u8,
    pub forced: u8,
    pub halo_sum: f32,
    pub halo: f32,
    pub shape: [f32; 2],
    pub topography: [[u8; 2]; 3],
    pub area: u16,
}
#[derive(Debug)]
pub struct Batch {
    pub status: u32,
    pub boundary_error: Option<i32>,
    pub blobs: Vec<Blob>,
    pub roots: [u8; 256],
    pub active_count: u8,
    pub vectors: [[i32; 4]; 4],
}
struct Plane<'a> {
    heat: &'a [u8],
    signals: &'a [f32; 256],
    width: usize,
    height: usize,
}
impl Plane<'_> {
    fn signal(&self, x: usize, y: usize) -> f32 {
        self.signals[self.heat[y * 288 + x] as usize]
    }
    fn neighbors(&self, x: usize, y: usize, tolerance: f32) -> (u8, u8, [usize; 2]) {
        let center = self.signal(x, y);
        let (mut lower, mut close, mut partner) = (0, 0, [0; 2]);
        for [u, v] in [
            [x.wrapping_sub(1), y],
            [x + 1, y],
            [x, y.wrapping_sub(1)],
            [x, y + 1],
        ] {
            let value = if u < self.width && v < self.height {
                self.signal(u, v)
            } else {
                0.
            };
            if center > value + tolerance {
                lower += 1;
            } else if (center - value).abs() < tolerance {
                close += 1;
                partner = [u, v];
            }
        }
        (lower, close, partner)
    }
    fn is_peak(&self, x: usize, y: usize, tolerance: f32) -> Result<bool> {
        let (lower, close, [u, v]) = self.neighbors(x, y, tolerance);
        if lower == 4 {
            return Ok(true);
        }
        if lower != 3 || close != 1 {
            return Ok(false);
        }
        if u >= self.width || v >= self.height {
            return Err("Plateau outside heatmap");
        }
        let (l, c, _) = self.neighbors(u, v, tolerance);
        if (l, c) != (3, 1) {
            return Ok(false);
        }
        let (first, second) = (self.signal(x, y), self.signal(u, v));
        Ok(first > second || (first == second && x + y * self.width < u + v * self.width))
    }
    fn radius(&self, bounds: [usize; 4], border: u8, forced: u8, p: &Profile) -> Result<f32> {
        if border == 5 || forced == 1 {
            return Ok(4.5);
        }
        let rows = matches!(border, 0 | 2 | 4);
        let [x0, y0, x1, y1] = bounds;
        let mut best = 0f32;
        let (outer, inner) = if rows {
            (y0..=y1, x0..=x1)
        } else {
            (x0..=x1, y0..=y1)
        };
        for line in outer {
            let (mut total, mut peak) = (0f32, 0f32);
            for point in inner.clone() {
                let weight = if rows {
                    self.signal(point, line)
                } else {
                    self.signal(line, point)
                };
                total += weight;
                if weight > peak {
                    peak = weight;
                }
            }
            if peak == 0. {
                return Err("Zero peak profile");
            }
            let ratio = total / peak;
            if ratio > best {
                best = ratio;
            }
        }
        Ok(((p.pitches[usize::from(!rows)] * 0.5) * best) * p.radius_gain)
    }
    fn suppress(&self, peaks: &mut [[usize; 3]], p: &Profile) {
        for i in 0..peaks.len() {
            for j in i + 1..peaks.len() {
                let [x, y, _] = peaks[i];
                let [u, v, _] = peaks[j];
                let d = x.abs_diff(u).pow(2) + y.abs_diff(v).pow(2);
                let (valley, gain) = match d {
                    2 => (self.signal(x, v) + self.signal(u, y), p.short_saddles[0]),
                    4 => {
                        let mid = self.signal((x + u) / 2, (y + v) / 2);
                        (mid + mid, p.short_saddles[1])
                    }
                    5 => (
                        if y.abs_diff(v) == 2 {
                            self.signal(x, (y + v) / 2) + self.signal(u, (y + v) / 2)
                        } else {
                            self.signal((x + u) / 2, y) + self.signal((x + u) / 2, v)
                        },
                        p.short_saddles[2],
                    ),
                    _ => continue,
                };
                let (first, second) = (self.signal(x, y), self.signal(u, v));
                if valley > 0. && first + second < valley * gain {
                    let loser = if second < first || (second == first && x + y * 288 < u + v * 288)
                    {
                        j
                    } else {
                        i
                    };
                    peaks[loser][2] = 0;
                }
            }
        }
        for i in 0..peaks.len() {
            for j in i + 1..peaks.len() {
                let [x, y, active] = peaks[i];
                let [u, v, other] = peaks[j];
                if active != 1 || other != 1 {
                    continue;
                }
                let (mut dx, mut dy) = (x.abs_diff(u), y.abs_diff(v));
                let distance = dx * dx + dy * dy;
                if distance <= 5 || distance >= p.long_distance {
                    continue;
                }
                let (sx, sy) = (if u >= x { 1 } else { -1 }, if v >= y { 1 } else { -1 });
                let (mut px, mut py, mut valley) = (x as i32, y as i32, 1f32);
                while px != u as i32 || py != v as i32 {
                    if dx == 0 {
                        py += sy;
                        dy -= 1;
                    } else if dy == 0
                        || self.signal(px as usize, (py + sy) as usize)
                            <= self.signal((px + sx) as usize, py as usize)
                    {
                        px += sx;
                        dx -= 1;
                    } else {
                        py += sy;
                        dy -= 1;
                    }
                    valley = valley.min(self.signal(px as usize, py as usize));
                }
                let (first, second) = (self.signal(x, y), self.signal(u, v));
                if first + second < valley * (p.long_ratio + p.long_ratio) {
                    let loser = if second < first || (second == first && x + y * 288 < u + v * 288)
                    {
                        j
                    } else {
                        i
                    };
                    peaks[loser][2] = 0;
                }
            }
        }
        for peak in peaks {
            if peak[2] == 1 && self.signal(peak[0], peak[1]) <= 0.04 {
                peak[2] = 0;
            }
        }
    }
    #[allow(clippy::too_many_arguments)]
    fn halo(
        &self,
        bounds: [usize; 4],
        label: u8,
        labels: &[u8],
        peak: f32,
        baseline: f32,
        border: bool,
        p: &Profile,
    ) -> Result<[f32; 2]> {
        let [x0, y0, x1, y1] = bounds;
        if x1 - x0 + 1 >= 11 || y1 - y0 + 1 >= 11 {
            return Ok([0., 100.]);
        }
        if peak <= 0. {
            return Err("Nonpositive halo peak");
        }
        let mut cells = vec![5u8; self.width * self.height];
        let region = |pad: usize| {
            (y0.saturating_sub(pad)..(y1 + pad + 1).min(self.height)).flat_map(move |y| {
                (x0.saturating_sub(pad)..(x1 + pad + 1).min(self.width)).map(move |x| (x, y))
            })
        };
        let neighbors = |x: usize, y: usize| {
            [
                (x.wrapping_sub(1), y),
                (x, y.wrapping_sub(1)),
                (x + 1, y),
                (x, y + 1),
            ]
        };
        for (x, y) in region(3) {
            let v = labels[y * 288 + x];
            cells[y * self.width + x] = if v == label {
                0
            } else if v == 0 {
                4
            } else {
                5
            };
        }
        let threshold = p.halo_scale * peak;
        if threshold < baseline {
            for (x, y) in region(0) {
                if cells[y * self.width + x] == 0 {
                    for (u, v) in neighbors(x, y) {
                        if u < self.width
                            && v < self.height
                            && cells[v * self.width + u] == 4
                            && threshold < self.signal(u, v)
                        {
                            cells[v * self.width + u] = 1;
                        }
                    }
                }
            }
        }
        let mut total = 0f32;
        for (index, ratio) in p.halo_ratios.iter().enumerate() {
            let level = index + 1;
            let cutoff = ratio - 0.0001;
            for (x, y) in region(level) {
                if cells[y * self.width + x] as usize <= level {
                    let center = self.signal(x, y);
                    for (u, v) in neighbors(x, y) {
                        if u >= self.width || v >= self.height || cells[v * self.width + u] != 4 {
                            continue;
                        }
                        let value = self.signal(u, v);
                        if value < threshold
                            && value < center
                            && center != 0.
                            && cutoff < value / center
                        {
                            cells[v * self.width + u] = (level + 1) as u8;
                            total += value;
                        }
                    }
                }
            }
        }
        let mut feature = total / peak;
        if border {
            feature += feature;
        }
        Ok([total, feature])
    }
}
fn border(
    bounds: [usize; 4],
    position: [f32; 2],
    dimensions: [usize; 2],
    palm: u8,
    p: &Profile,
) -> (u8, [u8; 4]) {
    let [x0, y0, x1, y1] = bounds;
    let [w, h] = dimensions;
    let [x, y] = position;
    let mut flags = [0; 4];
    let side = x0 == 0 || x1 == w - 1;
    let mut code = if x0 == 0 {
        1
    } else if side {
        3
    } else {
        0
    };
    if y0 == 0 || y1 == h - 1 {
        code = if y0 == 0 { 2 } else { 4 };
        flags[1] = 1;
        if side {
            flags[2] = 1;
            code = 5;
        }
    } else if side {
        flags[1] = 1;
        if p.topology == 2 && p.seam_enabled == 1 && (y0 == p.seam || y1 + 1 == p.seam) {
            flags[3] = 1;
        }
    }
    let threshold = if palm == 1 { p.margin + 0.5 } else { p.margin };
    if x <= threshold
        || y <= threshold
        || x >= (w - 1) as f32 - threshold
        || y >= (h - 1) as f32 - threshold
    {
        flags[0] = 1;
    }
    (code, flags)
}
/// atan is explicit: the replay uses double-precision atan rounded to binary32.
pub fn shape(
    xx: f32,
    yy: f32,
    xy: f32,
    total: f32,
    count: u16,
    axis_mode: u8,
) -> Result<(i16, [f32; 2])> {
    if total <= 0. {
        return Err("Invalid shape total");
    }
    let reciprocal = 1. / total;
    let (mut a, mut b, c) = (yy * reciprocal, xx * reciprocal, xy * reciprocal);
    if axis_mode != 1 {
        std::mem::swap(&mut a, &mut b);
    }
    let trace = a + b;
    let determinant = a * b - c * c;
    let discriminant = trace * trace + determinant * (-4.);
    let root = if discriminant < 0. {
        f32::NAN
    } else {
        discriminant.sqrt()
    };
    let mut low = (trace - root) * 0.5;
    if !low.is_nan() {
        low = low.max(0.);
    }
    let high = (trace + root) * 0.5;
    // Keep NaNs rather than Rust's numeric f32::min/max behavior.
    let (low, high) = if low > high { (high, low) } else { (low, high) };
    let mut angle = 0i32;
    let mut minor = 1.15f32;
    let gain = 4.6188f32;
    if a == b {
        if a != 0. {
            minor = low.sqrt() * gain;
        }
    } else if a == 0. {
        angle = 9000;
    } else if b != 0. {
        let slope = (c + c) / (a - b);
        let theta = (slope as f64).atan() as f32;
        let degrees = ((theta * 0.5) * 18000.) / std::f32::consts::PI;
        let offset = if a <= b || c == 0. {
            9000.
        } else if c > 0. {
            0.
        } else {
            18000.
        };
        angle = (degrees + offset) as i32;
        if axis_mode == 1 {
            let adjusted = angle + 9000;
            angle = if ((adjusted >> 4) & 0xfff) >= 0x465 {
                angle - 9000
            } else {
                adjusted
            };
        }
        minor = low.sqrt() * gain;
    }
    if minor < 1. {
        minor = 1.15;
    }
    let mut major = if a == 0. && b == 0. {
        1.15
    } else {
        high.sqrt() * gain
    };
    if major < 1. {
        major = 1.15;
    }
    let compactness = if count > 1 {
        (trace * (2. * std::f64::consts::PI) as f32) / (count - 1) as f32
    } else {
        1.
    };
    let aspect = major / minor;
    Ok((
        angle as i16,
        [
            if aspect.is_nan() {
                f32::from_bits(0x7fc00000)
            } else {
                aspect
            },
            compactness,
        ],
    ))
}
#[allow(clippy::too_many_arguments)]
pub fn extract(
    scan: &Segmentation,
    heat: &[u8],
    dimensions: [usize; 2],
    s: &ScanProfile,
    p: &Profile,
    palm: u8,
    pen: Option<[f32; 2]>,
) -> Result<Batch> {
    let [width, height] = dimensions;
    if !scan.finalized
        || width == 0
        || width > 288
        || height == 0
        || height >= 288
        || heat.len() < (height + 1) * 288
        || scan.labels.len() < (height + 1) * 288
    {
        return Err("Invalid feature plane");
    }
    if p.peak_capacity > 4096 {
        return Err("Invalid peak capacity");
    }
    let plane = Plane {
        heat,
        signals: &s.signals,
        width,
        height,
    };
    let mut batch = Batch {
        status: 0,
        boundary_error: None,
        blobs: scan
            .components
            .iter()
            .cloned()
            .map(|component| Blob {
                component,
                position: [0.; 2],
                radius: 0.,
                border: 0,
                flags: [0; 4],
                angle: 0,
                peaks: Vec::new(),
                active_peaks: 0,
                pen_rejected: 0,
                forced: 0,
                halo_sum: 0.,
                halo: 0.,
                shape: [0.; 2],
                topography: [[0; 2]; 3],
                area: 0,
            })
            .collect(),
        roots: scan.roots,
        active_count: scan.active_count,
        vectors: scan.vectors,
    };
    for feature in &mut batch.blobs {
        let blob = &mut feature.component;
        if blob.label == 0 || blob.state & 254 == 4 {
            continue;
        }
        let inverse = 1. / blob.moments[0];
        feature.position = [blob.moments[2] * inverse, blob.moments[3] * inverse];
        if let Some([px, py]) = pen {
            let dx = feature.position[0] - px;
            let dy = feature.position[1] - py;
            if dx * dx + dy * dy < 36. {
                feature.pen_rejected = 1;
                for root in &mut batch.roots {
                    if *root == blob.label {
                        *root = 0;
                    }
                }
                blob.state = 5;
                blob.label = 0;
                batch.active_count -= 1;
                continue;
            }
        }
        let strength = s.signals[blob.minimum as usize];
        if strength < 0.04 {
            blob.state = 5;
            blob.label = 0;
            batch.active_count -= 1;
            continue;
        }
        if blob.count >= p.area_limit {
            batch.status = u32::MAX;
            batch.boundary_error = Some(-2000);
            return Ok(batch);
        }
        if blob.count >= p.large_limit || (blob.count >= p.palm_large_limit && palm == 1) {
            feature.position = [
                blob.moments[2] / blob.moments[0],
                blob.moments[3] / blob.moments[0],
            ];
            feature.radius = 4.5;
            feature.area = p.large_area;
            feature.topography = p.large_topography;
            feature.shape = p.large_shape;
            feature.peaks = vec![[0, 0, 0]];
            feature.active_peaks = 1;
            feature.halo = 2.;
            feature.forced = 1;
            continue;
        }
        (feature.border, feature.flags) =
            border(blob.bounds, feature.position, dimensions, palm, p);
        feature.radius = plane.radius(blob.bounds, feature.border, feature.flags[3], p)?;
        let [x0, y0, x1, y1] = blob.bounds;
        let inv = 1. / blob.moments[4];
        let cx = blob.moments[6] * inv;
        let cy = inv * blob.moments[7];
        let (mut xx, mut yy, mut xy) = (0f32, 0f32, 0f32);
        for y in y0..=y1 {
            let dy = y as f32 - cy;
            for x in x0..=x1 {
                if batch.roots[scan.labels[y * 288 + x] as usize] != blob.label {
                    continue;
                }
                let weight = plane.signal(x, y);
                let dx = x as f32 - cx;
                let wx = dx * weight;
                xx += dx * wx;
                yy += dy * (dy * weight);
                xy += dy * wx;
                if plane.is_peak(x, y, p.peak_tolerance)? && feature.peaks.len() < p.peak_capacity {
                    feature.peaks.push([x, y, 1]);
                }
            }
        }
        plane.suppress(&mut feature.peaks, p);
        feature.active_peaks = feature.peaks.iter().filter(|p| p[2] == 1).count();
        feature.topography = [[1, blob.count as u8]; 3];
        if strength > p.topology_offset + p.topology_base && x1 - x0 + y1 - y0 + 2 <= 1250 {
            let delta = (strength - p.topology_offset) - p.topology_base;
            for (i, gain) in p.topology_gains.iter().enumerate() {
                let baseline = p.topology_base + delta * gain;
                let mut profile = s.clone();
                profile.levels = vec![(baseline, 0)];
                profile.lower = baseline;
                profile.upper = baseline;
                profile.vectors = batch.vectors;
                profile.blob_limit = p.topography_blob_limit;
                profile.pair_capacity = p.topography_pair_capacity;
                profile.eligibility_threshold = p.eligibility_threshold;
                let sub = segmentation::subscan(
                    heat,
                    width,
                    height,
                    &profile,
                    Subscan {
                        bounds: blob.bounds,
                        labels: &scan.labels,
                        roots: &batch.roots,
                        target: blob.label,
                    },
                )?;
                batch.vectors = sub.vectors;
                if sub.status != 0 {
                    break;
                }
                feature.topography[i] = [sub.active_count, sub.maximum_cells as u8];
            }
        }
        [feature.halo_sum, feature.halo] = plane.halo(
            blob.bounds,
            blob.label,
            &scan.labels,
            strength,
            scan.baseline,
            feature.flags[0] == 1,
            p,
        )?;
        (feature.angle, feature.shape) =
            shape(xx, yy, xy, blob.moments[4], blob.count, p.axis_mode)?;
        feature.area = blob.count;
    }
    Ok(batch)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn zero_variance_and_single_cell_are_finite() {
        assert_eq!(shape(0., 0., 0., 1., 1, 1).unwrap(), (0, [1., 1.]));
        assert!(shape(1., 1., 0., 0., 2, 1).is_err());
    }
}
