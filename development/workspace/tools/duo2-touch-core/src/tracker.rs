//! Composed persistent tracker from detector reports to native contact frames.
use crate::{
    detection::{u16at, u32at},
    palm::sequence_gap,
    tracker_coordinates as coordinates, tracker_matching as matching, tracker_post as post,
    tracker_store::{Admission, Events, FrameState, Preparation, Report, Store},
    tracker_update as update,
};
pub struct Profile {
    pub updates: [update::Profile; 20],
    pub admission: Admission,
    pub closure: update::Closure,
    pub closure_small_limits: [u8; 2],
    pub matching: matching::Policy,
    pub groups: matching::Groups,
    pub post: post::Profile,
    pub detected: coordinates::Profile,
    pub velocity_threshold: f32,
    pub size_weight: f32,
    pub size_smoothing: u8,
    pub regional_count: usize,
    pub blocked_threshold: u16,
    pub palm_gate_window: u16,
    pub thresholds: Vec<f32>,
}
pub struct Tracker {
    pub store: Store,
    pub events: Events,
    pub state: FrameState,
    pub detected: coordinates::Detected,
    pub buffers: [post::Reports; 2],
    pub buffer_index: usize,
    pub groups: [u8; 48],
    pub source: u8,
    pub palm_sequence: u16,
    pub palm_gate: u8,
    pub frames: u64,
}
impl Default for Tracker {
    fn default() -> Self {
        Self {
            store: Store::default(),
            events: Events::default(),
            state: FrameState::default(),
            detected: coordinates::Detected::default(),
            buffers: std::array::from_fn(|_| post::Reports::default()),
            buffer_index: 0,
            groups: [0; 48],
            source: 2,
            palm_sequence: 0,
            palm_gate: 0,
            frames: 0,
        }
    }
}
pub struct Output {
    pub incoming: Vec<Report>,
    pub general: [u8; 192],
    pub actions: Vec<String>,
    pub feedback: Option<u8>,
}
impl Tracker {
    #[allow(clippy::too_many_arguments)]
    pub fn push(
        &mut self,
        reports: &[Report],
        mut general: [u8; 192],
        p: &Profile,
        mut gate: u8,
        detector_event: bool,
        heat: bool,
        palm_gate: Option<u8>,
    ) -> Result<Output, &'static str> {
        if general[6] >= 6 || p.regional_count > 80 || reports.len() > 48 {
            return Err("Invalid tracker frame");
        }
        let sequence = u16at(&general, 4);
        let previous = self.source;
        self.source = [1, 2, 0, 1, 0, 1][general[6] as usize];
        if let Some(g) = palm_gate {
            self.palm_sequence = sequence;
            self.palm_gate = g;
        }
        if self.source == 1 && sequence_gap(self.palm_sequence, sequence) < p.palm_gate_window {
            gate = self.palm_gate;
        }
        self.events.retire(&mut self.store, sequence, previous);
        if detector_event {
            general[12..14].copy_from_slice(&[0x34, 1]);
            general.copy_within(16..20, 8);
        }
        let mut event = self.events.timing(&mut general, 0);
        self.events
            .history(event, u8::from(heat), usize::from(heat), reports.len());
        let interval = u32at(&general, if event == 1 { 8 } else { 16 }) as f32 * 1e-6;
        let normal_delta = u32at(&general, 16) as f32 * 1e-6;
        let single = u8::from(self.source == 1);
        let mut region = self.source;
        let mut frame = Preparation {
            delta: interval,
            noise: general[0x42],
            blocked: [
                u8::from(u16at(&general, 0x1e + p.regional_count * 2) >= p.blocked_threshold),
                u8::from(u16at(&general, 0x20) >= p.blocked_threshold),
            ],
            irregular: 0,
            carried: reports.len(),
            flag: 0,
        };
        self.buffer_index ^= 1;
        let output = &mut self.buffers[self.buffer_index];
        output.gaps = [0; 5];
        let mut noise = [0; 256];
        for (i, v) in noise.iter_mut().take(80).enumerate() {
            *v = u16at(&general, 32 + i * 2);
        }
        let mut closure = p.closure.clone();
        closure.high_noise = frame.noise;
        closure.small_limit = p.closure_small_limits[usize::from(single != 0)];
        let close_frame = update::CloseFrame {
            source: single,
            noise: general[0x40],
            delta: interval,
        };
        if event == 1 && general[12] != 0x33 {
            self.state
                .prepare(&mut self.store, &frame, p.velocity_threshold);
            update::close_all(
                &mut self.store,
                &closure,
                &close_frame,
                event,
                self.events.carried,
                previous,
                self.state.delta,
                p.closure.radius_step,
            );
            post::process(
                &mut self.store,
                output,
                &p.post,
                sequence,
                previous,
                self.source,
                self.state.previous_flag,
            )?;
            if !heat && reports.is_empty() {
                self.frames += 1;
                return Ok(Output {
                    incoming: reports.to_vec(),
                    general,
                    actions: vec![],
                    feedback: None,
                });
            }
            region = [1, 2, 0, 1, 0, 1][general[6] as usize];
            frame.irregular = 1;
            event = 0;
        }
        let incoming = self
            .detected
            .prepare(reports, &p.detected, &noise, single)?;
        frame.flag = self.detected.dropped;
        self.state
            .prepare(&mut self.store, &frame, p.velocity_threshold);
        self.groups[45] = 0;
        let mut admission = p.admission.clone();
        admission.source = single;
        admission.kind = general[6];
        admission.config_byte = self.state.current_flag;
        admission.irregular = self.events.carried;
        admission.blocked = self.state.blocked;
        let count = general[0x1f] as usize;
        let thresholds = &p.thresholds[..count.saturating_sub(1).min(p.thresholds.len())];
        let update_frame = update::Frame {
            interval,
            source: single,
            special: previous,
            region,
            gate,
            irregular: self.events.carried,
            thresholds,
            snrs: &noise,
            count,
        };
        let policy = matching::Policy {
            frame_mode: single,
            interval,
            full_allowance: self.state.high_noise,
            half_allowance: self.state.enough_velocity,
            ..p.matching
        };
        let context = matching::Context {
            admission: &admission,
            closure: &closure,
            close_frame: &close_frame,
            previous_source: previous,
            updates: &p.updates,
            frame: &update_frame,
            policy: &policy,
            noise: frame.noise,
            size_weight: p.size_weight,
            size_smoothing: p.size_smoothing,
        };
        let groups = matching::Groups {
            delta: normal_delta,
            previous_source: previous,
            ..p.groups
        };
        let (incoming, actions) = if incoming.is_empty() {
            update::close_all(
                &mut self.store,
                &closure,
                &close_frame,
                event,
                self.events.carried,
                previous,
                self.state.delta,
                p.closure.radius_step,
            );
            (incoming, vec!["close-all".into()])
        } else {
            matching::run(
                &mut self.store,
                &incoming,
                &mut self.groups,
                &groups,
                &context,
            )?
        };
        let feedback = post::process(
            &mut self.store,
            output,
            &p.post,
            sequence,
            previous,
            self.source,
            self.state.previous_flag,
        )?;
        self.frames += 1;
        Ok(Output {
            incoming,
            general,
            actions,
            feedback,
        })
    }
}
