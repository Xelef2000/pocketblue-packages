//! Concrete native postprocessor. Histories and report queues remain Rust-owned;
//! fixed-layout scalar snapshots synchronize the overlapping reference state.
use crate::{
    digital, entry, filter_flow, post_flow, report_pipeline, reset, smoothing_flow, snapshot::*,
    speed, track, track_input, zero_force,
};
pub struct Runtime<C> {
    pub zero: zero_force::Post,
    pub track: track_input::Input,
    pub track_config: [u8; 0x30],
    pub speed: speed::Estimator,
    pub reports: report_pipeline::Pipeline,
    pub filter: filter_flow::Config,
    pub settings: [u8; 0x2e8],
    pub jitter_limit: u32,
    pub position_offset: [i32; 2],
    pub pressure_enabled: u8,
    pub digital_mappings: [u8; 2],
    pub digital_thresholds: [u32; 2],
    /// Timestamp source in the scheduler's monotonic nanosecond units.
    pub clock: C,
}
impl<C> Runtime<C> {
    fn pool_layout(&self) -> Result<(), String> {
        if self.reports.tokens.len() != 16
            || self.reports.tokens[0] == 0
            || !self
                .reports
                .tokens
                .windows(2)
                .all(|w| w[0].checked_add(0xc8) == Some(w[1]))
        {
            return Err("postprocessor requires a contiguous sixteen-report arena".into());
        }
        if self.reports.arena.nodes.len() != 16
            || !self
                .reports
                .tokens
                .iter()
                .all(|t| self.reports.arena.nodes.contains_key(t))
        {
            return Err("incomplete postprocessor report arena".into());
        }
        Ok(())
    }
    fn load_reports(&mut self, data: &[u8; 0x1708]) -> Result<(), String> {
        self.pool_layout()?;
        for (i, token) in self.reports.tokens.iter().enumerate() {
            let node = self.reports.arena.nodes.get_mut(token).unwrap();
            node.data
                .copy_from_slice(&data[0x28 + i * 0xc8..0x28 + (i + 1) * 0xc8]);
            node.next = u64at(&node.data, 0x18);
        }
        self.reports.arena.free_head = u64at(data, 0xca8);
        self.reports.arena.allocation_failures = u32at(data, 0xcb0);
        self.reports
            .arena
            .data
            .copy_from_slice(&data[0x1090..0x11a0]);
        self.reports.arena.first = u64at(data, 0x10a0);
        self.reports.arena.second = u64at(data, 0x10a8);
        self.reports
            .interpolation
            .data
            .copy_from_slice(&data[0x11a0..0x12b8]);
        self.reports.interpolation.statistics =
            std::array::from_fn(|i| u32at(data, 0x16f0 + i * 4));
        self.reports
            .smoothing
            .data
            .copy_from_slice(&data[0x12c0..0x1518]);
        self.reports
            .outbound
            .data
            .copy_from_slice(&data[0x1528..0x1588]);
        Ok(())
    }
    fn save_reports(&self, data: &mut [u8; 0x1708]) {
        for (i, token) in self.reports.tokens.iter().enumerate() {
            data[0x28 + i * 0xc8..0x28 + (i + 1) * 0xc8]
                .copy_from_slice(&self.reports.arena.nodes[token].data);
        }
        put64(data, 0xca8, self.reports.arena.free_head);
        put32(data, 0xcb0, self.reports.arena.allocation_failures);
        data[0x1090..0x11a0].copy_from_slice(&self.reports.arena.data);
        data[0x11a0..0x12b8].copy_from_slice(&self.reports.interpolation.data);
        data[0x12c0..0x1518].copy_from_slice(&self.reports.smoothing.data);
        data[0x1528..0x1588].copy_from_slice(&self.reports.outbound.data);
        for (i, v) in self.reports.interpolation.statistics.iter().enumerate() {
            put32(data, 0x16f0 + i * 4, *v);
        }
        // Queue endpoints are tokens, not dereferenceable pointers. Tail tokens
        // retain the fixed-layout convention for inspection and replay only.
        for (offset, pending) in [
            (0x11b0, &self.reports.interpolation.pending),
            (0x1518, &self.reports.suspension.pending),
        ] {
            put64(
                data,
                offset,
                pending
                    .first()
                    .map(|i| self.reports.tokens[*i])
                    .unwrap_or(0),
            );
        }
    }
    fn save_speed(&self, data: &mut [u8; 0x1708]) {
        let d = &mut data[0xfb0..0x1048];
        d[0x38] = u8::from(self.speed.stopped);
        d[0x8c] = u8::from(self.speed.updated);
        for (offset, value) in [
            (0x3c, self.speed.frequency),
            (0x70, self.speed.speed),
            (0x84, self.speed.raw_speed),
            (0x88, self.speed.smooth),
            (0x90, self.speed.threshold),
        ] {
            put32(d, offset, value.to_bits());
        }
        for (i, value) in self.speed.selected.iter().enumerate() {
            put32(d, 0x74 + i * 4, value.to_bits());
        }
    }
}
impl<C: FnMut() -> Result<i64, String>> post_flow::Stages for Runtime<C> {
    fn digital(&mut self, b: &mut post_flow::Buffers) -> Result<(), String> {
        let mut stage = digital::DigitalPost {
            data: b.data,
            mappings: self.digital_mappings,
            thresholds: self.digital_thresholds,
        };
        let result = stage.update((&b.source[..0x150]).try_into().unwrap());
        b.data = stage.data;
        result
    }
    fn zero(&mut self, b: &mut post_flow::Buffers) -> Result<(), String> {
        self.zero.data.copy_from_slice(&b.data[0xcb8..0xfb0]);
        self.zero
            .distance
            .data
            .copy_from_slice(&self.zero.data[0x100..0x2f0]);
        self.zero.entries =
            entry::History::from_snapshot(self.zero.data[0x98..0xe8].try_into().unwrap())?;
        let input = zero_force::prepare(
            (&b.source[..0x14c]).try_into().unwrap(),
            self.pressure_enabled,
        );
        self.zero.voltage_update = None;
        self.zero.distance.average_update = None;
        let result = self.zero.update(&input);
        b.data[0xcb8..0xfb0].copy_from_slice(&self.zero.data);
        b.output[0x140..0x18d].copy_from_slice(&result?);
        Ok(())
    }
    fn track(&mut self, b: &mut post_flow::Buffers) -> Result<u32, String> {
        self.pool_layout()?;
        self.track.data = b.data;
        let base = self.reports.tokens[0];
        let mut head = 0;
        let mut allocation_error = None;
        let result = track_input::run(
            &mut self.track,
            self.track_config,
            &b.source,
            (&b.output[0x140..0x18d]).try_into().unwrap(),
            &mut b.current,
            &mut [0; 0xb8],
            |data| {
                let token = u64at(data, 0xca8);
                if token == 0 {
                    let count = u32at(data, 0xcb0).wrapping_add(1);
                    put32(data, 0xcb0, count);
                    return None;
                }
                let index = token
                    .checked_sub(base)
                    .filter(|v| v % 0xc8 == 0)
                    .map(|v| v / 0xc8);
                let Some(index) = index.filter(|v| *v < 16) else {
                    allocation_error = Some("invalid report pool head".to_string());
                    return None;
                };
                let offset = 0x28 + index as usize * 0xc8;
                let mut report: [u8; 0xc8] = data[offset..offset + 0xc8].try_into().unwrap();
                put64(data, 0xca8, u64at(&report, 0x18));
                report[0x18..0x20].fill(0);
                head = token;
                Some(track_input::Allocation {
                    report,
                    alias: Some(offset),
                })
            },
        );
        b.data = self.track.data;
        if let Some(e) = allocation_error {
            return Err(e);
        }
        let (status, category, report) = result?;
        b.category = category.unwrap_or(0);
        b.head = if report.is_some() { head } else { 0 };
        Ok(status)
    }
    fn speed(&mut self, b: &mut post_flow::Buffers, input: &[u8; 0xc0]) -> Result<(), String> {
        let output = self.speed.update(speed::Input {
            state: input[4],
            kind: u32at(input, 0x10),
            mode: u32at(input, 0x20),
            category: u32at(input, 0x28),
            suppressed: input[0x34] != 0,
            position: [i32at(input, 0x5c), i32at(input, 0x60)],
            noise: [f32at(input, 0x40), f32at(input, 0x44)],
            timestamp: i32at(input, 0x50),
            frequency: f32at(input, 0xbc),
        })?;
        self.save_speed(&mut b.data);
        b.output[0x1ca..0x1cc].copy_from_slice(&output);
        Ok(())
    }
    fn reports(&mut self, b: &mut post_flow::Buffers) -> Result<(), String> {
        self.load_reports(&b.data)?;
        let smoothing = smoothing_flow::Config {
            filter: &self.filter,
            settings: &self.settings,
            jitter_limit: self.jitter_limit,
            position_offset: self.position_offset,
        };
        let input = report_pipeline::Input {
            head: b.head,
            noisy_mode: u32at(&b.source, 0x12c),
            acquisition: u32at(&b.source, 0x130),
            bounds: std::array::from_fn(|i| i32at(&b.data, 0x16a8 + i * 4)),
            enabled: b.data[0x16b8] & 1 != 0,
            current: &b.current,
            smoothing: &smoothing,
        };
        let result = self.reports.run(&mut b.output, &input, &mut self.clock);
        self.save_reports(&mut b.data);
        result
    }
    fn reset(&mut self, b: &mut post_flow::Buffers) -> Result<(), String> {
        let mut track = track::Track {
            data: b.data[0x1048..0x1090].try_into().unwrap(),
            config: self.track_config,
        };
        track.reset();
        b.data[0x1048..0x1090].copy_from_slice(&track.data);
        self.load_reports(&b.data)?;
        let result = self.reports.reset();
        self.save_reports(&mut b.data);
        result?;
        reset::digital((&mut b.data[0x1588..0x1658]).try_into().unwrap());
        self.zero.data.copy_from_slice(&b.data[0xcb8..0xfb0]);
        reset::zero(&mut self.zero.data);
        for history in &mut self.zero.histories {
            history.clear();
        }
        self.zero
            .distance
            .data
            .copy_from_slice(&self.zero.data[0x100..0x2f0]);
        b.data[0xcb8..0xfb0].copy_from_slice(&self.zero.data);
        self.speed.reset();
        self.save_speed(&mut b.data);
        Ok(())
    }
}
