//! Whole edge feature preparation with caller-owned topology and calibration.
use crate::{features, geometry, selection, signal_clean::Topology, snapshot::*};
pub struct EdgeConfig<'a> {
    pub topology: Topology<'a>,
    pub voltage_reference: f32,
    pub gain: f32,
    pub ratio_indices: [u8; 2],
    pub shape_indices: [u8; 2],
    pub angle_scale: f64,
    pub coefficient_slots: [[u8; 10]; 2],
    pub coefficients: [[f32; 2]; 6],
    pub coefficient_present: [bool; 6],
}
fn doubles<const N: usize>(d: &[u8], off: usize) -> [f64; N] {
    std::array::from_fn(|i| f64at(d, off + i * 8))
}
fn write_doubles(d: &mut [u8], off: usize, values: &[f64]) -> Result<(), String> {
    if off + values.len() * 8 > d.len() {
        return Err("feature output outside auxiliary storage".into());
    }
    for (i, v) in values.iter().enumerate() {
        put64(d, off + i * 8, v.to_bits());
    }
    Ok(())
}
fn normalize(
    aux: &mut [u8; 0xf00],
    source: &[u8; 0x3f8],
    amplitudes: [f64; 10],
    error: &str,
) -> Result<f64, String> {
    let identity = usize::from(source[0x2b0]);
    if identity > 2 {
        return Err(error.into());
    }
    let history = 0x940 + identity * 16;
    let flag = 0xdb0 + identity;
    let result = features::normalize_tip(
        amplitudes,
        [u32at(aux, 0xe44), u32at(aux, 0xe48)],
        doubles(aux, history),
        aux[flag],
        source[0x2b8],
    )?;
    put64(aux, 0xde0, result.value.to_bits());
    write_doubles(aux, history, &result.history)?;
    aux[flag] = result.active;
    for (axis, m) in result.methods.into_iter().enumerate() {
        put32(aux, 0xe44 + axis * 4, m);
    }
    Ok(result.value)
}
pub fn edge(
    data: &[u8; 0xd70],
    source: &[u8; 0x3f8],
    raw: &[u8; 0x600],
    aux: &mut [u8; 0xf00],
    cfg: &EdgeConfig<'_>,
) -> Result<(), String> {
    let selectors = &source[0x2b1..0x2b5];
    if selectors.iter().any(|s| *s >= 16) {
        return Err("edge feature selector outside bounded bank".into());
    }
    let centers: [[u8; 2]; 2] = std::array::from_fn(|t| {
        std::array::from_fn(|a| {
            raw[usize::from(selectors[t * 2 + a]) * 0x30 + if a == 0 { 0x300 } else { 0 } + 0x2e]
        })
    });
    let current: [u8; 2] =
        std::array::from_fn(|a| centers[0][a].wrapping_add(aux[0xe60 + a]).wrapping_sub(4));
    let samples = std::array::from_fn(|t| {
        std::array::from_fn(|a| {
            std::array::from_fn(|i| u32at(aux, 0x7d0 + t * 0x48 + a * 0x24 + i * 4))
        })
    });
    let [tip, ring] = features::voltage(
        f64::from(f32at(source, 0x3f4)),
        f64::from(cfg.voltage_reference),
        samples,
    )?;
    let mut shifts = [0_i32; 2];
    for axis in 0..2 {
        let Some([lower, upper]) = cfg
            .topology
            .bounds_at(axis, current[axis])
            .map_err(|_| "edge feature region outside table".to_string())?
        else {
            break;
        };
        if !selection::refresh(current[axis], lower, upper, u32at(aux, 0xe4c + axis * 4))? {
            continue;
        }
        let selected = selection::samples(
            current[axis],
            lower,
            upper,
            centers[0][axis],
            centers[1][axis],
        );
        if selected
            .tip
            .into_iter()
            .chain(selected.cross_tip)
            .chain(selected.ring)
            .chain([i32::from(selected.far_ring)])
            .any(|i| !(0..9).contains(&i))
        {
            return Err("edge feature sample outside nine-bin window".into());
        }
        shifts[axis] = i32::from(selected.offset as i8);
        let values = features::edge_ratios(
            selected.tip.map(|i| tip[axis][i as usize]),
            selected.cross_tip.map(|i| tip[axis ^ 1][i as usize]),
            selected.ring.map(|i| ring[axis][i as usize]),
            ring[axis][usize::from(selected.far_ring)],
            f64::from(cfg.gain),
        )?;
        write_doubles(
            aux,
            0x9a0 + usize::from(cfg.ratio_indices[axis]) * 8,
            &values,
        )?;
        if selected.offset != 0 {
            let antenna = current[axis].wrapping_add(shifts[axis] as u8);
            let mapping = geometry::edge_mapping(
                selected.low,
                selected.high,
                antenna,
                cfg.topology.bounds[axis],
            )?;
            let mut value = 0.0;
            if let Some((slot, direction)) = mapping {
                let coefficient = cfg.coefficient_slots[axis][usize::from(slot)];
                if coefficient >= 6 || u32at(data, 8) >= 4 {
                    return Err("edge feature coefficient outside verified table".into());
                }
                if !cfg.coefficient_present[usize::from(coefficient)] {
                    return Err("missing edge coefficient".into());
                }
                value = geometry::edge_position(
                    antenna,
                    direction,
                    values[0],
                    cfg.coefficients[usize::from(coefficient)].map(f64::from),
                )?;
            }
            put64(aux, 0xe10 + axis * 8, value.to_bits());
        }
    }
    let mut amplitudes = [0.0; 10];
    for axis in 0..2 {
        let start = shifts[axis] + 2;
        if !(0..=4).contains(&start) {
            return Err("edge feature shifted five-bin window invalid".into());
        }
        for i in 0..5 {
            amplitudes[axis * 5 + i] = f64::from(tip[axis][start as usize + i] as f32).powf(0.125);
        }
    }
    write_doubles(aux, 0x860, &amplitudes)?;
    let value = normalize(
        aux,
        source,
        amplitudes,
        "edge normalizer identity outside verified state",
    )?;
    for axis in 0..2 {
        let [a, b, c, d, e] = std::array::from_fn(|i| amplitudes[axis * 5 + i] * value);
        write_doubles(aux, 0x860 + axis * 40, &[a, b, c, d, e])?;
        let angle = (f64at(aux, 0xdf0 + axis * 8)
            - f64::from(
                shifts[axis] + i32::from(aux[0xe54 + axis] as i8) + i32::from(aux[0xe60 + axis])
                    - 4,
            ))
            * cfg.angle_scale;
        let values = [
            b * c - c * d,
            (b * b) * b - (d * d) * d,
            (b * b) * a - (d * d) * e,
            ((c - b) * (c - b) + (d - c) * (d - c)) * 0.5,
            angle.sin(),
            angle.cos(),
        ];
        write_doubles(
            aux,
            0x9a0 + usize::from(cfg.shape_indices[axis]) * 8,
            &values,
        )?;
    }
    Ok(())
}

