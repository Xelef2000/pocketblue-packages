//! Read initialized calibration for the pinned private library data layout.
//! Callers overlay current manager/source/history bytes before binding a stage.
use crate::{calibration_memory::View, centroid, process_runtime::Setup};
pub const LIBRARY_SHA256: &str = "bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17";
fn add(base: u64, offset: u64) -> Result<u64, String> {
    base.checked_add(offset)
        .ok_or_else(|| "calibration address overflow".into())
}
fn pointer(v: &View<'_>, base: u64, offset: u64) -> Result<u64, String> {
    v.u64(add(base, offset)?)
}
pub fn processing(
    v: &View<'_>,
    object: u64,
    source: u64,
    hover_config: u64,
) -> Result<Setup, String> {
    let counts_address = v.u64(0xc2e258)?;
    let counts = [
        usize::from(v.u16(counts_address)?),
        usize::from(v.u16(add(counts_address, 2)?)?),
    ];
    if counts.iter().any(|n| *n > 256) {
        return Err("unbounded physical topology".into());
    }
    let pointers = v.u64(0xc2e970)?;
    let mut regions = [Vec::new(), Vec::new()];
    let mut tables = [Vec::new(), Vec::new()];
    for a in 0..2 {
        if counts[a] != 0 {
            regions[a] = v.bytes(pointer(v, pointers, a as u64 * 8)?, counts[a])?;
        }
        let roi = v.array::<2>(add(source, 7 + a as u64 * 2)?)?;
        tables[a] = v.bytes(
            pointer(v, object, 0x1538 + a as u64 * 8)?,
            usize::from(roi[0].max(roi[1])) + 1,
        )?;
    }
    let geometry = pointer(v, object, 8)?;
    let axis = v.u32(add(geometry, 0x44)?)?;
    if axis > 1 {
        return Err("unbounded beacon axis".into());
    }
    let antenna = v.byte(add(source, 0x12e0 + u64::from(axis))?)?;
    let region = centroid::region_index(axis as usize, antenna, counts, &regions)?;
    let power = v.u64(v.u64(0xc2e3a8)?)?;
    let mut coefficients = [[[0.; 2]; 2]; 3];
    for (level, axes) in coefficients.iter_mut().enumerate() {
        for (axis, pair) in axes.iter_mut().enumerate() {
            for (i, value) in pair.iter_mut().enumerate() {
                *value = v.f32(add(
                    power,
                    0x140 + level as u64 * 16 + axis as u64 * 8 + i as u64 * 4,
                )?)?;
            }
        }
    }
    let legacy = pointer(v, object, 0xe38)?;
    Ok(Setup {
        config: v.array(v.u64(object)?)?,
        enabled: v.array(pointer(v, object, 0x1558)?)?,
        tables,
        counts,
        regions,
        source_token: source,
        object_token: object,
        region,
        contact: v.array(pointer(v, object, 0x1548)?)?,
        hover_thresholds: [
            v.u32(add(hover_config, 0x2c)?)?,
            v.u32(add(hover_config, 0x34)?)?,
        ],
        power_coefficients: coefficients,
        magnitude_modes: v.array(0x2a39ec)?,
        border_defaults: v.array(0x12a678)?,
        legacy_threshold: v.u32(add(legacy, 0xe0)?)?,
        legacy_mappings: v.array(add(legacy, 0x24c)?)?,
    })
}
/// The vendor cache only accelerates this immutable initialized table lookup.
pub fn vendor_handle(v: &View<'_>, vendor: u8) -> Result<u64, String> {
    if vendor > 40 {
        return Ok(0);
    }
    v.u64(0xc2d900 + u64::from(vendor) * 8)
}

