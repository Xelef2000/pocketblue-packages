//! Packet-to-contact pipeline for the paired, flat, inactive-pen research profile.
use crate::{
    detector::{Detector, Frame},
    firmware::Firmware,
    metadata::Metadata,
    packet::{Auxiliary, Packet},
    palm::sequence_gap,
    pen_rejection,
    tracker::{Profile, Tracker},
};
pub struct Pipeline {
    pub detector: Detector,
    pub tracker: Tracker,
    pub profile: Profile,
    pub metadata: Metadata,
    pub buffers: [[u8; 2500]; 2],
    pub firmware: [Firmware; 2],
    pub packets: u64,
    pub paired: u64,
    pub firmware_frames: u64,
    pub irregular: u64,
    pub handoffs: u64,
}
impl Pipeline {
    pub fn new(detector: Detector, tracker: Tracker, profile: Profile) -> Self {
        let mut buffers = [[0; 2500]; 2];
        buffers[1].copy_from_slice(&detector.reports.data);
        Self {
            detector,
            tracker,
            profile,
            metadata: Metadata::default(),
            buffers,
            firmware: std::array::from_fn(|_| Firmware::default()),
            packets: 0,
            paired: 0,
            firmware_frames: 0,
            irregular: 0,
            handoffs: 0,
        }
    }
    pub fn push(&mut self, packet: &Packet) -> Result<Option<[u8; 484]>, String> {
        self.packets += 1;
        let input = self.metadata.push(packet)?;
        let (selected, result);
        if let Some((item, general)) = input {
            selected = item.region;
            self.detector
                .reports
                .data
                .copy_from_slice(&self.buffers[selected]);
            let palm = &self.detector.palm;
            let remaining = if palm.remaining != 0 {
                palm.profile
                    .duration
                    .saturating_sub(sequence_gap(palm.previous, item.sequence))
            } else {
                0
            };
            let palm_gate = u8::from(remaining != 0);
            let mut pen = pen_rejection::Frame {
                category: 180,
                ..Default::default()
            };
            self.detector.push(Frame {
                heat: &item.heat,
                sequence: item.sequence,
                noise: &item.noise,
                pen_source: 0,
                source: 0,
                pen: &mut pen,
                pen_position: None,
                rows: &item.rows,
                orientation_count: 2,
                frame_mode: 2,
            })?;
            self.buffers[selected].copy_from_slice(&self.detector.reports.data);
            let buffer = &self.buffers[selected];
            let event = buffer[0] == 1 && buffer[2] == 1;
            let reports = (0..buffer[0] as usize)
                .map(|i| buffer[4 + i * 52..4 + (i + 1) * 52].try_into().unwrap())
                .collect::<Vec<_>>();
            result = self.tracker.push(
                &reports,
                general,
                &self.profile,
                buffer[1],
                event,
                true,
                Some(palm_gate),
            )?;
            self.metadata.finish(selected, event)?;
            self.paired += 1;
        } else if packet.heat.is_none() {
            selected = packet.region as usize;
            let blobs = packet
                .auxiliary
                .iter()
                .filter_map(|u| {
                    if let Auxiliary::FirmwareBlobs(b) = u {
                        Some(b.as_slice())
                    } else {
                        None
                    }
                })
                .collect::<Vec<_>>();
            let irregular = blobs.is_empty()
                && packet
                    .auxiliary
                    .iter()
                    .any(|u| matches!(u, Auxiliary::Irregular(..)));
            if blobs.is_empty() && !irregular {
                return Ok(None);
            }
            if blobs.len() > 1 {
                return Err("Multiple firmware sections".into());
            }
            if irregular {
                self.metadata.finish(selected, false)?;
                self.irregular += 1;
            } else {
                self.firmware_frames += 1;
            }
            let [w, h] = self.detector.profile.post.reports.dimensions;
            let reports = self.firmware[selected].decode(
                blobs.first().copied().unwrap_or(&[]),
                &mut self.buffers[selected],
                w,
                h,
            )?;
            result = self.tracker.push(
                &reports,
                self.metadata.before,
                &self.profile,
                self.buffers[selected][1],
                false,
                false,
                None,
            )?;
            if let Some(feedback) = result.feedback {
                let retained = result
                    .incoming
                    .first()
                    .copied()
                    .unwrap_or_else(|| self.buffers[selected][4..56].try_into().unwrap());
                let sequence = u16::from_le_bytes(self.metadata.before[4..6].try_into().unwrap());
                self.detector.transition(
                    &retained,
                    sequence,
                    0,
                    feedback,
                    self.firmware[selected].history_flags,
                )?;
                self.handoffs += 1;
            }
        } else {
            return Ok(None);
        }
        if result.general != self.metadata.general[selected] {
            return Err("Tracker and packet timing diverged".into());
        }
        for (i, r) in result.incoming.iter().enumerate() {
            self.buffers[selected][4 + i * 52..4 + (i + 1) * 52].copy_from_slice(r);
        }
        Ok(Some(self.tracker.buffers[self.tracker.buffer_index].data))
    }
}
