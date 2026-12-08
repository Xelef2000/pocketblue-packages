//! Initial connected components over a padded sensor plane.
//! Profile values are caller-owned; this stage does not route desktop input.
#[derive(Clone, Debug)]
pub struct Profile {
    pub levels: Vec<(f32, u32)>,
    pub lower: f32,
    pub upper: f32,
    pub signals: [f32; 256],
    pub junction_threshold: f32,
    pub eligibility_threshold: f32,
    pub pixel_limit: u32,
    pub encoding_offset: f32,
    pub encoding_step: f32,
    pub moment_step: f32,
    pub moment_floor: f32,
    pub vectors: [[i32; 4]; 4],
    pub blob_limit: usize,
    pub pair_capacity: usize,
}
#[derive(Clone, Debug)]
pub struct Component {
    pub moments: [f32; 8],
    pub bounds: [usize; 4],
    pub count: u16,
    pub max_count: u16,
    pub index: usize,
    pub label: u8,
    pub minimum: u8,
    pub state: u8,
}
#[derive(Debug)]
pub struct Segmentation {
    pub status: u32,
    pub boundary_error: Option<i32>,
    pub labels: Vec<u8>,
    pub components: Vec<Component>,
    pub pairs: Vec<(u8, u8)>,
    pub pair_count: usize,
    pub roots: [u8; 256],
    pub visited: u16,
    pub last_index: i32,
    pub last_label: u8,
    pub active_count: u8,
    pub maximum_cells: u16,
    pub finalized: bool,
    pub vectors: [[i32; 4]; 4],
    pub baseline: f32,
}
type Result<T> = std::result::Result<T, &'static str>;
fn moments(signal: f32, baseline: f32, p: &Profile, x: usize, y: usize, floor: bool) -> [f32; 8] {
    let mut adjusted = signal - (baseline + p.moment_step);
    if floor {
        adjusted = adjusted.max(p.moment_floor);
    }
    let mut out = [0.; 8];
    for (i, w) in [adjusted, signal].into_iter().enumerate() {
        out[i * 4..i * 4 + 4].copy_from_slice(&[w, w * w, w * x as f32, w * y as f32]);
    }
    out
}
fn merge(target: &mut Component, delta: [f32; 8], bounds: [usize; 4], count: u16, minimum: u8) {
    for (a, b) in target.moments.iter_mut().zip(delta) {
        *a += b;
    }
    target.bounds = [
        target.bounds[0].min(bounds[0]),
        target.bounds[1].min(bounds[1]),
        target.bounds[2].max(bounds[2]),
        target.bounds[3].max(bounds[3]),
    ];
    target.count = target.count.wrapping_add(count);
    target.minimum = target.minimum.min(minimum);
}
pub fn segment(
    heat: &[u8],
    width: usize,
    height: usize,
    noise: u32,
    p: &Profile,
) -> Result<Segmentation> {
    scan(heat, width, height, noise, p, None)
}
/// Parent-restricted narrow scan used by multi-threshold topography.
pub struct Subscan<'a> {
    pub bounds: [usize; 4],
    pub labels: &'a [u8],
    pub roots: &'a [u8; 256],
    pub target: u8,
}
pub fn subscan(
    heat: &[u8],
    width: usize,
    height: usize,
    p: &Profile,
    area: Subscan<'_>,
) -> Result<Segmentation> {
    scan(heat, width, height, 0, p, Some(area))
}
fn scan(
    heat: &[u8],
    width: usize,
    height: usize,
    noise: u32,
    p: &Profile,
    area: Option<Subscan<'_>>,
) -> Result<Segmentation> {
    if width == 0
        || width > 288
        || height == 0
        || height >= 288
        || heat.len() < (height + 1) * 288
        || !heat.len().is_multiple_of(288)
    {
        return Err("Invalid segmentation storage");
    }
    if p.levels.is_empty()
        || p.levels.len() > 255
        || p.blob_limit == 0
        || p.blob_limit >= 255
        || p.pair_capacity == 0
        || p.pair_capacity > 4096
    {
        return Err("Invalid segmentation capacity");
    }
    if !p
        .signals
        .iter()
        .chain(
            [
                p.lower,
                p.upper,
                p.junction_threshold,
                p.eligibility_threshold,
                p.encoding_offset,
                p.encoding_step,
                p.moment_step,
                p.moment_floor,
            ]
            .iter(),
        )
        .all(|v| v.is_finite())
        || !p.levels.iter().all(|v| v.0.is_finite())
        || p.encoding_step == 0.
    {
        return Err("Invalid segmentation parameters");
    }
    let mut level = 0;
    while level < p.levels.len() - 1 && noise >= p.levels[level].1 {
        level += 1;
    }
    let baseline = p.levels[level].0.max(p.lower).min(p.upper);
    let bounds = area
        .as_ref()
        .map(|a| a.bounds)
        .unwrap_or([0, 0, width - 1, height - 1]);
    let [xmin, ymin, xmax, ymax] = bounds;
    if xmin > xmax || ymin > ymax || xmax >= width || ymax >= height {
        return Err("Invalid scan bounds");
    }
    if let Some(a) = &area {
        if a.labels.len() < height * 288 {
            return Err("Invalid parent storage");
        }
    }
    let label_width = if area.is_some() { xmax - xmin + 1 } else { 288 };
    let label_height = ymax - ymin + 2;
    let label_offset = |x: usize, y: usize| -> Result<usize> {
        let offset = (y as i64 - ymin as i64) * label_width as i64 + x as i64 - xmin as i64;
        if offset < 0 || offset >= (label_width * label_height) as i64 {
            return Err("Neighbor outside label storage");
        }
        Ok(offset as usize)
    };
    let cutoff = (((1. - baseline) + p.encoding_offset) / p.encoding_step) + 0.5;
    if !cutoff.is_finite() {
        return Err("Nonfinite cutoff");
    }
    let cutoff = (cutoff as i32) as u32;
    let mut s = Segmentation {
        status: 0,
        boundary_error: None,
        labels: vec![0; label_width * label_height],
        components: Vec::new(),
        pairs: Vec::new(),
        pair_count: 0,
        roots: [0; 256],
        visited: 0,
        last_index: -1,
        last_label: 0,
        active_count: 0,
        maximum_cells: 0,
        finalized: false,
        vectors: p.vectors,
        baseline,
    };
    let signal = |x: i32, y: i32| -> Result<f32> {
        if !(0..288).contains(&x) || y < 0 {
            return Err("Neighbor outside heat storage");
        }
        heat.get(y as usize * 288 + x as usize)
            .map(|v| p.signals[*v as usize])
            .ok_or("Neighbor outside heat storage")
    };
    'scan: for y in ymin..=ymax {
        for x in xmin..=xmax {
            let offset = label_offset(x, y)?;
            s.labels[offset] = 0;
            if let Some(a) = &area {
                if a.roots[a.labels[y * 288 + x] as usize] != a.target {
                    continue;
                }
            }
            let sample = heat[y * 288 + x];
            if sample as u32 > cutoff {
                continue;
            }
            s.visited = s.visited.wrapping_add(1);
            let current = p.signals[sample as usize];
            let count = if x == xmin {
                if y == ymin {
                    0
                } else {
                    s.vectors[0][0] = 0;
                    s.vectors[0][1] = 1;
                    s.vectors[1][0] = -1;
                    2
                }
            } else {
                s.vectors[0][0] = -1;
                s.vectors[1][0] = 0;
                if y == ymin {
                    1
                } else {
                    s.vectors[0][1] = -1;
                    if x == xmax {
                        3
                    } else {
                        4
                    }
                }
            };
            let mut joined = 0u8;
            let mut strong = false;
            let mut seen = [false; 256];
            for i in 0..count {
                if area.is_some() && s.vectors[1][i] == -1 && matches!(s.vectors[0][i], -1 | 1) {
                    continue;
                }
                let u = (x as i32 + s.vectors[0][i]) as u16 as usize;
                let v = (y as i32 + s.vectors[1][i]) as u16 as usize;
                let label = *s
                    .labels
                    .get(label_offset(u, v)?)
                    .ok_or("Neighbor outside label storage")?;
                if label == 0 {
                    strong |= signal(u as i32, v as i32)? >= p.junction_threshold;
                } else if joined != 0 {
                    if label != joined && !seen[label as usize] {
                        seen[label as usize] = true;
                        s.pairs.push((joined.min(label), joined.max(label)));
                        s.pair_count += 1;
                        if s.pair_count >= p.pair_capacity {
                            s.pair_count = p.pair_capacity - 1;
                            s.status = u32::MAX;
                            break 'scan;
                        }
                    }
                } else if current >= p.junction_threshold
                    || signal(u as i32, v as i32)? >= p.junction_threshold
                {
                    let blob = s
                        .components
                        .get_mut(label as usize - 1)
                        .ok_or("Invalid provisional label")?;
                    merge(
                        blob,
                        moments(current, baseline, p, x, y, true),
                        [x, y, x, y],
                        1,
                        sample,
                    );
                    blob.max_count = blob.max_count.max(blob.count);
                    s.labels[offset] = label;
                    joined = label;
                }
            }
            if joined != 0 {
                continue;
            }
            let mut create = strong || current >= p.junction_threshold;
            if !create {
                let count = if x == xmax {
                    if y == ymax {
                        0
                    } else {
                        s.vectors[2][0] = 0;
                        s.vectors[3][0] = 1;
                        1
                    }
                } else {
                    s.vectors[2][0] = 1;
                    s.vectors[3][0] = 0;
                    if y == ymax {
                        2
                    } else {
                        s.vectors[2][1] = 1;
                        if y == ymin {
                            3
                        } else {
                            4
                        }
                    }
                };
                for i in 0..count {
                    // The reference gate intentionally uses previous vectors.
                    if area.is_some() && s.vectors[1][i] == 1 && matches!(s.vectors[0][i], -1 | 1) {
                        continue;
                    }
                    if signal(x as i32 + s.vectors[2][i], y as i32 + s.vectors[3][i])?
                        >= p.junction_threshold
                    {
                        create = true;
                        break;
                    }
                }
            }
            if create {
                s.last_index += 1;
                if s.last_index as usize >= p.blob_limit {
                    s.status = u32::MAX;
                    break 'scan;
                }
                s.last_label += 1;
                s.labels[offset] = s.last_label;
                s.components.push(Component {
                    moments: moments(current, baseline, p, x, y, false),
                    bounds: [x, y, x, y],
                    count: 1,
                    max_count: 1,
                    index: s.last_index as usize,
                    label: s.last_label,
                    minimum: sample,
                    state: 4,
                });
            }
        }
    }
    let mut pixels = 0;
    if s.status == 0 {
        for &(left, right) in &s.pairs[..s.pair_count] {
            let old_left = if s.roots[left as usize] == 0 {
                255
            } else {
                s.roots[left as usize]
            };
            let old_right = if s.roots[right as usize] == 0 {
                255
            } else {
                s.roots[right as usize]
            };
            let root = left.min(right).min(old_left).min(old_right);
            s.roots[left as usize] = root;
            s.roots[right as usize] = root;
            if old_left != 255 || old_right != 255 {
                for index in 0..(s.last_index + 1) as usize {
                    if (root < old_left && s.roots[index] == old_left)
                        || (root < old_right && s.roots[index] == old_right)
                    {
                        s.roots[index] = root;
                    }
                }
            }
        }
        for label in 0..=s.last_label as usize {
            let root = s.roots[label] as usize;
            if root == 0 || root == label {
                s.roots[label] = label as u8;
            } else {
                let source = s.components[label - 1].clone();
                merge(
                    &mut s.components[root - 1],
                    source.moments,
                    source.bounds,
                    source.count,
                    source.minimum,
                );
                s.components[label - 1].state = 4;
                s.components[label - 1].label = 0;
            }
        }
        s.pairs.clear();
        s.pair_count = 0;
        for blob in &mut s.components {
            if blob.label == 0 {
                blob.state = 4;
            } else if blob.count > 2 || p.eligibility_threshold < p.signals[blob.minimum as usize] {
                blob.state = 1;
                s.active_count = s.active_count.wrapping_add(1);
                s.maximum_cells = s.maximum_cells.max(blob.count);
            } else {
                blob.state = 4;
                blob.label = 0;
            }
        }
        s.finalized = true;
        pixels = s.visited as u32;
    }
    if area.is_none() && pixels >= p.pixel_limit {
        s.boundary_error = Some(-2001);
        s.status = u32::MAX;
    } else if area.is_none() && s.last_index >= p.blob_limit as i32 {
        s.boundary_error = Some(-2002);
    }
    Ok(s)
}
