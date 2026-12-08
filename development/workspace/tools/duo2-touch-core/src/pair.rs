//! Fixed flat D6 30x21-per-panel input assembly. Detector/tracker state is separate.
use crate::packet::{Auxiliary, Packet};
pub const STRIDE: usize = 288;
pub const ROWS: usize = 21;
pub const WIDTH: usize = 30;
#[derive(Clone)]
pub struct Panel {
    pub enabled: bool,
    pub heat_available: bool,
    pub cycle: u16,
    pub heat: Vec<u8>,
    pub noise: [u16; 16],
    pub noise_count: usize,
    pub noise_present: bool,
    pub status: [u8; 2],
    pub status_present: bool,
}
impl Default for Panel {
    fn default() -> Self {
        Self {
            enabled: false,
            heat_available: false,
            cycle: 0,
            heat: vec![0; STRIDE * ROWS * 2],
            noise: [0; 16],
            noise_count: 0,
            noise_present: false,
            status: [0; 2],
            status_present: false,
        }
    }
}
pub struct Stream {
    pub panels: [Panel; 2],
    pub windows: [[u8; 256]; 2],
    pub packets: u64,
    pub pairs: u64,
}
impl Default for Stream {
    fn default() -> Self {
        Self {
            panels: Default::default(),
            windows: [[0; 256]; 2],
            packets: 0,
            pairs: 0,
        }
    }
}
pub struct Input {
    pub region: usize,
    pub sequence: u16,
    pub heat: Vec<u8>,
    pub noise: Vec<u16>,
    pub rows: [u8; 256],
}
impl Stream {
    pub fn push(&mut self, packet: &Packet) -> Result<Option<Input>, String> {
        let region = usize::from(packet.region);
        if region > 1 {
            return Err("invalid touch region".into());
        }
        let mut panel = self.panels[region].clone();
        let mut windows = self.windows[region];
        panel.enabled = false;
        panel.heat_available = false;
        panel.noise_present = false;
        panel.status_present = false;
        for u in &packet.auxiliary {
            match u {
                Auxiliary::Header(_, cycle, _) => {
                    panel.enabled = true;
                    panel.cycle = *cycle;
                }
                Auxiliary::FrequencyNoise(_, values) => {
                    if values.len() > 16 {
                        return Err("noise count exceeds bound".into());
                    }
                    panel.noise[..values.len()].copy_from_slice(values);
                    panel.noise_count = values.len();
                    panel.noise_present = true;
                }
                Auxiliary::NoisePen([noise, pen]) => {
                    panel.status = [*pen, *noise];
                    panel.status_present = true;
                }
                Auxiliary::Scan(_, values) => {
                    if values.len() > 10 {
                        return Err("scan count exceeds bound".into());
                    }
                    windows[..values.len()].copy_from_slice(values);
                }
                _ => {}
            }
        }
        if let Some(heat) = &packet.heat {
            for row in 0..ROWS {
                panel.heat[row * STRIDE..row * STRIDE + WIDTH]
                    .copy_from_slice(&heat[row * WIDTH..(row + 1) * WIDTH]);
            }
            panel.heat_available = true;
        }
        self.panels[region] = panel;
        self.windows[region] = windows;
        self.packets += 1;
        let ready = self.panels.iter().all(|p| p.enabled && p.heat_available)
            && self.panels[0].cycle == self.panels[1].cycle;
        if !ready {
            return Ok(None);
        }
        let mut destination = self.panels[1].clone();
        for row in 0..ROWS {
            let start = row * STRIDE;
            destination.heat[ROWS * STRIDE + start..ROWS * STRIDE + start + WIDTH]
                .copy_from_slice(&self.panels[0].heat[start..start + WIDTH]);
        }
        for p in &self.panels {
            if p.noise_present {
                for i in 0..destination.noise_count {
                    destination.noise[i] = destination.noise[i].max(p.noise[i]);
                }
            }
            if p.status_present {
                for i in 0..2 {
                    destination.status[i] |= p.status[i];
                }
            }
        }
        let mut heat = destination.heat.clone();
        heat.resize((ROWS * 2 + 1) * STRIDE, 0);
        let input = Input {
            region: 1,
            sequence: destination.cycle,
            heat,
            noise: destination.noise[..destination.noise_count].to_vec(),
            rows: self.windows[1],
        };
        self.panels[1] = destination;
        self.pairs += 1;
        Ok(Some(input))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn packet(region: u8, cycle: u16, value: u8) -> Packet {
        Packet {
            region,
            scan_time: 0,
            heat: Some(Box::new([value; 630])),
            auxiliary: vec![Auxiliary::Header(0, cycle, 0)],
            skipped: vec![],
        }
    }
    #[test]
    fn only_matching_cycles_join_and_cycle_zero_is_valid() {
        let mut s = Stream::default();
        assert!(s.push(&packet(0, 0, 10)).unwrap().is_none());
        let i = s.push(&packet(1, 0, 20)).unwrap().unwrap();
        assert_eq!(i.heat[0], 20);
        assert_eq!(i.heat[21 * 288], 10);
        assert_eq!(i.heat.len(), 43 * 288);
        assert!(s.push(&packet(0, 1, 30)).unwrap().is_none());
        assert!(s.push(&packet(1, 2, 40)).unwrap().is_none());
        assert!(s.push(&packet(0, 2, 50)).unwrap().is_some());
    }
    #[test]
    fn invalid_update_does_not_change_retained_state() {
        let mut s = Stream::default();
        let mut p = packet(0, 1, 1);
        p.auxiliary.push(Auxiliary::Scan(0, vec![0; 11]));
        assert!(s.push(&p).is_err());
        assert_eq!(s.packets, 0);
        assert!(!s.panels[0].enabled);
    }
}
