//! Conservative live touch suppression, separate from detector/tracker state.
//! Controller pen flags are retained per receiver until explicitly updated,
//! like Metadata::general. Missing status is not evidence that a pen left.
use crate::packet::{Auxiliary, Packet};

#[derive(Default, Debug)]
pub struct PenGate {
    controller: [bool; 2],
    locked: bool,
    reset_pending: bool,
}

impl PenGate {
    pub fn blocked(&self) -> bool {
        self.locked || self.controller.iter().any(|v| *v)
    }

    pub fn set_lock(&mut self, locked: bool) {
        self.locked = locked;
        self.reset_pending |= self.blocked();
    }

    pub fn observe(&mut self, packet: &Packet) -> Result<(), &'static str> {
        let flag = self
            .controller
            .get_mut(usize::from(packet.region))
            .ok_or("Invalid pen-status receiver")?;
        for auxiliary in &packet.auxiliary {
            if let Auxiliary::NoisePen([_, pen]) = auxiliary {
                *flag = *pen != 0;
                self.reset_pending |= *flag;
            }
        }
        Ok(())
    }

    /// Consume the reset only when all suppression sources have cleared.
    pub fn take_reset(&mut self) -> bool {
        if self.blocked() {
            return false;
        }
        std::mem::take(&mut self.reset_pending)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn packet(region: u8, flag: Option<u8>) -> Packet {
        Packet {
            region,
            scan_time: 0,
            heat: None,
            auxiliary: flag
                .map(|p| vec![Auxiliary::NoisePen([0, p])])
                .unwrap_or_default(),
            skipped: vec![],
        }
    }
    #[test]
    fn missing_status_and_idle_reads_do_not_clear_pen() {
        let mut gate = PenGate::default();
        gate.observe(&packet(0, Some(1))).unwrap();
        for _ in 0..10 {
            gate.set_lock(false);
            gate.observe(&packet(0, None)).unwrap();
            gate.observe(&packet(1, Some(0))).unwrap();
            assert!(gate.blocked());
            assert!(!gate.take_reset());
        }
        gate.observe(&packet(0, Some(0))).unwrap();
        assert!(!gate.blocked());
        assert!(gate.take_reset());
        assert!(!gate.take_reset());
    }
    #[test]
    fn lock_and_both_receivers_must_clear_before_reset() {
        let mut gate = PenGate::default();
        gate.set_lock(true);
        gate.observe(&packet(0, Some(1))).unwrap();
        gate.observe(&packet(1, Some(2))).unwrap();
        gate.observe(&packet(0, Some(0))).unwrap();
        gate.set_lock(false);
        assert!(gate.blocked());
        gate.observe(&packet(1, Some(0))).unwrap();
        assert!(gate.take_reset());
        gate.set_lock(true);
        assert!(!gate.take_reset());
        gate.set_lock(false);
        assert!(gate.take_reset());
    }
    #[test]
    fn finger_only_stream_does_not_reset_and_invalid_region_is_rejected() {
        let mut gate = PenGate::default();
        for region in [0, 1] {
            gate.observe(&packet(region, Some(0))).unwrap();
            gate.set_lock(false);
            assert!(!gate.blocked());
            assert!(!gate.take_reset());
        }
        assert!(gate.observe(&packet(2, Some(1))).is_err());
        assert!(!gate.blocked());
    }
}
