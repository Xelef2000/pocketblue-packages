//! Native feature-vector assembly, model evaluation and position combination.
use crate::{
    geometry::Combination, selection::Topology, snapshot::*, support_state, tilt_flow::Models,
};
pub struct Request {
    pub model: u32,
    pub method: u32,
    pub history: bool,
}
pub fn dispatch(
    data: &mut [u8; 0xd70],
    aux: &mut [u8; 0xe78],
    rows: &mut [u8; 160],
    request: &Request,
    models: &Models<'_>,
    topology: &Topology<'_>,
) -> Result<(), String> {
    let Request {
        model,
        method,
        history,
    } = *request;
    if method > 9 {
        return Err("prediction method outside bounded rows".into());
    }
    let states = [u32at(aux, 0xe44), u32at(aux, 0xe48)];
    let categories = [u32at(aux, 0xe4c), u32at(aux, 0xe50)];
    let history = history || states == [2, 2];
    let mut results = [(-1.0f64).to_bits(); 2];
    let row = method as usize * 16;
    for axis in 0..2 {
        let vector = 0xb90 + axis * 0xc8;
        if axis == 0 || categories[axis] != 1 {
            for i in 0..25 {
                put32(data, vector + i * 8, u32::MAX);
            }
        }
        if categories[axis] == 1 {
            continue;
        }
        let fields = if method == 7 {
            let base = 0xc40 + axis * 0x30;
            [base + 8, base, base + 32, base + 40, base + 24, base + 16]
        } else {
            let base = axis * 0x48;
            [
                0x9d0 + base,
                0x9b8 + base,
                0xb70 + axis * 0x70,
                0xb78 + axis * 0x70,
                0xb58 + axis * 0x70,
                0x9e0 + base,
            ]
        };
        put64(data, vector + 8, u64at(aux, fields[1]));
        if [1, 2].contains(&states[axis]) {
            for i in [0, 2, 3, 4, 5] {
                put64(data, vector + i * 8, u64at(aux, fields[i]));
            }
        }
        if history {
            put64(
                data,
                vector + 48,
                u64at(aux, if axis == 0 { 0xbb8 } else { 0xc28 }),
            );
            put64(
                data,
                vector + 56,
                u64at(aux, if axis == 0 { 0xc28 } else { 0xbb8 }),
            );
        }
        if categories[axis] & 0xffff_fffe == 6 {
            data[vector + 64..vector + 200]
                .copy_from_slice(&aux[0xca0 + axis * 0x88..0xca0 + axis * 0x88 + 136]);
        }
        if !models.outer_present {
            return Err("prediction model map is not initialized".into());
        }
        if !models.vendor_present {
            return Err("prediction vendor map is not initialized".into());
        }
        let program =
            models.programs[axis].ok_or("prediction entry outside reconstructed programs")?;
        results[axis] = program.evaluate(&std::array::from_fn(|i| u64at(data, vector + i * 8)))?;
        put64(rows, row + axis * 8, results[axis]);
        put64(aux, 0xe20 + axis * 8, results[axis]);
    }
    let mut near = [(false, None); 2];
    if model == 4 {
        for axis in [usize::from(data[0xb70] != 0), usize::from(data[0xb70] == 0)] {
            let antenna = aux[0xe54 + axis]
                .wrapping_add(aux[0xe60 + axis])
                .wrapping_sub(4);
            near[axis] = support_state::antenna(
                axis as u8,
                antenna,
                1,
                topology.regions,
                topology.stitched,
                topology.lookup,
                [data[0xb6e], data[0xb6f]],
                data[0xb70],
            )?;
        }
    }
    let (output, _) = Combination {
        model,
        previous: results.map(f64::from_bits),
        candidate: [f64at(rows, row), f64at(rows, row + 8)],
        coarse: [f64at(aux, 0xdf0), f64at(aux, 0xdf8)],
        border_centres: [f64at(aux, 0xe10), f64at(aux, 0xe18)],
        selected_border: u32at(aux, 0xe6c),
        flip_axes: [data[0xb6e], data[0xb6f]],
        swap_axes: data[0xb70],
        near_borders: near,
    }
    .run()?;
    for (axis, v) in output.into_iter().enumerate() {
        put64(rows, row + axis * 8, v.to_bits());
    }
    Ok(())
}