/// Bind the magnitude stage after its input has been assembled for this window.
/// Raw signal/JNR fields are supplied by magnitude_flow at execution time.
pub fn magnitude(
    v: &View<'_>,
    object: u64,
    input: &[u8; 0x68],
) -> Result<crate::magnitude_flow::Calibration, String> {
    use crate::{magnitude_compensation::Input, magnitude_flow::Calibration, snapshot::u32at};
    let mode = input[0x41];
    let count = usize::from(input[0x40]);
    let mut c = Calibration {
        lookup_present: matches!(mode, 0 | 1 | 2 | 4 | 5),
        indices: [[255; 2]; 8],
        axis_lookup: [0, 1, 0],
        sigma: [[[0; 2]; 2]; 2],
        peak_policy: [0; 2],
        regions: Vec::new(),
        selected_region: 0,
        edge_gain: 1.,
        threshold_base: [0; 2],
        minimum_multiplier: 0,
        radius: [0; 2],
        power_indices: [[0; 2]; 2],
        compensation_thresholds: [[0; 2]; 2],
        compensation: Input {
            mode,
            axis: 0,
            antenna: 0,
            which: 0,
            local: false,
            shift: 0,
            selections: [Vec::new(), Vec::new()],
            jnr: [0; 48],
            raw: [0; 0x600],
            sigma: 0,
            free: false,
            powers: [0; 2],
            jnr_threshold: 0,
            local_multiplier: 0,
        },
    };
    if (u32at(input, 0x5c) == 1 && (mode != 0 || u32at(input, 0x44) == 2))
        || input[0x61] != 0
        || input[0x58] > 16
        || count > 8
        || mode > 5
        || count == 0
        || !c.lookup_present
    {
        return Ok(c);
    }
    let private = pointer(v, object, 8)?;
    let category = u64::from(input[0x48]);
    let offset = match mode {
        0 => 0xec,
        1 => 0xb4,
        2 => 0xd0,
        4 => 4,
        5 => 0x68,
        _ => unreachable!(),
    };
    for (i, pair) in c.indices.iter_mut().take(count).enumerate() {
        *pair = v.array(add(private, offset + i as u64 * 12 + 4)?)?;
    }
    for (i, axis) in c.axis_lookup.iter_mut().enumerate() {
        *axis = v.u32(0x2a3a04 + i as u64 * 4)?;
    }
    c.peak_policy = v.array(0x2a39f5 + u64::from(mode) * 2)?;
    for (ring, axes) in c.sigma.iter_mut().enumerate() {
        for (axis, pair) in axes.iter_mut().enumerate() {
            for (i, value) in pair.iter_mut().enumerate() {
                *value = v.u16(add(
                    private,
                    category * 0x30
                        + u64::from(mode) * 8
                        + if axis == 0 { 0x104 } else { 0x1a0 }
                        + ((if ring == 0 { 2 } else { 0 }) + i as u64) * 2,
                )?)?;
            }
        }
    }
    let top = v.u64(object)?;
    let count = v.u32(add(top, 0x20)?)?;
    if count > 3 {
        return Err("unbounded magnitude threshold topology".into());
    }
    let table = pointer(v, top, 8)?;
    for i in 0..count {
        c.regions.push(v.array(add(table, u64::from(i) * 8 + 4)?)?);
    }
    c.selected_region = v.u32(add(top, 0x44)?)?;
    c.edge_gain = v.f32(add(private, 600)?)?;
    for (i, b) in c.threshold_base.iter_mut().enumerate() {
        *b = v.u32(add(private, category * 8 + 0x240 + i as u64 * 4)?)?;
    }
    c.minimum_multiplier = v.byte(add(private, 0x25c)?)?;
    c.radius = [v.byte(add(private, 0x25f)?)?, v.byte(add(private, 0x25e)?)?];
    let thresholds = pointer(v, object, 0x18)?;
    for (ring, axes) in c.compensation_thresholds.iter_mut().enumerate() {
        c.power_indices[ring] = v.array(0x2a36e0 + ring as u64 * 2)?;
        for (axis, value) in axes.iter_mut().enumerate() {
            *value = v.u32(add(
                thresholds,
                category * 0x30
                    + ((ring as u64 ^ 1) & 1) * 0x18
                    + if mode == 0 { 4 } else { 0x14 }
                    + if axis == 0 { 0xc } else { 0xa8 },
            )?)?;
        }
    }
    c.compensation.local_multiplier = v.byte(add(private, 0x260)?)?;
    if mode < 3 {
        c.compensation.shift = v.byte(0x2a3a01 + u64::from(mode))?;
        let selection = add(pointer(v, object, 0x10)?, u64::from(mode) * 0x58)?;
        for (j, entries) in c.compensation.selections.iter_mut().enumerate() {
            let count = v.u32(add(selection, 0x48 + j as u64 * 8)?)?;
            if count > 255 {
                return Err("unbounded magnitude selection count".into());
            }
            for i in 0..count {
                entries.push(v.array(add(selection, 0x4c + j as u64 * 8 + u64::from(i) * 2)?)?);
            }
        }
    }
    Ok(c)
}