pub struct Config<'a> {
    pub edge: EdgeConfig<'a>,
    pub scales: [f32; 2],
    pub invalid_methods: [u32; 4],
}
pub struct Request {
    pub distance: [f64; 2],
    pub area: u32,
    pub near: bool,
    pub border: bool,
    pub history: bool,
}
fn border_categories(aux: &mut [u8; 0xf00], border: bool) {
    for axis in 0..2 {
        if u32at(aux, 0xe4c + axis * 4) != 4 {
            put32(aux, 0xe4c + axis * 4, 1);
        } else if u32at(aux, 0xe44 + axis * 4) == 2 && border {
            put32(aux, 0xe4c + axis * 4, 7);
        }
    }
}
fn invalidate(aux: &mut [u8; 0xf00], cfg: &Config<'_>) {
    for (i, v) in cfg.invalid_methods.iter().enumerate() {
        put32(aux, 0xe44 + i * 4, *v);
    }
}
pub fn run(
    data: &[u8; 0xd70],
    source: &[u8; 0x3f8],
    raw: &[u8; 0x600],
    aux: &mut [u8; 0xf00],
    q: &Request,
    cfg: &Config<'_>,
) -> Result<(), String> {
    let Request {
        distance,
        area,
        near,
        border,
        history,
    } = *q;
    let amplitudes: [f64; 10] = std::array::from_fn(|i| {
        f64::from(u32at(aux, 0x7d0 + (i / 5) * 0x24 + (i % 5 + 2) * 4) as f32).powf(0.125)
    });
    write_doubles(aux, 0x860, &amplitudes)?;
    let value = normalize(
        aux,
        source,
        amplitudes,
        "feature normalizer identity outside verified state",
    )?;
    if value == -1.0 || area == 1 && !near || area == 2 && !border {
        if area == 2 {
            border_categories(aux, border);
        } else {
            put32(aux, 0xe4c, 5);
            put32(aux, 0xe50, 5);
        }
        put32(aux, 0xe44, 1);
        put32(aux, 0xe48, 1);
        return Ok(());
    }
    if area == 1 && near {
        let category = if [u32at(aux, 0xe44), u32at(aux, 0xe48)] == [2, 2] {
            6
        } else {
            5
        };
        put32(aux, 0xe4c, category);
        put32(aux, 0xe50, category);
    } else if area == 2 && border {
        border_categories(aux, border);
    }
    for axis in 0..2 {
        if u32at(data, 0xe8 + axis * 4) != 4 {
            let [a, b, c, d, e] = std::array::from_fn(|i| amplitudes[axis * 5 + i] * value);
            write_doubles(aux, 0x860 + axis * 40, &[a, b, c, d, e])?;
            write_doubles(
                aux,
                0x9a0 + axis * 0x48,
                &[
                    b - d,
                    a - e,
                    b * b - d * d,
                    b * c - c * d,
                    a * b - d * e,
                    a * c - c * e,
                ],
            )?;
        }
    }
    for axis in 0..2 {
        if [1, 2].contains(&u32at(aux, 0xe44 + axis * 4)) {
            let [a, b, c, d, e] = doubles(aux, 0x860 + axis * 40);
            write_doubles(
                aux,
                0x9d0 + axis * 0x48,
                &[
                    b * (b * b) - d * (d * d),
                    (b * b) * c - (d * d) * c,
                    (b * b) * a - (d * d) * e,
                ],
            )?;
            put64(
                aux,
                0xb58 + axis * 0x70,
                (((c - b) * (c - b) + (d - c) * (d - c)) * 0.5).to_bits(),
            );
            let angle = (f64at(aux, 0xdf0 + axis * 8)
                - f64::from(i32::from(aux[0xe54 + axis] as i8) + i32::from(aux[0xe60 + axis]) - 4))
                * cfg.edge.angle_scale;
            write_doubles(aux, 0xb70 + axis * 0x70, &[angle.sin(), angle.cos()])?;
        }
    }
    if [u32at(aux, 0xe44), u32at(aux, 0xe48)] != [2, 2] && !history {
        return Ok(());
    }
    let mut invalid = false;
    if !near {
        for axis in 0..2 {
            let antenna = aux[0xe64 + axis];
            let Some([l, h]) = cfg
                .edge
                .topology
                .bounds_at(axis, antenna)
                .map_err(|_| "feature region outside table".to_string())?
            else {
                break;
            };
            let (a, l, h) = (i32::from(antenna), i32::from(l), i32::from(h));
            if l <= a && a <= l + 1 || h - 1 <= a && a <= h {
                invalid = true;
                break;
            }
        }
    } else if area == 1 && data[0xd2f] == 0 {
        invalidate(aux, cfg);
        return Ok(());
    }
    invalid |= aux[0xe62..0xe64]
        .iter()
        .any(|v| i16::from(*v as i8).abs() > 2);
    if invalid && (area == 1 || doubles::<2>(aux, 0x600).contains(&3.0)) {
        invalidate(aux, cfg);
        return Ok(());
    }
    if data[0xd2f] != 0
        && aux[0xe68..0xe6a]
            .iter()
            .any(|v| i16::from(*v as i8).abs() > i16::from(data[0x1c]))
    {
        put64(aux, 0xe58, 0);
        put32(aux, 0xe44, 5);
        put32(aux, 0xe48, 5);
        return Ok(());
    }
    let alternate = [u32at(aux, 0xe4c), u32at(aux, 0xe50)]
        .iter()
        .any(|m| [6, 7].contains(m));
    let samples =
        std::array::from_fn(|i| u32at(aux, if alternate { 0x818 } else { 0x788 } + i * 4));
    write_doubles(aux, 0x8b0, &features::normalize_ring(samples))?;
    for axis in 0..2 {
        let values = features::cross(
            doubles(aux, 0x860 + axis * 40),
            doubles(aux, 0x8b0 + axis * 72),
        )?;
        write_doubles(aux, 0xa30 + axis * 0x90, &values)?;
    }
    for (axis, distance) in distance.into_iter().enumerate() {
        let shift = i32::from(aux[0xe62 + axis] as i8);
        let center = (shift + 4) as i8 as i32;
        let slope = 0x8b0 + axis as i32 * 72 + (shift + 3) * 8;
        let moment = 0x8b0 + axis as i32 * 72 + (center - 2) * 8;
        if !(0..=0xf00 - 24).contains(&slope) || !(0..=0xf00 - 40).contains(&moment) {
            return Err("feature samples escape auxiliary storage".into());
        }
        let values = features::model(
            doubles(aux, 0x860 + axis * 40),
            doubles(aux, slope as usize),
            doubles(aux, moment as usize),
            f64at(aux, 0xdf0 + axis * 8),
            f64at(aux, 0xe00 + axis * 8),
            aux[0xe64 + axis] as i8,
            aux[0xe54 + axis] as i8,
            aux[0xe60 + axis],
            distance,
        )?;
        for (i, v) in values {
            put64(aux, 0xb50 + axis * 0x70 + usize::from(i) * 8, v.to_bits());
        }
    }
    let values = crate::centroid::coarse_angles(
        f64at(aux, 0xbb8),
        f64at(aux, 0xc28),
        cfg.scales.map(f64::from),
        f64::from(f32at(data, 0x18)),
    )?;
    write_doubles(aux, 0xc30, &values)?;
    if [1, 2].contains(&area) {
        edge(data, source, raw, aux, &cfg.edge)?;
    }
    Ok(())
}
