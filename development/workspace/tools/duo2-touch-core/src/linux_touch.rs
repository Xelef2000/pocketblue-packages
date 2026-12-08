//! Gap-free per-panel mapping and Linux type-B slot lifecycle.
//! Each panel uses its complete local range. Existing udev half-desktop matrices
//! apply the desktop placement exactly once. This module does not open uinput.
use crate::detection::{float, u16at};
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Contact {
    pub id: u16,
    pub panel: usize,
    pub x: i32,
    pub y: i32,
    pub active: bool,
}
#[derive(Clone, Copy)]
pub struct Geometry {
    pub native_width: u32,
    pub native_height: u32,
    pub native_panel_width: u32,
    pub output: [i32; 2],
}
impl Geometry {
    pub fn from_tracker(
        p: &crate::tracker_post::ReportProfile,
        output: [i32; 2],
    ) -> Result<Self, &'static str> {
        if !p.swapped || p.axis != 1 || p.topology != 2 || !p.split_disabled {
            return Err("Unsupported Linux touch topology");
        }
        let g = Self {
            native_width: p.geometry[5],
            native_height: p.geometry[4],
            native_panel_width: p.geometry[3],
            output,
        };
        g.validate()?;
        Ok(g)
    }
    fn validate(&self) -> Result<(), &'static str> {
        if self.native_panel_width == 0
            || self.native_height == 0
            || u64::from(self.native_panel_width) * 2 > u64::from(self.native_width)
            || self.output.iter().any(|&v| v <= 0)
        {
            Err("Invalid Linux touch geometry")
        } else {
            Ok(())
        }
    }
    pub fn contacts(&self, frame: &[u8; 484]) -> Result<Vec<Contact>, &'static str> {
        self.validate()?;
        if frame[0] > 20 {
            return Err("Invalid tracker report count");
        }
        let mut result = Vec::new();
        for i in 0..frame[0] as usize {
            let r = &frame[4 + i * 24..4 + (i + 1) * 24];
            let x = float(r, 0);
            let y = float(r, 4);
            if !x.is_finite()
                || !y.is_finite()
                || x < -1.
                || y < -1.
                || x > self.native_width as f32 + 1.
                || y > self.native_height as f32 + 1.
            {
                return Err("Tracker coordinate outside calibrated surface");
            }
            let x = (x.floor() as i32).max(0) as u32;
            let y = (y.floor() as i32).max(0) as u32;
            let panel = usize::from(x > self.native_width / 2);
            let local = if panel == 0 {
                x.min(self.native_panel_width)
            } else {
                x.saturating_sub(self.native_width - self.native_panel_width)
                    .min(self.native_panel_width)
            };
            let scale = |v: u32, span: u32, target: i32| {
                ((u64::from(v.min(span)) * target as u64 + u64::from(span) / 2) / u64::from(span))
                    as i32
            };
            let id = u16at(r, 16);
            if result.iter().any(|c: &Contact| c.id == id) {
                return Err("Duplicate tracker identity");
            }
            result.push(Contact {
                id,
                panel,
                x: scale(local, self.native_panel_width, self.output[0]),
                y: scale(y, self.native_height, self.output[1]),
                active: r[20] == 0 && r[21] != 1,
            });
        }
        Ok(result)
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Event {
    pub kind: u16,
    pub code: u16,
    pub value: i32,
}
#[derive(Default)]
pub struct Encoder {
    slots: [[Option<u16>; 10]; 2],
    next_id: i32,
}
fn event(out: &mut Vec<Event>, kind: u16, code: u16, value: i32) {
    out.push(Event { kind, code, value });
}
impl Encoder {
    /// A receiver owns one panel. Reject an inconsistent snapshot without
    /// emitting to the other panel; release held slots and request tracker reset.
    pub fn update_independent(
        &mut self,
        contacts: &[Contact],
        receiver: usize,
    ) -> Result<(Vec<Event>, bool), &'static str> {
        if receiver > 1 {
            return Err("Invalid independent receiver");
        }
        let panel = 1 - receiver;
        let rejected = contacts.iter().any(|c| c.panel != panel);
        let mut events = if rejected {
            self.release()
        } else {
            self.update(contacts)?
        };
        Ok((std::mem::take(&mut events[panel]), rejected))
    }
    /// Complete snapshots: absent contacts lift, panel migration releases the old
    /// slot before allocating a new one, and Linux IDs are distinct from firmware IDs.
    pub fn update(&mut self, contacts: &[Contact]) -> Result<[Vec<Event>; 2], &'static str> {
        if contacts.len() > 20
            || contacts.iter().any(|c| c.panel > 1 || c.x < 0 || c.y < 0)
            || contacts
                .iter()
                .enumerate()
                .any(|(i, c)| contacts[..i].iter().any(|p| p.id == c.id))
            || (0..2).any(|p| contacts.iter().filter(|c| c.active && c.panel == p).count() > 10)
        {
            return Err("Invalid Linux contact snapshot");
        }
        let mut out: [Vec<Event>; 2] = std::array::from_fn(|_| Vec::new());
        for (panel, events) in out.iter_mut().enumerate() {
            for (slot, id) in self.slots[panel].iter_mut().enumerate() {
                if id.is_some_and(|id| {
                    !contacts
                        .iter()
                        .any(|c| c.id == id && c.panel == panel && c.active)
                }) {
                    event(events, 3, 0x2f, slot as i32);
                    event(events, 3, 0x39, -1);
                    *id = None;
                }
            }
            for c in contacts.iter().filter(|c| c.panel == panel && c.active) {
                let (existing, slot) =
                    if let Some(i) = self.slots[panel].iter().position(|id| *id == Some(c.id)) {
                        (true, i)
                    } else {
                        (
                            false,
                            self.slots[panel]
                                .iter()
                                .position(Option::is_none)
                                .ok_or("Linux slot capacity")?,
                        )
                    };
                event(events, 3, 0x2f, slot as i32);
                if !existing {
                    self.next_id = if self.next_id >= 65535 {
                        1
                    } else {
                        self.next_id + 1
                    };
                    event(events, 3, 0x39, self.next_id);
                    self.slots[panel][slot] = Some(c.id);
                }
                event(events, 3, 0x35, c.x);
                event(events, 3, 0x36, c.y);
            }
            let primary = contacts.iter().find(|c| c.panel == panel && c.active);
            event(events, 1, 0x14a, i32::from(primary.is_some()));
            if let Some(c) = primary {
                event(events, 3, 0, c.x);
                event(events, 3, 1, c.y);
            }
            event(events, 0, 0, 0);
        }
        Ok(out)
    }
    pub fn release(&mut self) -> [Vec<Event>; 2] {
        self.update(&[]).expect("empty snapshot is always valid")
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use crate::detection::{put16, putf};
    #[test]
    fn independent_escape_releases_only_its_panel_and_can_resume() {
        for receiver in 0..2 {
            let mut encoder = Encoder::default();
            let contact = Contact {
                id: 7,
                panel: 1 - receiver,
                x: 100,
                y: 200,
                active: true,
            };
            assert!(!encoder.update_independent(&[contact], receiver).unwrap().1);
            for active in [true, false] {
                encoder.update_independent(&[contact], receiver).unwrap();
                let escaped = Contact {
                    panel: receiver,
                    active,
                    ..contact
                };
                let (events, rejected) = encoder.update_independent(&[escaped], receiver).unwrap();
                assert!(rejected);
                assert!(events
                    .iter()
                    .any(|e| e.kind == 3 && e.code == 0x39 && e.value == -1));
                assert!(!events
                    .iter()
                    .any(|e| e.kind == 3 && e.code == 0x39 && e.value >= 0));
                assert!(encoder.slots.iter().flatten().all(Option::is_none));
                let (events, rejected) = encoder.update_independent(&[contact], receiver).unwrap();
                assert!(!rejected);
                assert!(events
                    .iter()
                    .any(|e| e.kind == 3 && e.code == 0x39 && e.value > 0));
            }
            assert!(encoder.update_independent(&[contact], 2).is_err());
        }
    }
    fn sample(x: f32, y: f32) -> [u8; 484] {
        let mut r = [0; 484];
        r[0] = 1;
        putf(&mut r, 4, x);
        putf(&mut r, 8, y);
        put16(&mut r, 20, 12);
        r
    }
    #[test]
    fn physical_hinge_never_consumes_display_width() {
        let g = Geometry {
            native_width: 17455,
            native_height: 12019,
            native_panel_width: 8517,
            output: [1343, 1891],
        };
        for (x, panel, want) in [
            (0., 0, 0),
            (8517., 0, 1343),
            (8727., 0, 1343),
            (8728., 1, 0),
            (8938., 1, 0),
            (17455., 1, 1343),
        ] {
            let c = g.contacts(&sample(x, 12019.)).unwrap()[0];
            assert_eq!((c.panel, c.x, c.y), (panel, want, 1891));
        }
        let mut last = [0; 2];
        for x in 0..=17455 {
            let c = g.contacts(&sample(x as f32, 0.)).unwrap()[0];
            assert!(c.x >= last[c.panel]);
            last[c.panel] = c.x;
        }
    }
    #[test]
    fn migration_missing_contact_and_rejection_do_not_stick() {
        let mut e = Encoder::default();
        let c = Contact {
            id: 5,
            panel: 0,
            x: 100,
            y: 200,
            active: true,
        };
        let first = e.update(&[c]).unwrap();
        assert!(first[0].iter().any(|v| v.code == 0x39 && v.value > 0));
        assert!(!e.update(&[c]).unwrap()[0].iter().any(|v| v.code == 0x39));
        let moved = e.update(&[Contact { panel: 1, ..c }]).unwrap();
        assert!(moved[0].contains(&Event {
            kind: 3,
            code: 0x39,
            value: -1
        }));
        assert!(moved[1].iter().any(|v| v.code == 0x39 && v.value > 0));
        assert!(e.update(&[c, c]).is_err());
        assert!(e.release()[1].contains(&Event {
            kind: 3,
            code: 0x39,
            value: -1
        }));
        assert!(!e.release().iter().flatten().any(|v| v.code == 0x39));
    }
}
