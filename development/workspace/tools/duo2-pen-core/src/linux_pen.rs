//! Mapping the reconstructed combined surface into the existing Linux tablet ABI.
use crate::{linux_events::Sample, snapshot::*};
/// Join native panel extents into Linux's gapless, equally sized tiled outputs.
/// Native coordinates include the non-display hinge; receiver ownership must
/// not select the panel because both receivers can observe a pen near the seam.
pub fn sample_tiled(
    report: &[u8; 32],
    dimensions: [u32; 2],
    panel_width: u32,
) -> Result<Sample, String> {
    let full = dimensions[1];
    if panel_width == 0 || u64::from(panel_width) * 2 > u64::from(full) {
        return Err("invalid tiled pen panel extent".into());
    }
    let mut result = sample(report, dimensions)?;
    let x = u32at(report, 4).min(full);
    let scale = |x: u32| {
        ((u64::from(x) * 4800 + u64::from(panel_width) / 2) / u64::from(panel_width)) as u32
    };
    result.x = if x <= full / 2 {
        scale(x.min(panel_width))
    } else {
        4800 + scale(x.saturating_sub(full - panel_width).min(panel_width))
    };
    Ok(result)
}
/// Report coordinates are already in display orientation. The initializer's
/// physical dimensions are stored in sensor-axis order (height, combined width).
pub fn sample(report: &[u8; 32], dimensions: [u32; 2]) -> Result<Sample, String> {
    if report[0] != 1 || dimensions.contains(&0) {
        return Err("invalid native pen report geometry".into());
    }
    let flags = report[1];
    let proximity = flags & 1 != 0;
    let x = u32at(report, 4);
    let y = u32at(report, 8);
    if proximity && (x > dimensions[1].saturating_add(1) || y > dimensions[0].saturating_add(1)) {
        return Err("native pen coordinates outside calibrated surface".into());
    }
    let scale = |value: u32, span: u32, target: u32| {
        ((u64::from(value.min(span)) * u64::from(target) + u64::from(span) / 2) / u64::from(span))
            as u32
    };
    Ok(Sample {
        proximity,
        contact: flags & 0x12 != 0,
        eraser: flags & 8 != 0,
        button: flags & 4 != 0,
        x: scale(x, dimensions[1], 9600),
        y: scale(y, dimensions[0], 7200),
        pressure: u16at(report, 12),
        tilt_x: u16at(report, 14) as i16,
        tilt_y: u16at(report, 16) as i16,
        timestamp: u16at(report, 18),
    })
}
/// Same one-pen receiver ownership policy used by the existing D6 worker.
#[derive(Default)]
pub struct Owner {
    owner: Option<usize>,
    challenger: Option<usize>,
    challenge_ms: i64,
    last_good: [i64; 2],
    quality: [f64; 2],
}
#[derive(Debug, PartialEq, Eq)]
pub struct Decision {
    pub release: bool,
    pub emit: bool,
}
impl Owner {
    pub fn clear(&mut self) {
        self.owner = None;
        self.challenger = None;
    }
    pub fn update(
        &mut self,
        panel: usize,
        proximity: bool,
        strength: f64,
        now: i64,
    ) -> Result<Decision, String> {
        if panel > 1 || !strength.is_finite() || strength < 0. {
            return Err("invalid receiver ownership input".into());
        }
        let quiet = Decision {
            release: false,
            emit: false,
        };
        if !proximity {
            if self.challenger == Some(panel) {
                self.challenger = None;
            }
            if self.owner != Some(panel) {
                return Ok(quiet);
            }
            self.clear();
            return Ok(Decision {
                release: true,
                emit: false,
            });
        }
        self.last_good[panel] = now;
        self.quality[panel] = strength;
        if self.owner == Some(panel) {
            return Ok(Decision {
                release: false,
                emit: true,
            });
        }
        let Some(owner) = self.owner else {
            self.owner = Some(panel);
            self.challenger = None;
            return Ok(Decision {
                release: false,
                emit: true,
            });
        };
        let expired = now < self.last_good[owner] || now.saturating_sub(self.last_good[owner]) > 50;
        if !expired {
            if strength <= 4. * self.quality[owner] {
                self.challenger = None;
                return Ok(quiet);
            }
            if self.challenger != Some(panel)
                || now <= self.challenge_ms
                || now.saturating_sub(self.challenge_ms) > 30
            {
                self.challenger = Some(panel);
                self.challenge_ms = now;
                return Ok(quiet);
            }
        }
        self.owner = Some(panel);
        self.challenger = None;
        Ok(Decision {
            release: true,
            emit: true,
        })
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tiled_mapping_joins_inner_edges_and_preserves_outer_edges() {
        let mut report = [0; 32];
        report[0] = 1;
        report[1] = 1;
        put32(&mut report, 8, 6000);
        for (x, expected) in [
            (0, 0),
            (8517, 4800),
            (8518, 4800),
            (8727, 4800),
            (8937, 4800),
            (8938, 4800),
            (17455, 9600),
        ] {
            put32(&mut report, 4, x);
            let mapped = sample_tiled(&report, [12019, 17455], 8517).unwrap();
            assert_eq!(mapped.x, expected);
            assert_eq!(mapped.y, sample(&report, [12019, 17455]).unwrap().y);
        }
        assert!(sample_tiled(&report, [12019, 17455], 0).is_err());
        assert!(sample_tiled(&report, [12019, 17455], 9000).is_err());
    }
    #[test]
    fn tiled_mapping_is_monotonic_and_mirror_symmetric() {
        let mut report = [0; 32];
        report[0] = 1;
        report[1] = 1;
        let mut previous = 0;
        for x in 0..=17455 {
            put32(&mut report, 4, x);
            let value = sample_tiled(&report, [12019, 17455], 8517).unwrap().x;
            assert!(value >= previous);
            previous = value;
            put32(&mut report, 4, 17455 - x);
            let mirror = sample_tiled(&report, [12019, 17455], 8517).unwrap().x;
            assert!((i64::from(value + mirror) - 9600).abs() <= 1);
        }
    }
    #[test]
    fn handoff_requires_distinct_samples_and_inactive_lift_is_ignored() {
        let mut o = Owner::default();
        assert!(o.update(0, true, 10., 100).unwrap().emit);
        assert_eq!(
            o.update(1, false, 0., 101).unwrap(),
            Decision {
                release: false,
                emit: false
            }
        );
        assert!(!o.update(1, true, 50., 102).unwrap().emit);
        assert!(!o.update(1, true, 50., 102).unwrap().emit);
        assert_eq!(
            o.update(1, true, 50., 103).unwrap(),
            Decision {
                release: true,
                emit: true
            }
        );
        assert!(!o.update(0, false, 0., 104).unwrap().release);
        assert!(o.update(1, false, 0., 105).unwrap().release);
    }
    #[test]
    fn expired_owner_and_clock_rollback_release_before_takeover() {
        let mut o = Owner::default();
        o.update(0, true, 100., 100).unwrap();
        assert_eq!(
            o.update(1, true, 1., 151).unwrap(),
            Decision {
                release: true,
                emit: true
            }
        );
        assert_eq!(
            o.update(0, true, 1., 10).unwrap(),
            Decision {
                release: true,
                emit: true
            }
        );
    }
    #[test]
    fn surface_corners_and_eraser_flags() {
        let mut r = [0; 32];
        r[0] = 1;
        r[1] = 25;
        put32(&mut r, 4, 17455);
        put32(&mut r, 8, 12019);
        put16(&mut r, 12, 65535);
        put16(&mut r, 14, (-9000i16) as u16);
        let s = sample(&r, [12019, 17455]).unwrap();
        assert_eq!((s.x, s.y, s.pressure), (9600, 7200, 65535));
        assert!(s.proximity && s.contact && s.eraser && !s.button);
        assert_eq!(s.tilt_x, -9000);
        put32(&mut r, 4, u32::MAX);
        assert!(sample(&r, [12019, 17455]).is_err());
    }
}
