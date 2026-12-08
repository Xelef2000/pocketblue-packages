//! Per-window manager configuration from owned calibration and current state.
use crate::{calibration_memory::View, feedback, manager_flow, manager_report};
fn at(p: u64, n: u64) -> Result<u64, String> {
    p.checked_add(n)
        .ok_or_else(|| "manager calibration address overflow".into())
}
fn ptr(v: &View<'_>, p: u64, n: u64) -> Result<u64, String> {
    v.u64(at(p, n)?)
}
pub fn with_config<R>(
    v: &View<'_>,
    object: u64,
    source: u64,
    feedback_address: u64,
    run: impl FnOnce(&manager_flow::Config<'_>) -> Result<R, String>,
) -> Result<R, String> {
    let cfg = v.u64(v.u64(0xc2df90)?)?;
    let mode = v.u32(at(source, 0x30)?)?;
    let posture = v.u64(0xc2dfd0)?;
    let routing_enabled = v.byte(at(cfg, 0x38)?)? > 2;
    let extended = v.byte(at(feedback_address, 0x348)?)? != 0;
    let mi = extended && v.byte(0xd20b40)? & 1 != 0;
    let ci = mi && v.byte(v.u64(0xc2df88)?)? & 1 != 0;
    let mut vendors = [[0; 8]; 49];
    for (i, row) in vendors.iter_mut().enumerate() {
        *row = v.array(0x2a3798 + i as u64 * 8)?;
    }
    let report = manager_report::ReportConfig {
        pi: v.f64(0xa0eb0)?,
        axis_order: v.byte(at(cfg, 0x48)?)?,
        flip: [
            v.byte(ptr(v, object, 0x1c0)?)?,
            v.byte(ptr(v, object, 0x1c8)?)?,
        ],
        swap: v.byte(ptr(v, object, 0x1d0)?)?,
        dimensions: [v.u32(at(object, 0x150)?)?, v.u32(at(object, 0x154)?)?],
    };
    let routing = manager_report::Routing {
        enabled: routing_enabled,
        gap: if routing_enabled {
            v.u32(at(posture, 0x30)?)?
        } else {
            0
        },
        boundary_width: if routing_enabled {
            v.u32(at(cfg, 0x68)?)?
        } else {
            0
        },
        left: if routing_enabled {
            v.u32(at(posture, 4)?)?
        } else {
            0
        },
        fold: if routing_enabled {
            v.byte(at(posture, 0x20)?)?
        } else {
            0
        },
        relative: routing_enabled && v.byte(at(cfg, 0x863)?)? != 0,
    };
    let feedback = feedback::Config {
        manager_initialized: mi,
        configuration_initialized: ci,
        manager_bytes: if mi {
            v.array(0xd1d630 + 0x350c)?
        } else {
            [0; 2]
        },
        flag: ci && v.byte(at(cfg, 0xa062)?)? != 0,
    };
    run(&manager_flow::Config {
        unsigned_time: v.byte(at(cfg, 0xcd0)?)?,
        relative_time: if mode < 17 {
            v.u16(at(v.u64(0xc2e410)?, u64::from(mode) * 2)?)?
        } else {
            0
        },
        vendors: &vendors,
        border_defaults: v.array(0x12a678)?,
        report: &report,
        routing: &routing,
        feedback: &feedback,
    })
}
