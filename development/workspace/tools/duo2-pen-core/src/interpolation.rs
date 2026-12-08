//! Pressure interpolation and exit disposition over caller-owned report slots.
use crate::Result;
#[derive(Clone, Copy, Debug)]
pub struct Report {
    pub pressure: u16,
    pub flags: u8,
    pub category: u32,
    pub xy: [i32; 2],
    pub window: u32,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct State {
    pub current: u16,
    pub target: u16,
    pub step: i16,
    pub awaiting: u8,
    pub recovery: u8,
}
fn check(reports: &[Report], history: &[usize]) -> Result<()> {
    if reports.len() > 4096 || history.len() > 4096 || history.iter().any(|i| *i >= reports.len()) {
        return Err("invalid bounded pressure report slots".into());
    }
    Ok(())
}
pub fn border(xy: [i32; 2], bounds: [i32; 4], margin: i32) -> u8 {
    let [x, y] = xy;
    let [left, right, top, bottom] = bounds;
    let a = if x < left.wrapping_add(margin) {
        1
    } else if right.wrapping_sub(x) < margin {
        4
    } else {
        0
    };
    a | if y < top.wrapping_add(margin) {
        2
    } else if bottom.wrapping_sub(y) < margin {
        8
    } else {
        0
    }
}
impl State {
    pub fn sample(&mut self, r: &mut Report, threshold: u16, force: bool) {
        if r.flags & 2 != 0 {
            if !force
                && i32::from(self.target.wrapping_sub(r.pressure) as i16) > i32::from(threshold)
            {
                self.recovery = 1;
                r.flags &= 253;
                self.current = r.pressure;
                return;
            }
            self.current = self.target;
            self.target = r.pressure;
            self.step =
                ((i32::from(self.target as i16) - i32::from(self.current as i16)) >> 2) as i16;
        } else {
            if self.step < 0 && self.current > self.target
                || self.step > 0 && self.current < self.target
            {
                self.current = self.current.wrapping_add(self.step as u16);
            }
            r.flags |= 2;
        }
        r.pressure = self.current;
    }
    pub fn update(
        &mut self,
        reports: &mut [Report],
        current: usize,
        history: &[usize],
        prior_category: u32,
        missing_count: u8,
        threshold: u16,
    ) -> Result<()> {
        check(reports, history)?;
        if current >= reports.len() {
            return Err("current report outside slots".into());
        }
        if prior_category == 1 {
            self.awaiting = u8::from(reports[current].flags & 2 == 0);
            if reports[current].flags & 2 != 0 {
                self.current = reports[current].pressure;
                self.target = self.current;
                self.step = 0;
            }
            return Ok(());
        }
        if self.awaiting != 0 {
            if reports[current].flags & 2 == 0 {
                return Ok(());
            }
            self.target = reports[current].pressure;
            self.current = (u32::from(self.target) * 9 / 10) as u16;
            if missing_count != 0 {
                self.step = ((self.target - self.current) / u16::from(missing_count)) as i16;
                for index in history {
                    let r = &mut reports[*index];
                    if r.flags & 2 != 0 {
                        break;
                    }
                    r.pressure = self.current;
                    r.flags |= 2;
                    self.current = self.current.wrapping_add(self.step as u16);
                }
            }
            self.current = self.target;
            self.step = 0;
            self.awaiting = 0;
            return Ok(());
        }
        if self.recovery != 0 {
            if reports[current].flags & 2 == 0 {
                return Ok(());
            }
            self.recovery = 0;
            for (n, index) in history.iter().enumerate() {
                let r = &mut reports[*index];
                if r.category != 1 && r.flags & 2 == 0 {
                    r.flags |= 2;
                    r.pressure = self.current;
                    for next in &history[n..] {
                        self.sample(&mut reports[*next], threshold, true);
                    }
                    break;
                }
            }
        }
        self.sample(&mut reports[current], threshold, false);
        Ok(())
    }
    pub fn exit(
        &mut self,
        reports: &mut [Report],
        history: &[usize],
        mut missing: u8,
        bounds: [i32; 4],
    ) -> Result<Exit> {
        check(reports, history)?;
        if self.recovery == 0 {
            return Ok(Exit {
                pending: history.to_vec(),
                actions: Vec::new(),
                missing,
            });
        }
        let mut start = 0;
        let mut actions = Vec::new();
        while start < history.len() {
            let r = &reports[history[start]];
            if r.category != 1 && r.flags & 2 == 0 {
                break;
            }
            actions.push((false, history[start]));
            missing = missing.wrapping_sub(1);
            start += 1;
        }
        let mut pending = history[start..].to_vec();
        if let Some(first) = pending.first().map(|i| reports[*i]) {
            if first.flags & 1 != 0 && border(first.xy, bounds, 1000) == 0 {
                let (mut count, mut trailing) = (0_u16, 0_u16);
                for index in &pending {
                    match reports[*index].window {
                        1 => {
                            count = count.wrapping_add(trailing).wrapping_add(1);
                            trailing = 0;
                        }
                        2 => trailing = trailing.wrapping_add(1),
                        _ => break,
                    }
                }
                self.current = self.target.wrapping_sub(self.step as u16);
                if (count as i16) < 2 {
                    self.current /= 2;
                    self.step = 0;
                } else {
                    self.step = ((self.current - self.current / 3) / count) as i16;
                }
                for index in &pending {
                    self.current = self.current.wrapping_sub(self.step as u16);
                    let r = &mut reports[*index];
                    r.pressure = self.current;
                    r.flags |= 2;
                    actions.push((r.flags & 1 != 0, *index));
                }
                pending.clear();
                missing = 0;
            }
        }
        self.recovery = 0;
        Ok(Exit {
            pending,
            actions,
            missing,
        })
    }
}
#[derive(Debug)]
pub struct Exit {
    pub pending: Vec<usize>,
    pub actions: Vec<(bool, usize)>,
    pub missing: u8,
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn recovery_marks_low_sample_without_overwriting_pressure() {
        let mut s = State {
            target: 1000,
            ..State::default()
        };
        let mut r = Report {
            pressure: 10,
            flags: 3,
            category: 2,
            xy: [0, 0],
            window: 1,
        };
        s.sample(&mut r, 100, false);
        assert_eq!((s.recovery, s.current, r.pressure, r.flags), (1, 10, 10, 1));
    }
    #[test]
    fn rejects_invalid_report_reference() {
        let mut s = State::default();
        assert!(s.update(&mut [], 0, &[], 0, 0, 0).is_err());
    }
}
