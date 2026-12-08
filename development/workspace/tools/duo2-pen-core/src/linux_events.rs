//! Allocation-free Linux pen event encoding, separate from the uinput transport.
//! Coordinates are already mapped into the combined 9600 x 7200 Linux surface.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Event {
    pub kind: u16,
    pub code: u16,
    pub value: i32,
}
#[derive(Clone, Copy, Debug)]
pub struct Sample {
    pub proximity: bool,
    pub contact: bool,
    pub eraser: bool,
    pub button: bool,
    pub x: u32,
    pub y: u32,
    pub pressure: u16,
    pub tilt_x: i16,
    pub tilt_y: i16,
    pub timestamp: u16,
}
#[derive(Debug, Default)]
pub struct Events {
    pub items: [Event; 17],
    pub len: usize,
}
impl Events {
    fn push(&mut self, kind: u16, code: u16, value: i32) {
        self.items[self.len] = Event { kind, code, value };
        self.len += 1;
    }
    fn release(&mut self) {
        for code in [330, 320, 321, 331] {
            self.push(1, code, 0);
        }
        self.push(3, 24, 0);
        self.push(0, 0, 0);
    }
    pub fn as_slice(&self) -> &[Event] {
        &self.items[..self.len]
    }
}
#[derive(Default, Debug)]
pub struct Encoder {
    active: bool,
    eraser: bool,
}
impl Encoder {
    pub fn release(&mut self) -> Events {
        let mut out = Events::default();
        out.release();
        self.active = false;
        out
    }
    pub fn update(&mut self, s: &Sample) -> Result<Events, &'static str> {
        if !s.proximity {
            return Ok(self.release());
        }
        if s.x > 9600
            || s.y > 7200
            || !(-9000..=9000).contains(&s.tilt_x)
            || !(-9000..=9000).contains(&s.tilt_y)
        {
            return Err("pen sample outside Linux axis bounds");
        }
        let mut out = Events::default();
        if self.active && self.eraser != s.eraser {
            out.release();
        }
        for (code, value) in [
            (330, s.contact),
            (320, !s.eraser),
            (321, s.eraser),
            (331, s.button),
        ] {
            out.push(1, code, i32::from(value));
        }
        let pressure = if s.contact {
            (u32::from(s.pressure) * 4096 + 32767) / 65535
        } else {
            0
        };
        for (code, value) in [
            (0, s.x as i32),
            (1, s.y as i32),
            (24, pressure as i32),
            (40, i32::from(s.timestamp)),
            (26, i32::from(s.tilt_x)),
            (27, i32::from(s.tilt_y)),
        ] {
            out.push(3, code, value);
        }
        out.push(0, 0, 0);
        self.active = true;
        self.eraser = s.eraser;
        Ok(out)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn sample() -> Sample {
        Sample {
            proximity: true,
            contact: true,
            eraser: false,
            button: true,
            x: 9600,
            y: 7200,
            pressure: 65535,
            tilt_x: -9000,
            tilt_y: 9000,
            timestamp: 65535,
        }
    }
    #[test]
    fn tool_switch_releases_before_new_contact() {
        let mut e = Encoder::default();
        let mut s = sample();
        assert_eq!(e.update(&s).unwrap().len, 11);
        s.eraser = true;
        let events = e.update(&s).unwrap();
        assert_eq!(events.len, 17);
        assert_eq!(
            events.items[5],
            Event {
                kind: 0,
                code: 0,
                value: 0
            }
        );
        assert_eq!(
            events.items[7],
            Event {
                kind: 1,
                code: 320,
                value: 0
            }
        );
        assert_eq!(
            events.items[8],
            Event {
                kind: 1,
                code: 321,
                value: 1
            }
        );
    }
    #[test]
    fn hover_and_disconnect_clear_pressure_and_keys() {
        let mut e = Encoder::default();
        let mut s = sample();
        e.update(&s).unwrap();
        s.contact = false;
        assert_eq!(e.update(&s).unwrap().items[6].value, 0);
        let released = e.release();
        assert!(released.as_slice().iter().all(|x| x.value == 0));
        assert_eq!(e.update(&s).unwrap().len, 11);
    }
    #[test]
    fn invalid_position_does_not_change_tool_state() {
        let mut e = Encoder::default();
        let mut s = sample();
        e.update(&s).unwrap();
        s.eraser = true;
        s.x = 9601;
        assert!(e.update(&s).is_err());
        s.x = 9600;
        assert_eq!(e.update(&s).unwrap().len, 17);
    }
    #[test]
    fn pressure_range_and_saturation_endpoints() {
        let mut e = Encoder::default();
        let mut s = sample();
        for (p, want) in [(0, 0), (32768, 2048), (65535, 4096)] {
            s.pressure = p;
            assert_eq!(e.update(&s).unwrap().items[6].value, want);
        }
    }
}
