//! Bind position calibration for the current vendor, mode and hover level.
use crate::{
    calibration_memory::View, feature_flow, ink_flow, ink_support, position_flow, pre_solver,
    prediction, selection, signal_clean, tilt_flow, Program,
};
use std::collections::HashMap;
fn at(p: u64, n: u64) -> Result<u64, String> {
    p.checked_add(n)
        .ok_or_else(|| "position calibration address overflow".into())
}
fn ptr(v: &View<'_>, p: u64, n: u64) -> Result<u64, String> {
    v.u64(at(p, n)?)
}
fn words<const N: usize>(v: &View<'_>, p: u64) -> Result<[u32; N], String> {
    let mut out = [0; N];
    for (i, x) in out.iter_mut().enumerate() {
        *x = v.u32(at(p, i as u64 * 4)?)?;
    }
    Ok(out)
}
fn floats<const N: usize>(v: &View<'_>, p: u64) -> Result<[f32; N], String> {
    Ok(words::<N>(v, p)?.map(f32::from_bits))
}
fn doubles<const N: usize>(v: &View<'_>, p: u64) -> Result<[f64; N], String> {
    let mut out = [0.; N];
    for (i, x) in out.iter_mut().enumerate() {
        *x = v.f64(at(p, i as u64 * 8)?)?;
    }
    Ok(out)
}
/// The callback keeps all variable-length calibration backing alive for the call.
/// `source` must refer to the assembled position input, overlaid on `view`.
pub fn with_position<R>(
    v: &View<'_>,
    object: u64,
    source: u64,
    programs: &HashMap<String, Program>,
    run: impl FnOnce(&position_flow::Config<'_>) -> Result<R, String>,
) -> Result<R, String> {
    let vendor = v.byte(at(source, 0x2c8)?)?;
    let index = position_flow::vendor_index(vendor) as u64;
    let mode = match v.byte(at(source, 0x2b0)?)? {
        1 | 2 => 1,
        0 | 5 => 0,
        _ => 3,
    };
    let profile = at(v.u64(object)?, index * 300 + 4)?;
    let count = v.u32(at(object, 0x240)?)?;
    if !(1..=32).contains(&count) {
        return Err("unbounded position topology".into());
    }
    let table = ptr(v, object, 0x248)?;
    let stitched = v.u32(at(object, 0x254)?)? == 1;
    let bounds = [v.array(at(table, 4)?)?, v.array(at(table, 6)?)?];
    let mut regions = Vec::new();
    let mut regions_full = Vec::new();
    for i in 0..count {
        regions.push(v.array(at(table, u64::from(i) * 8 + 6)?)?);
        regions_full.push(v.array(at(table, u64::from(i) * 8 + 4)?)?);
    }
    let lookup = if stitched && count > 1 {
        let n = v.u16(at(v.u64(0xc2e258)?, 2)?)?;
        if n > 256 {
            return Err("unbounded position antenna lookup".into());
        }
        v.bytes(ptr(v, v.u64(0xc2e970)?, 8)?, usize::from(n))?
    } else {
        Vec::new()
    };
    let special = v.byte(at(source, 0x2b9)?)? != 0;
    let offset = if special {
        0x908
    } else {
        0x848 + index.min(3) * 48
    };
    let mut coefficients = [[0.; 2]; 6];
    let mut present = [false; 6];
    for i in 0..6 {
        let p = ptr(v, object, offset + i as u64 * 8)?;
        present[i] = p != 0;
        if p != 0 {
            coefficients[i] = floats(v, p)?;
        }
    }
    let mut mapping = [[255; 12]; 2];
    let mut slots = [[255; 10]; 2];
    for axis in 0..2 {
        let p = ptr(v, object, 0x838 + axis as u64 * 8)?;
        if p != 0 {
            mapping[axis] = v.array(p)?;
            slots[axis].copy_from_slice(&mapping[axis][..10]);
        }
    }
    let level = u64::from(v.byte(at(source, 0x2b7)?)?);
    let database = v.u64(0xc2e238)?;
    let gain = if level <= 2 {
        v.f32(at(database, 0x148 + level * 8)?)?
    } else {
        1.
    };
    let topology = signal_clean::Topology {
        bounds,
        regions: &regions,
        antenna_regions: &lookup,
        stitched,
    };
    let edge = feature_flow::EdgeConfig {
        topology,
        voltage_reference: v.f32(at(profile, 0x128)?)?,
        gain,
        ratio_indices: v.array(0x2a399a)?,
        shape_indices: v.array(0x2a399c)?,
        angle_scale: v.f64(0x280f68)?,
        coefficient_slots: slots,
        coefficients,
        coefficient_present: present,
    };
    let root = ptr(v, ptr(v, object, 0x28)?, 8)?;
    let mut models = std::array::from_fn(|_| tilt_flow::Models {
        outer_present: false,
        vendor_present: false,
        programs: [None, None],
    });
    for (i, m) in models.iter_mut().enumerate() {
        let outer = v.model_node(root, i as i32, false)?.unwrap_or(0);
        m.outer_present = outer != 0;
        let node = if outer != 0 {
            v.model_node(ptr(v, outer, 0x30)?, i32::from(vendor), true)?
                .unwrap_or(0)
        } else {
            0
        };
        m.vendor_present = node != 0;
        if node != 0 {
            for axis in 0..2 {
                let id = ptr(v, node, 0x28 + axis as u64 * 8)?;
                m.programs[axis] = programs.get(&id.to_string());
                if id != 0 && m.programs[axis].is_none() {
                    return Err("missing position model program".into());
                }
            }
        }
    }
    let cfg = ptr(v, object, 0x110)?;
    let geometry = ptr(v, object, 0x108)?;
    let settings = v.bytes(cfg, (0x972 + mode * 6 + level * 2).max(0xb1e) as usize)?;
    let profile_bytes = v.bytes(
        profile,
        0x130usize
            .max((0x106 + mode * 6 + level * 2) as usize)
            .max((0x120 + mode * 8) as usize),
    )?;
    let scales = floats(v, at(geometry, 0x58)?)?;
    let report_scales = floats(v, at(geometry, 0x60)?)?;
    let powers = floats(v, at(profile, 0x118 + mode * 8)?)?;
    let vendor_handle = v.u64(at(source, 0x400)?)?;
    let disabled = ptr(v, object, 0x260)?;
    let tilt_models = tilt_flow::Models {
        outer_present: models[1].outer_present,
        vendor_present: models[1].vendor_present,
        programs: models[1].programs,
    };
    let ink = ink_flow::Config {
        prediction: prediction::FlowConfig {
            row_alias: Some(0xe80),
            topology: selection::Topology {
                regions: &regions_full,
                lookup: &lookup,
                stitched: u32::from(stitched),
                flip: v.array(at(object, 0xb6e)?)?,
                swap: v.byte(at(object, 0xb70)?)?,
            },
            features: feature_flow::Config {
                edge,
                scales,
                invalid_methods: words(v, 0x5fbd0)?,
            },
            models,
        },
        pre_solver: pre_solver::Config {
            topology,
            profile: &profile_bytes,
            settings: &settings,
        },
        border: ink_support::BorderConfig {
            bounds,
            mapping,
            coefficients,
            limit: v.f64(0x25ec58)?,
            high_negative: v.f64(0x280f70)?,
            low_clip: doubles(v, 0x5df30)?,
            thresholds: floats(v, at(profile, 0xc)?)?,
        },
        tilt: tilt_flow::ModelGeometry {
            geometry: tilt_flow::Geometry {
                ring_margin: v.f32(at(cfg, 0x4cc)?)?,
                tip_margin: v.f32(at(cfg, 0x4d0)?)?,
                scales,
                epsilon: v.f64(0x7e648)?,
                degrees: v.f64(0x12a668)?,
            },
            negative_epsilon: v.f64(0x12a670)?,
            enabled: v.byte(at(cfg, 0x4e1)?)? != 0,
        },
        tilt_models,
        settings: settings[..0xb1e].try_into().unwrap(),
        hover_profile: profile_bytes[..8].try_into().unwrap(),
        powers,
        tail_allowed: vendor_handle != 0 && v.byte(at(vendor_handle, 6)?)? != 0,
        near_enabled: v.byte(v.u64(0xc2e3b8)?)? != 0,
        border_enabled: v.byte(v.u64(0xc2e3c0)?)? != 0,
        disable_prediction: disabled != 0 && v.byte(disabled)? != 0,
        roi: [
            v.array(v.u64(at(source, 0x298)?)?)?,
            v.array(at(v.u64(at(source, 0x298)?)?, 2)?)?,
        ],
        border_defaults: v.array(0x12a678)?,
        history_categories: words(v, 0x2a3a14)?,
        history_previous: doubles(v, 0x56110)?,
        report_scales,
    };
    let seam = ptr(v, object, 0x118)?;
    let threshold = at(
        ptr(v, object, 0x58)?,
        level * 8
            + if v.u32(at(object, 0xdc)?)? != 0 {
                0x6c
            } else {
                0x84
            },
    )?;
    let mut tip_coefficients = [0.; 5];
    tip_coefficients[..3].copy_from_slice(&floats::<3>(v, at(profile, 0x50)?)?);
    tip_coefficients[3..].copy_from_slice(&floats::<2>(v, at(profile, 0x60)?)?);
    let config = position_flow::Config {
        seam: ink_support::SeamConfig {
            mapping,
            limits: floats(v, at(seam, 8)?)?,
            curves: [floats(v, at(seam, 0x20)?)?, floats(v, at(seam, 0x28)?)?],
            exponent: v.f32(at(seam, 0x30)?)?,
            scales: report_scales,
            powers,
        },
        vendor_shift: v.array(0x2a36e8)?,
        vendor_gain: floats(v, 0x59530)?,
        vendor_tolerance: floats(v, 0x59d20)?,
        active_thresholds: words(v, threshold)?,
        region_enabled: v.array::<2>(ptr(v, object, 0x258)?)?.map(|x| x != 0),
        region_width: words(v, at(geometry, 0x18)?)?,
        boundary_enabled: v.byte(at(ptr(v, object, 0x50)?, 0xcd)?)? != 0,
        boundary_offsets: [
            floats(v, v.u64(0xc2e398)?)?,
            floats(v, at(v.u64(0xc2e398)?, 16)?)?,
        ],
        seam_enabled: v.byte(at(seam, 0x34)?)? != 0,
        tip_coefficients,
        ink,
    };
    run(&config)
}

#[derive(Clone, Copy)]
pub enum Binding<'a, 'c> {
    Fixed(&'a position_flow::Config<'c>),
    Native {
        memory: &'a crate::calibration_memory::Memory,
        programs: &'a HashMap<String, Program>,
        object: u64,
        roi: [[u8; 2]; 2],
    },
}
pub struct Runtime<'a, 'b, 'c> {
    pub data: &'a mut [u8; 0xd70],
    pub raw: &'a mut [u8; 0x600],
    pub scratch: &'a mut [u8; 40],
    pub ink_scratch: &'a mut [u8; 0x1000],
    pub database: &'a mut [u8],
    pub binding: Binding<'b, 'c>,
}
impl crate::beacon_flow::Position for Runtime<'_, '_, '_> {
    fn state(&self) -> Option<&[u8; 0xd70]> {
        Some(self.data)
    }
    fn raw(&self) -> &[u8; 0x600] {
        self.raw
    }
    fn run(&mut self, source: &mut [u8; 0x408], out: &mut [u8; 0x128]) -> Result<(), String> {
        match self.binding {
            Binding::Fixed(cfg) => position_flow::run(
                self.data,
                source,
                self.raw,
                out,
                self.scratch,
                self.ink_scratch,
                self.database,
                cfg,
            ),
            Binding::Native {
                memory,
                programs,
                object,
                roi,
            } => {
                use crate::{calibration_memory::Overlay, snapshot::u64at};
                let state = *self.data;
                let incoming = *source;
                let database = self.database.to_vec();
                let roi = [roi[0][0], roi[0][1], roi[1][0], roi[1][1]];
                let db = u64::from_le_bytes(memory.read(0xc2e238, 8)?.try_into().unwrap());
                let address = 0x100000000;
                let view = View {
                    memory,
                    overlays: vec![
                        Overlay {
                            address: object,
                            bytes: &state,
                        },
                        Overlay {
                            address,
                            bytes: &incoming,
                        },
                        Overlay {
                            address: db,
                            bytes: &database,
                        },
                        Overlay {
                            address: u64at(source, 0x298),
                            bytes: &roi,
                        },
                    ],
                };
                with_position(&view, object, address, programs, |cfg| {
                    position_flow::run(
                        self.data,
                        source,
                        self.raw,
                        out,
                        self.scratch,
                        self.ink_scratch,
                        self.database,
                        cfg,
                    )
                })
            }
        }
    }
}
