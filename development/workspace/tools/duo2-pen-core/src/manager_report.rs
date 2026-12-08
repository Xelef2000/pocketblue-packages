//! Final report packing and panel routing, with explicit orientation and clock state.
use crate::snapshot::*;
pub struct ReportConfig {
    pub pi: f64,
    pub axis_order: u8,
    pub flip: [u8; 2],
    pub swap: u8,
    pub dimensions: [u32; 2],
}
pub fn prepare(
    source: &mut [u8; 20],
    out: &mut [u8; 32],
    timestamp: u16,
    transform: u8,
    previous: &mut u32,
    cfg: &ReportConfig,
) -> Result<(), String> {
    out[0] = 1;
    out[1] = source[2];
    out[4..12].copy_from_slice(&source[4..12]);
    let pressure = ((u16at(source, 12) as f32) * 15.999_756_f32).min(65535.0);
    put16(out, 12, pressure as i32 as u16);
    let mut timestamp = timestamp as u32;
    let delta = previous.wrapping_sub(timestamp) as i32;
    if delta < 150 && i64::from(timestamp) <= i64::from(*previous as i32) {
        timestamp = previous.wrapping_add(1);
    }
    *previous = if out[1] != 0 { timestamp & 65535 } else { 0 };
    put16(out, 18, timestamp as u16);
    out[20] = source[3];
    let mut tilt = u16at(source, 14);
    let azimuth = u16at(source, 16);
    if tilt == 65535 || azimuth == 65535 {
        put32(out, 14, 0);
        return Ok(());
    }
    if tilt >> 3 > 1124 {
        tilt = 8999;
        put16(source, 14, tilt);
    }
    if !cfg.pi.is_finite() || cfg.pi <= 0.0 {
        return Err("invalid report angle constant".into());
    }
    let tangent = ((f64::from(tilt) / 100.0) as f32 as f64 * cfg.pi / 180.0).tan();
    let angle = f64::from(((36000.0 - f64::from(azimuth)) as f32) / 100.0) * cfg.pi / 180.0;
    let (mut sine, mut cosine) = (angle.sin(), angle.cos());
    if cfg.axis_order != 1 {
        std::mem::swap(&mut sine, &mut cosine);
    }
    for (offset, component) in [(14, sine), (16, cosine)] {
        let value = (component * tangent).atan() * 180.0 / cfg.pi * 100.0 + 0.0;
        put16(out, offset, value as i32 as u16);
    }
    if transform == 1 {
        let mut xy = [u32at(out, 4), u32at(out, 8)];
        for (axis, value) in xy.iter_mut().enumerate() {
            if cfg.flip[axis] != 0 {
                *value = cfg.dimensions[axis].wrapping_sub(*value);
            }
        }
        if cfg.swap != 0 {
            xy.swap(0, 1);
        }
        put32(out, 4, xy[0]);
        put32(out, 8, xy[1]);
    }
    Ok(())
}
pub struct Routing {
    pub enabled: bool,
    pub gap: u32,
    pub boundary_width: u32,
    pub left: u32,
    pub fold: u8,
    pub relative: bool,
}
impl Routing {
    pub fn route(&self, report: &mut [u8; 32]) -> Option<u8> {
        report[0x15] = 0;
        if !self.enabled {
            return None;
        }
        let boundary = self.boundary_width.wrapping_add(self.gap >> 1) as i32;
        let mut x = u32at(report, 4) as i32 as i64;
        let region = if x > i64::from(boundary) {
            if self.relative {
                if self.fold & 1 != 0 {
                    x += i64::from(self.gap);
                }
                put32(report, 4, (x - i64::from(boundary)) as u32);
            }
            u8::from(self.left == 0)
        } else {
            self.left as u8
        };
        report[0x15] = region;
        Some(region)
    }
}

pub fn update(
    manager: &mut [u8; 0x3510],
    previous: &mut u32,
    cfg: &ReportConfig,
    routing: &Routing,
    identity: u32,
) -> Result<(), String> {
    let count = manager[0x47f] as usize;
    if count > 9 {
        return Err("pen report count outside nine-report layout".into());
    }
    manager[0] = count as u8;
    for index in 0..count {
        let source_offset = 0x35c + index * 20;
        let output_offset = 4 + index * 32;
        let mut source: [u8; 20] = manager[source_offset..source_offset + 20]
            .try_into()
            .unwrap();
        let mut output: [u8; 32] = manager[output_offset..output_offset + 32]
            .try_into()
            .unwrap();
        let timestamp = u16at(&source, 0).wrapping_add(index as u16);
        let result = prepare(&mut source, &mut output, timestamp, 1, previous, cfg);
        manager[source_offset..source_offset + 20].copy_from_slice(&source);
        if result.is_err() {
            manager[output_offset..output_offset + 32].copy_from_slice(&output);
            return result;
        }
        if let Some(region) = routing.route(&mut output) {
            put32(manager, 0x144, region as u32);
        }
        output[28] = 0x5e;
        output[29] = 4;
        put32(&mut output, 24, identity);
        manager[output_offset..output_offset + 32].copy_from_slice(&output);
    }
    Ok(())
}
