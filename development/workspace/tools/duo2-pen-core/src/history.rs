//! Retained ring-signal recovery state; counters count processing calls.
#[derive(Clone, Copy, Debug)]
pub struct RingHistory {
    pub x: f64,
    pub y: f64,
    pub remaining: u32,
    pub recovery: u32,
    pub force: u8,
}
impl Default for RingHistory {
    fn default() -> Self {
        Self {
            x: 3.0,
            y: 3.0,
            remaining: 0,
            recovery: 0,
            force: 0,
        }
    }
}
impl RingHistory {
    pub fn reset(&mut self) {
        *self = Self::default()
    }
    pub fn use_history(&self) -> bool {
        self.remaining != 0
    }
    pub fn force_centroids(&self) -> bool {
        self.force != 0 || self.recovery != 0
    }
    pub fn during_corruption(&self) -> bool {
        self.use_history() || self.force_centroids()
    }
    pub fn valid_history(&self) -> bool {
        self.x != 3.0 && self.y != 3.0
    }
    pub fn start(&mut self) {
        if !self.during_corruption() {
            self.remaining = 40
        }
    }
    pub fn get_history(&mut self) -> [f64; 2] {
        self.remaining = self.remaining.wrapping_sub(1);
        if self.remaining == 0 && !self.force_centroids() {
            self.force = 1;
            self.x = 3.0;
            self.y = 3.0;
        }
        [self.x, self.y]
    }
    pub fn set_history(&mut self, x: f64, y: f64) {
        self.x = x;
        self.y = y;
        self.remaining = 0;
        if self.force != 0 {
            if self.recovery == 0 {
                self.recovery = 10
            }
            self.force = 0;
        } else if self.recovery != 0 {
            self.recovery -= 1;
        }
    }
    pub fn missing_signal(&mut self) {
        if self.recovery != 0 {
            self.force = 1;
            self.recovery = 0;
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn expiry_and_recovery() {
        let mut h = RingHistory::default();
        h.set_history(1.0, 2.0);
        h.start();
        for _ in 0..39 {
            assert_eq!(h.get_history(), [1.0, 2.0]);
        }
        assert_eq!(h.get_history(), [3.0, 3.0]);
        assert_eq!(h.force, 1);
        h.set_history(0.0, 0.0);
        assert_eq!(h.recovery, 10);
        h.missing_signal();
        assert_eq!(h.force, 1);
        assert_eq!(h.recovery, 0);
    }
}
