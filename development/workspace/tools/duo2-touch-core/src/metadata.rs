//! Retained timing for the fixed paired-panel path. Call finish after detection.
use crate::{
    packet::{Auxiliary, Packet},
    pair::{Input, Stream},
};
pub struct Metadata {
    pub inputs: Stream,
    pub general: [[u8; 192]; 2],
    pub previous_sequence: u16,
    pub before: [u8; 192],
}
impl Default for Metadata {
    fn default() -> Self {
        Self {
            inputs: Stream::default(),
            general: [[0; 192]; 2],
            previous_sequence: 0,
            before: [0; 192],
        }
    }
}
fn put32(g: &mut [u8; 192], offset: usize, value: u32) {
    g[offset..offset + 4].copy_from_slice(&value.to_le_bytes());
}
fn get32(g: &[u8; 192], offset: usize) -> u32 {
    u32::from_le_bytes(g[offset..offset + 4].try_into().unwrap())
}
impl Metadata {
    pub fn push(&mut self, packet: &Packet) -> Result<Option<(Input, [u8; 192])>, String> {
        let region = usize::from(packet.region);
        let mut general = *self.general.get(region).ok_or("Invalid region")?;
        general[7] = 0;
        general[0xd] = 0;
        general[0xb9] = u8::from(packet.heat.is_some());
        put32(&mut general, 0x10, 10000);
        for update in &packet.auxiliary {
            match update {
                Auxiliary::Header(state, sequence, timestamp) => {
                    put32(&mut general, 0, *timestamp);
                    general[4..6].copy_from_slice(&sequence.to_le_bytes());
                    general[6] = *state;
                    general[7] = 1;
                }
                Auxiliary::Irregular(kind, interval) => {
                    put32(&mut general, 8, *interval);
                    general[0xc] = *kind;
                    general[0xd] = 1;
                }
                Auxiliary::Scan(interval, windows) => {
                    if windows.len() > 10 {
                        return Err("Invalid scan count".into());
                    }
                    put32(&mut general, 0x10, *interval);
                    general[0x14] = windows.len() as u8;
                    general[0x15..0x15 + windows.len()].copy_from_slice(windows);
                }
                Auxiliary::Gain(values) => general[0x40] = values[0],
                Auxiliary::NoisePen([noise, pen]) => {
                    general[0x41] = *pen;
                    general[0x42] = *noise;
                }
                Auxiliary::FrequencyNoise(_, values) => {
                    if values.len() > 16 {
                        return Err("Invalid noise count".into());
                    }
                    general[0x1f] = values.len() as u8;
                    for (i, value) in values.iter().enumerate() {
                        general[0x20 + i * 2..0x22 + i * 2].copy_from_slice(&value.to_le_bytes());
                    }
                }
                _ => {}
            }
        }
        let incoming = self.inputs.push(packet)?;
        self.general[region] = general;
        let Some(input) = incoming else {
            if packet.heat.is_none()
                && packet
                    .auxiliary
                    .iter()
                    .any(|u| matches!(u, Auxiliary::FirmwareBlobs(_)))
            {
                self.finish(region, false)?;
            }
            return Ok(None);
        };
        let selected = input.region;
        let panel = &self.inputs.panels[selected];
        let general = &mut self.general[selected];
        for (i, value) in panel.noise.iter().enumerate() {
            general[0x20 + i * 2..0x22 + i * 2].copy_from_slice(&value.to_le_bytes());
        }
        general[0x41..0x43].copy_from_slice(&panel.status);
        Ok(Some((input, *general)))
    }
    pub fn finish(&mut self, region: usize, detector_event: bool) -> Result<(), String> {
        let general = self.general.get_mut(region).ok_or("Invalid region")?;
        self.before = *general;
        if detector_event {
            general[0xc] = 0x34;
            general[0xd] = 1;
            let scan = get32(general, 0x10);
            put32(general, 8, scan);
        }
        let mut interval = get32(general, 0x10);
        let prior = get32(general, 8);
        let sequence = u16::from_le_bytes([general[4], general[5]]);
        if general[0xd] == 1 && prior != 0 {
            interval = interval.wrapping_add(prior);
        }
        // Reference subtraction is 32-bit, not 16-bit at sequence rollover.
        if (sequence as u32).wrapping_sub(self.previous_sequence as u32) == 2 {
            interval = interval.wrapping_add(10000);
            general[0xc] = 0x34;
        }
        put32(general, 8, interval);
        self.previous_sequence = sequence;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn timing_wraps_at_u32_and_sequence_gap_does_not_wrap_at_u16() {
        let mut m = Metadata {
            previous_sequence: 65535,
            ..Metadata::default()
        };
        m.general[0][4..6].copy_from_slice(&1u16.to_le_bytes());
        put32(&mut m.general[0], 0x10, u32::MAX);
        put32(&mut m.general[0], 8, 3);
        m.general[0][0xd] = 1;
        m.finish(0, false).unwrap();
        assert_eq!(get32(&m.general[0], 8), 2);
        assert_eq!(m.general[0][0xc], 0);
        m.general[0][4..6].copy_from_slice(&3u16.to_le_bytes());
        m.general[0][0xd] = 0;
        put32(&mut m.general[0], 0x10, 10000);
        m.finish(0, false).unwrap();
        assert_eq!(get32(&m.general[0], 8), 20000);
        assert_eq!(m.general[0][0xc], 0x34);
    }
    #[test]
    fn invalid_manual_packet_is_transactional() {
        let mut m = Metadata::default();
        let before = m.general;
        let p = Packet {
            region: 0,
            scan_time: 0,
            heat: None,
            auxiliary: vec![
                Auxiliary::Header(2, 3, 4),
                Auxiliary::Scan(100, vec![0; 11]),
            ],
            skipped: vec![],
        };
        assert!(m.push(&p).is_err());
        assert_eq!(m.general, before);
        assert_eq!(m.inputs.packets, 0);
    }
}