pub fn pressure(
    v: &View<'_>,
    object: u64,
    source: u64,
    region: u8,
    vendor: u8,
    history: &[u8],
) -> Result<crate::pressure_flow::Config, String> {
    use crate::{analog_pressure, beacon_transfer, pressure::BinCalibration};
    let cfg = pointer(v, object, 0x1448)?;
    let table = v.u64(0xc2e968)?;
    let mut bins = [BinCalibration {
        peak: 0,
        second: 0,
        start: 0,
        mode: 0,
        coefficients: [0; 4],
    }; 10];
    for (i, b) in bins.iter_mut().enumerate() {
        b.peak = v.byte(add(table, i as u64)?)?;
        b.second = v.byte(add(table, 10 + i as u64)?)?;
        b.start = v.byte(add(table, 20 + i as u64)?)?;
        b.mode = v.byte(add(table, 110 + i as u64)?)?;
        for (j, c) in b.coefficients.iter_mut().enumerate() {
            *c = v.u16(add(table, 30 + i as u64 * 8 + j as u64 * 2)?)? as i16;
        }
    }
    let mut inverse = [[0.; 5]; 2];
    for (i, (a, b)) in [(0x1a2a68, 0x1b3c48), (0x1c4fc0, 0x280f78)]
        .into_iter()
        .enumerate()
    {
        let addresses = [
            a,
            b,
            0x5d1a0 + i as u64 * 8,
            0x53c50 + i as u64 * 8,
            0x5acc0 + i as u64 * 8,
        ];
        for (c, p) in inverse[i].iter_mut().zip(addresses) {
            *c = v.f64(p)? as f32;
        }
    }
    let alias = pointer(v, object, 0x1408)?
        .checked_sub(object)
        .filter(|offset| *offset < 0x169a)
        .map(|n| n as usize);
    Ok(crate::pressure_flow::Config {
        analog: analog_pressure::Config {
            antennas: v.array(add(cfg, 4)?)?,
            table: bins,
            vendor: vendor_handle(v, vendor)?,
            voltage: beacon_transfer::last_voltage(history)?,
        },
        squared_threshold: v.f32(cfg)?,
        inverse,
        region,
        source_token: source,
        position_alias: alias,
    })
}

pub struct AnalogZero {
    pub profile: [u8; 0x165c],
    pub gain: f32,
    pub vendor: Option<u16>,
}
pub fn analog_zero(v: &View<'_>, object: u64, input: &[u8; 0xb8]) -> Result<AnalogZero, String> {
    let mut out = AnalogZero {
        profile: [0; 0x165c],
        gain: 0.,
        vendor: None,
    };
    if input[0x95] != 0 && input[0x9d] < 62 {
        let cfg = v.u64(object)?;
        let index = v.u16(add(cfg, 0x6fc0 + u64::from(input[0x9d]) * 2)?)?;
        if index != 65535 && u32::from(index) < v.u32(cfg)? {
            out.vendor = Some(index);
            if input[0x94] < 3 {
                out.profile = v.array(add(cfg, u64::from(index) * 0x1658)?)?;
                out.gain = v.f32(add(v.u64(0xc2e238)?, 0x148 + u64::from(input[0x94]) * 8)?)?;
            }
        }
    }
    Ok(out)
}
pub struct Beacon {
    pub config: [u8; 0x200],
    pub noise_antennas: Vec<u8>,
    pub noise_thresholds: [u32; 2],
    pub vendor: u64,
    pub voltage: Option<u32>,
}
pub fn beacon(
    v: &View<'_>,
    object: u64,
    input: &[u8; 0x448],
    history: &[u8],
) -> Result<Beacon, String> {
    let selection = add(v.u64(v.u64(0xc2e960)?)?, u64::from(input[0x30a]) * 0x58)?;
    let count = v.u32(add(selection, 0x48)?)?;
    if count > 256 {
        return Err("unbounded beacon noise selection".into());
    }
    let mut noise_antennas = Vec::new();
    for i in 0..count {
        noise_antennas.push(v.byte(add(selection, 0x4d + u64::from(i) * 2)?)?);
    }
    let thresholds = add(v.u64(v.u64(0xc2e958)?)?, u64::from(input[0x308]) * 8 + 0xc4)?;
    Ok(Beacon {
        config: v.array(pointer(v, object, 8)?)?,
        noise_antennas,
        noise_thresholds: [v.u32(thresholds)?, v.u32(add(thresholds, 4)?)?],
        vendor: vendor_handle(v, input[0x31d])?,
        voltage: crate::beacon_transfer::last_voltage(history)?,
    })
}
