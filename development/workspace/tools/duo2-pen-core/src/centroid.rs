//! Bounded signal centroids, coarse angles and stitched antenna coordinates.
//! Arithmetic order and binary32 conversion points follow the saved reference.
#[allow(clippy::assign_op_pattern)] // Preserve reference operand order.
pub fn tail(values: Option<[u32; 5]>, centre: i8) -> f64 {
    let Some(values) = values else { return -1.0 };
    let roots = values.map(|x| (x as f64).sqrt());
    let baseline = roots.into_iter().fold(f64::INFINITY, f64::min);
    let (mut total, mut weighted) = (0.0, 0.0);
    for (i, v) in roots.into_iter().enumerate() {
        let weight = v - baseline;
        total = weight + total;
        weighted = weight * (centre as i32 + i as i32 - 2) as f64 + weighted;
    }
    if total == 0.0 {
        f64::NAN
    } else {
        weighted / total
    }
}
pub fn active(
    values: [[u32; 9]; 2],
    centres: [i8; 2],
    peaks: [u8; 2],
    powers: [f64; 2],
    is_tail: bool,
) -> Result<[f64; 2], String> {
    if powers
        .iter()
        .any(|x| !x.is_finite() || !(0.0..=8.0).contains(x))
    {
        return Err("Unsupported power coefficient".into());
    }
    let mut result = [-1.0; 2];
    for axis in 0..2 {
        if is_tail {
            result[axis] = tail(Some(values[axis][2..7].try_into().unwrap()), centres[axis]);
        } else if (1..=7).contains(&peaks[axis]) {
            let p = peaks[axis] as usize;
            let exponent = ((powers[axis] as f32) * 0.5) as f64;
            let [mut left, mut mid, mut right] =
                [values[axis][p - 1], values[axis][p], values[axis][p + 1]]
                    .map(|v| (v as f64).powf(exponent));
            if [left, mid, right].iter().any(|x| !x.is_finite()) {
                return Err("Nonfinite powered magnitude".into());
            }
            let baseline = left.min(right).min(mid);
            left -= baseline;
            mid -= baseline;
            right -= baseline;
            let total = right + (left + mid);
            let centre = centres[axis] as f64;
            let weighted = right * (centre + 1.0) + (left * (centre - 1.0) + mid * centre);
            result[axis] = if total != 0.0 { weighted / total } else { -1.0 };
        }
    }
    Ok(result)
}
pub fn hover(powers: [[u32; 5]; 2], starts: [i32; 2]) -> Option<[f32; 2]> {
    let weights = powers.map(|axis| {
        // Reference takes the binary64 square root of a rounded binary32 input.
        let magnitudes = axis.map(|v| ((v as f32 as f64).sqrt() as f32) as u32);
        let floor = *magnitudes.iter().min().unwrap();
        magnitudes.map(|v| v - floor)
    });
    if weights.iter().any(|a| a.iter().sum::<u32>() == 0) {
        return None;
    }
    Some(std::array::from_fn(|axis| {
        let terms: [f32; 5] = std::array::from_fn(|i| {
            (weights[axis][i] as i64 * starts[axis].wrapping_add(i as i32 + 2) as i8 as i64) as f32
        });
        let total = terms[1..].iter().fold(terms[0], |a, b| a + b);
        total / weights[axis].iter().sum::<u32>() as f32
    }))
}
pub fn coarse_angles(x: f64, y: f64, scales: [f64; 2], gain: f64) -> Result<[f64; 2], String> {
    if [x, y, scales[0], scales[1], gain]
        .iter()
        .any(|v| !v.is_finite() || v.abs() > 1e6)
    {
        return Err("Unbounded coarse-angle input".into());
    }
    if gain < 0.0 || scales.iter().any(|v| *v <= 0.0) {
        return Err("Unverified physical scales".into());
    }
    let [sx, sy] = scales.map(|v| v as f32 as f64);
    let gain = gain as f32 as f64;
    let (vx, vy) = (-x * sx, -y * sy);
    let magnitude = (vx * vx + vy * vy).sqrt().max(0.0001);
    let argument = magnitude * gain;
    let degrees = 180.0 / std::f64::consts::PI;
    let tilt = if argument <= 1.0 {
        (argument.asin() * degrees).clamp(0.0, 80.0)
    } else {
        80.0
    };
    let horizontal = if x > 0.0 {
        -x.max(0.0001)
    } else {
        (-x).max(0.0001)
    };
    Ok([tilt, vy.atan2(horizontal * sx) * degrees])
}
#[allow(clippy::too_many_arguments)]
pub fn convert(
    value: f64,
    scale: f64,
    count: u32,
    enabled: bool,
    bypass: u8,
    peak: u8,
    width: u32,
    gap: u16,
    starts: &[u8],
    edges: &[u8],
    seam: &[u16],
    mut flag: u8,
) -> Result<(i32, u8), String> {
    let initial = (scale * value + 0.5) as i32;
    if count < 2 || enabled || bypass & 1 != 0 {
        return Ok((initial, flag));
    }
    if count > 3 {
        return Err("bounded sensor topology supports at most three regions".into());
    }
    if starts.len() != count as usize || edges.len() < count as usize - 1 || seam.len() != 2 {
        return Err("invalid region starts".into());
    }
    let mut selected = count as usize - 1;
    let mut found = false;
    let position = |region: usize| {
        let offset = width.wrapping_add(gap as u32).wrapping_mul(region as u32);
        ((value - starts[region] as f64) * scale + offset as f64 + 0.5) as i32
    };
    for (index, edge) in edges.iter().enumerate().take(count as usize - 1) {
        if selected < 2 && (peak as i8 as i32) <= *edge as i32 {
            found = true;
            selected = index;
        }
        let candidate = position(selected);
        if seam[0] as i32 <= candidate && candidate <= seam[1] as i32 {
            flag = 1;
            let midpoint = (seam[0] as i32 + seam[1] as i32) / 2;
            selected = index + usize::from(midpoint < candidate);
        } else if found {
            break;
        }
    }
    Ok((position(selected), flag))
}
pub fn region_index(
    axis: usize,
    antenna: u8,
    counts: [usize; 2],
    regions: &[Vec<u8>; 2],
) -> Result<u8, String> {
    if axis > 1 {
        return Err("Invalid antenna/axis".into());
    }
    if counts
        .iter()
        .zip(regions)
        .any(|(count, table)| *count > 256 || *count != table.len())
    {
        return Err("Invalid region table length".into());
    }
    Ok(regions[axis].get(antenna as usize).copied().unwrap_or(255))
}
