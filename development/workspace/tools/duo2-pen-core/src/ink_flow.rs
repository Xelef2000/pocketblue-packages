//! Complete ink-position orchestration over native signal/model stages.
use crate::{
    centroid, geometry, hover, ink_support, pre_solver, prediction, signal, signal_clean,
    snapshot::*, solver_transfer, support_state, tilt_flow,
};
pub struct Config<'a> {
    pub prediction: prediction::FlowConfig<'a>,
    pub pre_solver: pre_solver::Config<'a>,
    pub border: ink_support::BorderConfig,
    pub tilt: tilt_flow::ModelGeometry,
    pub tilt_models: tilt_flow::Models<'a>,
    pub settings: &'a [u8; 0xb1e],
    pub hover_profile: [u8; 8],
    pub powers: [f32; 2],
    pub tail_allowed: bool,
    pub near_enabled: bool,
    pub border_enabled: bool,
    pub disable_prediction: bool,
    pub roi: [[u8; 2]; 2],
    pub border_defaults: [u8; 8],
    pub history_categories: [u32; 3],
    pub history_previous: [f64; 2],
    pub report_scales: [f32; 2],
}
struct Scratch<'a> {
    backing: &'a mut [u8; 0x1000],
    aux: [u8; 0xf00],
    rows: [u8; 160],
    work: [u64; 2],
}
impl<'a> Scratch<'a> {
    fn new(backing: &'a mut [u8; 0x1000]) -> Self {
        let aux = backing[..0xf00].try_into().unwrap();
        let rows = backing[0xe80..0xf20].try_into().unwrap();
        let work = [u64at(backing, 0xf60), u64at(backing, 0xf68)];
        Self {
            backing,
            aux,
            rows,
            work,
        }
    }
    fn sync_rows(&mut self) {
        self.aux[0xe80..0xf00].copy_from_slice(&self.rows[..128]);
    }
}
impl Drop for Scratch<'_> {
    fn drop(&mut self) {
        self.backing[..0xe78].copy_from_slice(&self.aux[..0xe78]);
        self.backing[0xe80..0xf20].copy_from_slice(&self.rows);
        put64(self.backing, 0xf60, self.work[0]);
        put64(self.backing, 0xf68, self.work[1]);
    }
}
fn history(data: &[u8; 0xd70]) -> support_state::BorderHistory {
    support_state::BorderHistory {
        data: data[0xd38..0xd68].try_into().unwrap(),
    }
}
fn store_history(data: &mut [u8; 0xd70], h: support_state::BorderHistory) {
    data[0xd38..0xd68].copy_from_slice(&h.data);
}
fn states(data: &[u8]) -> [u32; 2] {
    [u32at(data, 0xe8), u32at(data, 0xec)]
}
fn set_states(data: &mut [u8], v: u32) {
    put32(data, 0xe8, v);
    put32(data, 0xec, v);
}
fn powers(d: &[u8], base: usize) -> [[u32; 9]; 2] {
    std::array::from_fn(|a| std::array::from_fn(|i| u32at(d, base + a * 0x24 + i * 4)))
}
fn ring_pass(
    data: &mut [u8; 0xd70],
    aux: Option<&mut [u8; 0xf00]>,
    centers: [u8; 2],
    ring: [u8; 2],
    near: bool,
    border: bool,
) {
    let object_storage = aux.is_none();
    let (raw, cleaned, out, td, pd, peaks, shifts) = if let Some(a) = aux.as_ref() {
        (
            powers(*a, 0x788),
            powers(*a, 0x818),
            [f64at(*a, 0xe00), f64at(*a, 0xe08)],
            [a[0xe66], a[0xe67]],
            [a[0xe68], a[0xe69]],
            [a[0xe64], a[0xe65]],
            [a[0xe62] as i8, a[0xe63] as i8],
        )
    } else {
        (
            powers(data, 0x120),
            powers(data, 0x1b0),
            [f64at(data, 0x9e0), f64at(data, 0x9e8)],
            [data[0x26e], data[0x26f]],
            [data[0x26a], data[0x26b]],
            [data[0x268], data[0x269]],
            [data[0x26c] as i8, data[0x26d] as i8],
        )
    };
    let mut output = ink_support::RingFlow {
        primary: [[0.0; 9]; 2],
        alternate: [[0.0; 9]; 2],
        out,
        tip_delta: td,
        peak_delta: pd,
        peaks,
        shifts,
    };
    ink_support::ring_centroids(
        data,
        &mut output,
        &ink_support::RingInput {
            raw,
            cleaned,
            tip_centers: centers.map(|v| v as i8),
            ring_centers: ring.map(|v| v as i8),
            near,
            border,
            object_storage,
        },
    );
    if let Some(a) = aux {
        for axis in 0..2 {
            for i in 0..9 {
                put64(
                    a,
                    0x620 + axis * 72 + i * 8,
                    output.primary[axis][i].to_bits(),
                );
                put64(
                    a,
                    0x6b0 + axis * 72 + i * 8,
                    output.alternate[axis][i].to_bits(),
                );
            }
            put64(a, 0xe00 + axis * 8, output.out[axis].to_bits());
            a[0xe66 + axis] = output.tip_delta[axis];
            a[0xe68 + axis] = output.peak_delta[axis];
            a[0xe64 + axis] = output.peaks[axis];
            a[0xe62 + axis] = output.shifts[axis] as u8;
        }
    }
}
#[allow(clippy::too_many_arguments)]
pub fn run(
    data: &mut [u8; 0xd70],
    source: &mut [u8; 0x408],
    raw: &mut [u8; 0x600],
    center_raw: &[u8; 0x600],
    out: &mut [u8; 0x128],
    position: &mut [f64; 2],
    scratch: &mut [u8; 0x1000],
    database: &mut [u8],
    ring: [u8; 2],
    cfg: &Config<'_>,
) -> Result<(), String> {
    let mut s = Scratch::new(scratch);
    let selectors = [source[0x2b1], source[0x2b2]];
    if selectors.iter().any(|v| *v >= 16) {
        return Err("ink DFT selector outside bounded bank".into());
    }
    let centers = std::array::from_fn(|a| {
        center_raw[usize::from(selectors[a]) * 0x30 + if a == 0 { 0x300 } else { 0 } + 0x2e]
    });
    s.backing[0xf30..0xf32].copy_from_slice(&centers);
    s.backing[0xf38..0xf3a].copy_from_slice(&ring);
    let available = |m: usize| {
        cfg.prediction.models[m].outer_present && cfg.prediction.models[m].vendor_present
    };
    let near = cfg.near_enabled && available(2) && available(3);
    let border = cfg.border_enabled && available(4);
    for i in 0..20 {
        put64(&mut s.rows, i * 8, (-1.0f64).to_bits());
    }
    let mut peaks = [0; 2];
    for axis in 0..2 {
        let base = usize::from(selectors[axis]) * 0x30 + if axis == 0 { 0x300 } else { 0 };
        let real: [i16; 9] = std::array::from_fn(|i| u16at(raw, base + 8 + i * 2) as i16);
        let imag: [i16; 9] = std::array::from_fn(|i| u16at(raw, base + 26 + i * 2) as i16);
        let (index, _) = signal::peak(&real, &imag, 0, 9)?;
        data[0xd2c + axis] = index;
        peaks[axis] = centers[axis].wrapping_add(index).wrapping_sub(4);
        s.backing[0xf40 + axis] = peaks[axis];
    }
    if near || border {
        for transmitter in 0..2 {
            ink_support::crop(
                data,
                (&source[..0x2bd]).try_into().unwrap(),
                raw,
                peaks,
                transmitter,
                &ink_support::Crop {
                    topology: cfg.pre_solver.topology,
                    axis: u32at(data, 0x254),
                    roi: cfg.roi,
                },
            )?;
        }
    }
    data[0xd2e] = 0;
    data[0xd31] = 0;
    for axis in 0..2 {
        let value = ink_support::border_centroid(
            data,
            (&source[..0x2bd]).try_into().unwrap(),
            peaks[axis],
            peaks[axis ^ 1],
            axis,
            &cfg.border,
        )?;
        put64(&mut s.rows, 64 + axis * 8, value.to_bits());
    }
    out[0x86] = data[0xd2e];
    out[0x118] = 0;
    for axis in 0..2 {
        let Some(bounds) = cfg
            .pre_solver
            .topology
            .bounds_at(axis, peaks[axis])
            .map_err(|_| "ink region outside table".to_string())?
        else {
            continue;
        };
        if bounds.contains(&peaks[axis]) {
            let value = f64at(&s.rows, 64 + axis * 8);
            if value == -1.0 {
                put32(data, 0xe8 + axis * 4, 5);
            } else {
                position[axis] = value;
                put32(out, 0x6c + axis * 4, 4);
            }
            if source[0x2b8] == 2 && border {
                out[0x118] = 1;
            }
        }
    }
    if states(data).contains(&5) {
        set_states(data, 5);
        if data[0xd2e] != 0 {
            let mut h = history(data);
            h.reset(cfg.border_defaults);
            store_history(data, h);
        }
        return Ok(());
    }
    let tail = cfg.tail_allowed && source[0x2b9] != 0 && [0, 5].contains(&source[0x2b0]);
    let values = centroid::active(
        powers(data, if near || border { 0x1f8 } else { 0x168 }),
        centers.map(|v| v as i8),
        [data[0xd2c], data[0xd2d]],
        if tail {
            [0.0; 2]
        } else {
            cfg.powers.map(f64::from)
        },
        tail,
    )?;
    for (a, value) in values.into_iter().enumerate() {
        put64(&mut s.rows, 16 + a * 8, value.to_bits());
        put64(&mut s.rows, 80 + a * 8, value.to_bits());
    }
    if [1, 2].contains(&source[0x2b0]) && data[0xd2f] != 0 {
        ring_pass(data, None, centers, ring, near, border);
        let mut invalid = [f64at(data, 0x9e0), f64at(data, 0x9e8)].contains(&-1.0);
        if !invalid && cfg.settings[0xb18] != 0 {
            invalid = pre_solver::ring_validation(
                data,
                (&source[..0x2b8]).try_into().unwrap(),
                raw,
                &pre_solver::RingValidation {
                    tip: values,
                    ring: [f64at(data, 0x9e0), f64at(data, 0x9e8)],
                    peaks: [data[0x268], data[0x269]],
                    deltas: [data[0x26c] as i8, data[0x26d] as i8],
                    tolerance: f32at(data, 0x20),
                    threshold: u32at(cfg.settings, 0xb10),
                    angle: f32at(cfg.settings, 0xb14),
                },
            )? != 0;
        }
        if invalid {
            data[0xd2f] = 0;
            set_states(data, 1);
        } else if data[0xd2f] != 0
            && data[0x26a..0x26c]
                .iter()
                .any(|v| i16::from(*v as i8).abs() > i16::from(data[0x1c]))
        {
            set_states(data, 5);
            return Ok(());
        }
    }
    let puc: [bool; 2] = std::array::from_fn(|a| source[0x41 + a] != 0 && source[0x45 + a] == 0);
    let mut criterion = 2;
    if cfg.settings[0xb1d] != 0 && [1, 2].contains(&source[0x2b0]) {
        criterion = pre_solver::run(
            data,
            (&mut source[..0x2b8]).try_into().unwrap(),
            raw,
            centers,
            u8::from(near || border),
            &cfg.pre_solver,
        )?;
        if criterion != 2 && source[0x2b8] == 2 {
            out[0x85] = 1;
        }
    }
    let states = states(data);
    if states[1] == 2 && states[0] != 2 {
        put32(data, 0xec, 1);
    } else if states[0] == 2 && states[1] != 2 {
        put32(data, 0xe8, 1);
    }
    hover::update(
        (&mut data[..0xd68]).try_into().unwrap(),
        source,
        &cfg.hover_profile,
        (&cfg.settings[..0x4c0]).try_into().unwrap(),
        database,
        centers,
    )?;
    let mut selected = *position;
    s.backing[0xf50..0xf52].fill(0);
    s.aux[..0xe78].fill(0);
    put64(&mut s.aux, 0x600, 3.0f64.to_bits());
    put64(&mut s.aux, 0x608, 3.0f64.to_bits());
    let prediction = source[0x3f9] != 0
        && !cfg.disable_prediction
        && [1, 2].contains(&source[0x2b0])
        && cfg.settings[0x4e1] != 0;
    if !prediction {
        for axis in 0..2 {
            if u32at(out, 0x6c + axis * 4) != 4 {
                put32(out, 0x6c + axis * 4, 1);
                put32(data, 0xe8, 4);
            }
        }
    } else {
        solver_transfer::create(
            (&data[..0xd68]).try_into().unwrap(),
            (&s.rows[..0x50]).try_into().unwrap(),
            (&mut s.aux[..0xe78]).try_into().unwrap(),
            out,
            centers,
            ring,
            0,
            raw,
        );
        let mut enabled = [1, 1];
        s.backing[0xf48..0xf4a].copy_from_slice(&enabled);
        let changed = signal_clean::flow(
            (&mut s.aux[..0xe78]).try_into().unwrap(),
            (&source[..0x2b5]).try_into().unwrap(),
            peaks,
            &mut enabled,
            &signal_clean::FlowConfig {
                topology: cfg.pre_solver.topology,
                flip_axes: [data[0xb6e] != 0, data[0xb6f] != 0],
                swap_axes: data[0xb70] != 0,
                force_tip: data[0xd68] != 0,
                ring: data[0xd2f] != 0,
            },
        );
        s.backing[0xf48..0xf4a].copy_from_slice(&enabled);
        let changed = changed?;
        s.aux[0xe6b] = changed & 1;
        if cfg.settings[0xb1d] != 0 && data[0xd68] != 0 {
            let mut checks = [2; 2];
            for a in 0..2 {
                let base = if enabled[a] != 0 { 0x740 } else { 0x7d0 };
                checks[a] = pre_solver::trend(
                    data,
                    powers(&s.aux, base)[a],
                    a,
                    centers[a],
                    u8::from(near || border),
                    puc[a],
                    &cfg.pre_solver.topology,
                    u32at(cfg.settings, 0x97c),
                )?;
            }
            if checks.contains(&0) && source[0x2b8] == 2 {
                out[0x85] = 1;
            }
        }
        let h = history(data);
        let kind = h.trigger(
            source,
            out,
            criterion,
            u64::from(data[0xd2f]),
            u64::from(border),
        );
        if kind == 0 {
            if [5, 6].contains(&u32at(data, 0xe8)) {
                return Ok(());
            }
            if changed != 0 {
                let values = centroid::active(
                    powers(&s.aux, 0x7d0),
                    centers.map(|v| v as i8),
                    [s.aux[0xe60], s.aux[0xe61]],
                    cfg.powers.map(f64::from),
                    false,
                )?;
                for (a, value) in values.into_iter().enumerate() {
                    put64(&mut s.aux, 0xdf0 + a * 8, value.to_bits());
                }
                if data[0xd2f] != 0 {
                    ring_pass(data, Some(&mut s.aux), centers, ring, near, border);
                    if data[0xd2f] != 0
                        && s.aux[0xe68..0xe6a]
                            .iter()
                            .any(|v| i16::from(*v as i8).abs() > i16::from(data[0x1c]))
                    {
                        set_states(data, 5);
                        return Ok(());
                    }
                }
            }
            s.sync_rows();
            prediction::flow(
                data,
                (&source[..0x3f8]).try_into().unwrap(),
                raw,
                &mut s.aux,
                &mut s.rows,
                &mut s.work,
                near,
                border,
                &cfg.prediction,
            )?;
            if border {
                let mut h = history(data);
                h.new_position(
                    (&s.aux[..0xe78]).try_into().unwrap(),
                    0,
                    cfg.border_defaults,
                );
                store_history(data, h);
            }
        } else {
            support_state::handle_history(
                out,
                (&mut s.aux[..0xe78]).try_into().unwrap(),
                (&mut data[0xe8..0xf0]).try_into().unwrap(),
                kind,
                &cfg.history_categories,
            )?;
            let mut h = history(data);
            let old = h.history(kind);
            store_history(data, h);
            let hist: [f64; 4] = std::array::from_fn(|i| f64at(&old, i * 8));
            let categories = [u32at(out, 0x6c), u32at(out, 0x70)];
            let mut method = 10;
            for a in 0..2 {
                if (7..=9).contains(&categories[a]) {
                    if kind == 2 {
                        put64(&mut s.aux, 0xe10 + a * 8, hist[a].to_bits());
                    }
                    put64(
                        &mut s.rows,
                        categories[a] as usize * 16 + a * 8,
                        hist[a + 2].to_bits(),
                    );
                    method = categories[a];
                }
            }
            if kind == 1 {
                let mut h = history(data);
                h.new_position(
                    (&s.aux[..0xe78]).try_into().unwrap(),
                    1,
                    cfg.border_defaults,
                );
                store_history(data, h);
            }
            if !(7..=9).contains(&method) {
                set_states(data, 5);
                return Ok(());
            }
            let mut near_borders = [(false, None); 2];
            for (a, near_border) in near_borders.iter_mut().enumerate() {
                *near_border = support_state::antenna(
                    a as u8,
                    s.aux[0xe54 + a]
                        .wrapping_add(s.aux[0xe60 + a])
                        .wrapping_sub(4),
                    1,
                    cfg.prediction.topology.regions,
                    cfg.prediction.topology.stitched,
                    cfg.prediction.topology.lookup,
                    [data[0xb6e], data[0xb6f]],
                    data[0xb70],
                )?;
            }
            let row = method as usize * 16;
            let (result, updated) = geometry::Combination {
                model: 4,
                previous: cfg.history_previous,
                candidate: [f64at(&s.rows, row), f64at(&s.rows, row + 8)],
                coarse: [f64at(&s.aux, 0xdf0), f64at(&s.aux, 0xdf8)],
                border_centres: [f64at(&s.aux, 0xe10), f64at(&s.aux, 0xe18)],
                selected_border: u32at(&s.aux, 0xe6c),
                flip_axes: [data[0xb6e], data[0xb6f]],
                swap_axes: data[0xb70],
                near_borders,
            }
            .run()?;
            for (a, value) in updated.into_iter().enumerate() {
                put64(&mut s.rows, row + a * 8, value.to_bits());
            }
            let mut chosen = [0; 2];
            for a in 0..2 {
                let category = categories[a];
                if category > 9 {
                    return Err("ink history category outside rows".into());
                }
                if (7..=9).contains(&category) {
                    put64(
                        &mut s.rows,
                        category as usize * 16 + a * 8,
                        result[a].to_bits(),
                    );
                }
                chosen[a] = u64at(&s.rows, category as usize * 16 + a * 8);
            }
            for (i, v) in [chosen[0], chosen[1], chosen[0], chosen[1]]
                .into_iter()
                .enumerate()
            {
                put64(&mut s.aux, 0xdc0 + i * 8, v);
            }
        }
        for a in 0..2 {
            let category = u32at(&s.aux, 0xe4c + a * 4);
            let result = if u32at(data, 0xe8 + a * 4) == 4 {
                1
            } else if data[0x938 + a] == 0 {
                let count = u32at(data, 0xc0 + a * 4).wrapping_add(1);
                put32(data, 0xc0 + a * 4, count);
                s.backing[0xf50 + a] = 1;
                if category == 10 {
                    3
                } else {
                    category
                }
            } else if source[0x2ba + a] == 0 {
                put32(data, 0xe8 + a * 4, 1);
                let count = u32at(data, 0xc8 + a * 4).wrapping_add(1);
                put32(data, 0xc8 + a * 4, count);
                if category == 5 {
                    put64(&mut s.rows, 80 + a * 8, u64at(&s.aux, 0xdf0 + a * 8));
                }
                if category == 10 {
                    3
                } else {
                    category
                }
            } else if category < 10 && (1 << category) & 0x390 != 0 {
                category
            } else {
                put32(data, 0xe8 + a * 4, 4);
                let count = u32at(data, 0xb0 + a * 4).wrapping_add(1);
                put32(data, 0xb0 + a * 4, count);
                1
            };
            put32(out, 0x6c + a * 4, result);
        }
    }
    for (a, selected) in selected.iter_mut().enumerate() {
        let category = u32at(out, 0x6c + a * 4);
        if [1, 3, 4, 5, 6, 7, 8, 9].contains(&category) {
            *selected = f64at(&s.rows, category as usize * 16 + a * 8);
        }
    }
    for row in 0..10 {
        for a in 0..2 {
            let value = f64at(&s.rows, row * 16 + a * 8) * f64::from(cfg.report_scales[a]) + 0.5;
            put32(out, row * 8 + a * 4, (value as i64) as u32);
        }
    }
    if cfg.settings[0x4e1] != 0 {
        solver_transfer::store(
            (&mut data[..0xd68]).try_into().unwrap(),
            (&s.aux[..0xe78]).try_into().unwrap(),
            out,
            [s.backing[0xf50], s.backing[0xf51]],
            raw,
        );
    }
    *position = selected;
    if selected.contains(&-1.0) {
        set_states(data, 5);
    }
    tilt_flow::run(
        data,
        (&source[..0x2c9]).try_into().unwrap(),
        (&mut s.aux[..0xe78]).try_into().unwrap(),
        (&mut out[..0x64]).try_into().unwrap(),
        &mut s.work,
        ring,
        selected,
        &cfg.tilt,
        &cfg.tilt_models,
    )?;
    Ok(())
}
