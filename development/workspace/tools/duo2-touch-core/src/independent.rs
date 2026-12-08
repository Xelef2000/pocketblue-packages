//! Independent Linux receiver adapter for the fixed flat research topology.
//! Each receiver owns a complete detector/tracker. A neutral opposite panel is
//! supplied for that engine only; no other receiver's counters or retained heat
//! are used. Native paired Android replay remains unchanged.
use crate::{
    packet::{Auxiliary, Packet},
    pipeline::Pipeline,
};
pub struct Independent {
    pub engines: [Pipeline; 2],
    pub packets: [u64; 2],
    pub frames: [u64; 2],
}
impl Independent {
    pub fn new(engines: [Pipeline; 2]) -> Result<Self, &'static str> {
        for e in &engines {
            if e.detector.profile.segmentation.signals[180] >= e.detector.profile.segmentation.lower
            {
                return Err("Neutral heat exceeds detection threshold");
            }
        }
        Ok(Self {
            engines,
            packets: [0; 2],
            frames: [0; 2],
        })
    }
    pub fn push(&mut self, packet: &Packet) -> Result<Option<(usize, [u8; 484])>, String> {
        let region = packet.region as usize;
        if region > 1 {
            return Err("Invalid receiver".into());
        }
        self.packets[region] += 1;
        let engine = &mut self.engines[region];
        if packet.heat.is_some() {
            // Invalidate prior pairing before presenting the neutral companion. This
            // prevents a duplicate cycle from prematurely emitting against retained heat.
            for p in &mut engine.metadata.inputs.panels {
                p.enabled = false;
                p.heat_available = false;
            }
            let sequence = packet
                .auxiliary
                .iter()
                .find_map(|a| {
                    if let Auxiliary::Header(_, s, _) = a {
                        Some(*s)
                    } else {
                        None
                    }
                })
                .ok_or("Live heat frame has no cycle header")?;
            let mut companion = packet.clone();
            companion.region = 1 - packet.region;
            companion.heat = Some(Box::new([180; 630]));
            companion
                .auxiliary
                .retain(|a| !matches!(a, Auxiliary::FirmwareBlobs(_)));
            companion.skipped.clear();
            // Both metadata records are current; engine-local cycles retain receiver
            // timing, while each independent engine keeps its own sequence history.
            if engine.push(&companion)?.is_some() {
                return Err("Neutral companion unexpectedly emitted".into());
            }
            if engine.metadata.inputs.panels[companion.region as usize].cycle != sequence {
                return Err("Companion cycle mismatch".into());
            }
        }
        let output = engine.push(packet)?;
        if let Some(frame) = output {
            self.frames[region] += 1;
            Ok(Some((region, frame)))
        } else {
            Ok(None)
        }
    }
}