pub struct FlowConfig<'a> {
    pub topology: Topology<'a>,
    pub features: crate::feature_flow::Config<'a>,
    pub models: [Models<'a>; 5],
    /// Optional snapshot overlap of position rows with auxiliary tail storage.
    pub row_alias: Option<usize>,
}
#[allow(clippy::too_many_arguments)]
pub fn flow(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x3f8],
    raw: &[u8; 0x600],
    aux: &mut [u8; 0xf00],
    rows: &mut [u8; 160],
    scratch: &mut [u64; 2],
    near: bool,
    border: bool,
    cfg: &FlowConfig<'_>,
) -> Result<(), String> {
    if ![1, 2].contains(&source[0x2b0]) {
        return Ok(());
    }
    for axis in 0..2 {
        if u32at(aux, 0xe4c + axis * 4) == 10 {
            put32(aux, 0xe4c + axis * 4, 3);
        }
    }
    if cfg.topology.regions.is_empty() || cfg.topology.regions.len() > 32 {
        return Err("Xgboost region count outside bounded table".into());
    }
    if cfg.topology.stitched == 1
        && cfg.topology.regions.len() > 1
        && cfg.topology.lookup.len() > 256
    {
        return Err("Xgboost region lookup is unbounded".into());
    }
    let current =
        std::array::from_fn(|a| aux[0xe54 + a].wrapping_add(aux[0xe60 + a]).wrapping_sub(4));
    let reference = [aux[0xe64], aux[0xe65]];
    let area = cfg.topology.area(current, reference)?;
    put32(aux, 0xe70, area);
    let mut state = crate::history::RingHistory {
        x: f64at(aux, 0x600),
        y: f64at(aux, 0x608),
        remaining: u32at(aux, 0x610),
        recovery: u32at(aux, 0x614),
        force: aux[0x618],
    };
    let mut distance = [0.0; 2];
    if data[0xd2f] == 0 {
        state.missing_signal();
        let available = area == 1 && near || area == 2 && border;
        if !state.during_corruption() {
            if state.valid_history() {
                state.start();
            } else if !available {
                state.force = 1;
            }
        } else if available {
            state.force = 0;
        }
    } else {
        distance = std::array::from_fn(|a| f64at(aux, 0xdf0 + a * 8) - f64at(aux, 0xe00 + a * 8));
        state.set_history(distance[0], distance[1]);
    }
    let mut history = false;
    if state.use_history() {
        let old = state.get_history();
        if area == 0 || area == 1 && !near || area == 2 && !border {
            distance = old;
            history = true;
        }
    }
    put64(aux, 0x600, state.x.to_bits());
    put64(aux, 0x608, state.y.to_bits());
    put32(aux, 0x610, state.remaining);
    put32(aux, 0x614, state.recovery);
    aux[0x618] = state.force;
    *scratch = distance.map(f64::to_bits);
    crate::feature_flow::run(
        data,
        source,
        raw,
        aux,
        &crate::feature_flow::Request {
            distance,
            area,
            near,
            border,
            history,
        },
        &cfg.features,
    )?;
    let categories = [u32at(aux, 0xe4c), u32at(aux, 0xe50)];
    let methods = [u32at(aux, 0xe44), u32at(aux, 0xe48)];
    if methods[0] == 5 || categories[0] & 0xffff_fffe == 4 || categories[1] == 4 {
        return Ok(());
    }
    if !state.during_corruption() && methods.contains(&1) || state.force_centroids() {
        for i in 0..4 {
            put32(aux, 0xe44 + i * 4, 1);
        }
        return Ok(());
    }
    let (model, method) = if categories.contains(&6) {
        let (model, border) = cfg.topology.edge_model(current, reference)?;
        put32(aux, 0xe6c, border);
        for (model, method) in [(0, 3), (4, 7)] {
            dispatch_flow(
                data,
                aux,
                rows,
                &Request {
                    model,
                    method,
                    history,
                },
                cfg,
            )?;
        }
        (model, 6)
    } else if categories.contains(&7) {
        (4, 7)
    } else {
        (0, 3)
    };
    dispatch_flow(
        data,
        aux,
        rows,
        &Request {
            model,
            method,
            history,
        },
        cfg,
    )?;
    if categories.iter().any(|v| *v > 9) {
        return Err("Xgboost category outside position rows".into());
    }
    let x = u64at(rows, categories[0] as usize * 16);
    let y = u64at(rows, categories[1] as usize * 16 + 8);
    for (i, v) in [x, y, x, y].into_iter().enumerate() {
        put64(aux, 0xdc0 + i * 8, v);
    }
    Ok(())
}

fn dispatch_flow(
    data: &mut [u8; 0xd70],
    aux: &mut [u8; 0xf00],
    rows: &mut [u8; 160],
    request: &Request,
    cfg: &FlowConfig<'_>,
) -> Result<(), String> {
    if cfg
        .row_alias
        .is_some_and(|offset| !(0xe78..=0xf00).contains(&offset))
    {
        return Err("invalid prediction row overlap".into());
    }
    let result = dispatch(
        data,
        (&mut aux[..0xe78]).try_into().unwrap(),
        rows,
        request,
        &cfg.models[request.model as usize],
        &cfg.topology,
    );
    if let Some(offset) = cfg.row_alias {
        let length = (aux.len() - offset).min(rows.len());
        aux[offset..offset + length].copy_from_slice(&rows[..length]);
    }
    result
}
