//! Persistent paired heat-to-detector-report pipeline; no Linux event injection.
use crate::{
    assignment, classifier,
    detection::{self, EncodedBlob, Otfc, Record, Store},
    features, palm, pen_rejection, postpolicy, reports, segmentation, tap, transition,
};
use std::cell::{Cell, RefCell};
pub struct PostProfile {
    pub pen: pen_rejection::Profile,
    pub grip: postpolicy::Grip,
    pub reports: reports::Profile,
    pub suspension: Vec<u8>,
    pub proximity_radii: [f32; 3],
    pub proximity_age: u16,
    pub padding_ratio: f32,
    pub padding_baselines: [f32; 2],
    pub virtual_baseline: f32,
    pub close_limits: [f32; 2],
    pub palm_mode: u8,
}
pub struct Profile {
    pub segmentation: segmentation::Profile,
    pub features: features::Profile,
    pub classifier: classifier::Profile,
    pub matching: assignment::Profile,
    pub classification: transition::Policy,
    pub tap: tap::Profile,
    pub palm: palm::Profile,
    pub post: PostProfile,
    pub high_noise_threshold: u16,
    pub pending_limit: u16,
    pub pending_gate: u16,
    pub pending_reset: u8,
    pub bias: f32,
    pub virtual_region: Option<[f32; 5]>,
}
pub struct Detector {
    pub profile: Profile,
    pub otfc: Otfc,
    pub store: Store,
    pub palm: palm::Palm,
    pub pending: palm::Pending,
    pub tap: tap::Context,
    pub pen: pen_rejection::State,
    pub post: palm::Postprocess,
    pub previous_sequence: u16,
    pub blob_count: usize,
    pub reports: reports::Reports,
    pub frames: u64,
}
pub struct Frame<'a> {
    pub heat: &'a [u8],
    pub sequence: u16,
    pub noise: &'a [u16],
    pub pen_source: u8,
    pub source: u8,
    pub pen: &'a mut pen_rejection::Frame,
    pub pen_position: Option<[f32; 2]>,
    pub rows: &'a [u8; 256],
    pub orientation_count: usize,
    pub frame_mode: u8,
}
pub struct Output {
    pub blobs: Vec<EncodedBlob>,
    pub features: features::Batch,
    pub classification: classifier::Classification,
    pub labels: Vec<u8>,
    pub pairs: Vec<(usize, usize)>,
}
fn lookup(
    palm: &palm::Palm,
    mode: u8,
    present: u8,
    gate: u8,
    t: &Record,
    error: &Cell<Option<&'static str>>,
) -> bool {
    if !palm.profile.enabled || (mode == 1 && present == 0) || gate != 0 {
        return false;
    }
    let offset = 0x60 + t[0x259] as usize * 0x30;
    let values = match palm.lookup([detection::float(t, offset), detection::float(t, offset + 4)]) {
        Ok(v) => v,
        Err(e) => {
            error.set(Some(e));
            return false;
        }
    };
    values[0] != 0 && (mode == 0 || values[1] != 0)
}
impl Detector {
    pub fn new(profile: Profile, otfc: Otfc) -> Result<Self, &'static str> {
        let palm = palm::Palm::new(profile.palm.clone())?;
        Ok(Self {
            profile,
            otfc,
            store: Store::default(),
            palm,
            pending: palm::Pending::default(),
            tap: tap::Context::default(),
            pen: pen_rejection::State::default(),
            post: palm::Postprocess::default(),
            previous_sequence: 0,
            blob_count: 0,
            reports: reports::Reports::default(),
            frames: 0,
        })
    }
    pub fn push(&mut self, frame: Frame<'_>) -> Result<Output, &'static str> {
        let p = &mut self.profile;
        let lookup_error = Cell::new(None);
        let [width, height] = p.post.reports.dimensions;
        let (maximum, high) = palm::prepare(
            &mut self.store,
            &mut self.palm,
            &mut self.otfc,
            &mut self.pending,
            frame.sequence,
            frame.noise,
            frame.pen_source,
            frame.source,
            &palm::Preparation {
                pending_limit: p.pending_limit,
                pending_gate: p.pending_gate,
                high_noise_threshold: p.high_noise_threshold,
            },
        );
        let segmented =
            segmentation::segment(frame.heat, width, height, maximum as u32, &p.segmentation)?;
        if segmented.status != 0 {
            return Err("Segmentation requires irregular-event routing");
        }
        let features = features::extract(
            &segmented,
            frame.heat,
            [width, height],
            &p.segmentation,
            &p.features,
            self.palm.active,
            frame.pen_position,
        )?;
        p.segmentation.vectors = features.vectors;
        if features.status != 0 {
            return Err("Feature extraction requires irregular-event routing");
        }
        let classification = classifier::classify(
            &features,
            &p.segmentation.signals,
            &p.classifier,
            height,
            &classifier::Context {
                high_noise: high,
                palm_active: self.palm.active,
                bias: p.bias,
                virtual_region: p.virtual_region,
            },
        )?;
        let mut blobs = Vec::with_capacity(48);
        for (i, feature) in features.blobs.iter().enumerate() {
            let scores = classification
                .blobs
                .iter()
                .find(|b| b.index == i)
                .map(|b| b.scores)
                .unwrap_or([0.; 4]);
            blobs.push(detection::encode(feature, scores)?);
        }
        blobs.resize(48, [0; 176]);
        let previous_count = self.blob_count;
        self.blob_count = features.active_count as usize;
        let gap = palm::sequence_gap(self.previous_sequence, frame.sequence);
        if gap > 5 {
            for i in 0..48 {
                self.store.set_status(i, 0);
            }
        }
        if p.pending_reset == 1 && gap >= p.pending_limit {
            self.pending.counter = 0;
            self.otfc.aggregate = [255, 0, 255, 0];
        }
        self.previous_sequence = frame.sequence;
        assignment::apply(
            &mut self.store,
            &blobs,
            &p.matching,
            previous_count,
            frame.pen.present,
            &mut self.otfc,
        )?;
        tap::unmatched(
            &mut self.store,
            &p.tap,
            &mut self.tap,
            &tap::Frame {
                posture: self.palm.active,
                frame_flag: frame.pen.present,
                detection_count: self.blob_count,
                virtual_region: p.virtual_region,
            },
            &p.segmentation.signals,
            |t, gate| {
                lookup(
                    &self.palm,
                    p.post.palm_mode,
                    frame.pen.present,
                    gate,
                    t,
                    &lookup_error,
                )
            },
        )?;
        if let Some(e) = lookup_error.get() {
            return Err(e);
        }
        let mut write_error = None;
        {
            let posture = self.palm.active;
            let palm = RefCell::new(&mut self.palm);
            let gate = self.tap.palm_gate;
            transition::classify(
                &mut self.store,
                &blobs,
                &p.classification,
                &p.segmentation.signals,
                &transition::Context {
                    posture,
                    high_noise: high,
                    frame_flag: frame.pen.present,
                    frame_position: frame.pen.position,
                    detection_count: self.blob_count,
                    virtual_region: p.virtual_region,
                },
                |t| {
                    lookup(
                        &palm.borrow(),
                        p.post.palm_mode,
                        frame.pen.present,
                        gate,
                        t,
                        &lookup_error,
                    )
                },
                |b, flag| {
                    if !palm.borrow().profile.enabled {
                        return;
                    }
                    let bounds =
                        std::array::from_fn(|i| detection::u16at(b, 0x30 + i * 2) as usize);
                    if let Err(e) = palm.borrow_mut().write(
                        bounds,
                        &segmented.labels,
                        &features.roots,
                        b[0x41],
                        flag,
                        true,
                    ) {
                        write_error = Some(e);
                    }
                },
            )?;
        }
        if let Some(e) = write_error {
            return Err(e);
        }
        if let Some(e) = lookup_error.get() {
            return Err(e);
        }
        let counts = self.post.run(&mut self.store, &mut self.palm);
        self.reports.data[0] = 0;
        pen_rejection::reject(&mut self.store, &p.post.pen, &mut self.pen, frame.pen);
        let lookup = |t: &Record| {
            lookup(
                &self.palm,
                p.post.palm_mode,
                frame.pen.present,
                self.tap.palm_gate,
                t,
                &lookup_error,
            )
        };
        postpolicy::proximity(
            &mut self.store,
            &blobs,
            &postpolicy::Proximity {
                radii: p.post.proximity_radii,
                age_limit: p.post.proximity_age,
                source: frame.source,
                orientation_count: frame.orientation_count,
                frame_mode: frame.frame_mode,
                labels: &segmented.labels,
                parents: &features.roots,
                palm_count: counts[0],
                proximity_count: counts[1],
            },
            lookup,
        )?;
        postpolicy::grip(&mut self.store, self.blob_count, &p.post.grip);
        postpolicy::terminal(&mut self.store);
        postpolicy::suspend(
            &mut self.store,
            &blobs,
            &p.post.suspension,
            self.palm.active,
            frame.pen.position,
            frame.pen.present,
            lookup,
        )?;
        let selected = usize::from(high == 1);
        let mut labels = segmented.labels;
        postpolicy::pad(
            &mut self.store,
            &blobs,
            &mut labels,
            &postpolicy::Padding {
                heat: frame.heat,
                parents: &features.roots,
                signals: &p.post.reports.signals,
                dimensions: [width, height],
                ratio: p.post.padding_ratio,
                baseline: p.post.padding_baselines[selected],
                virtual_baseline: p.post.virtual_baseline,
                high_noise: high,
                virtual_region: p.virtual_region,
            },
        )?;
        reports::assemble(
            &mut self.store,
            &blobs,
            &mut self.reports,
            &p.post.reports,
            &reports::Frame {
                heat: frame.heat,
                labels: &labels,
                parents: &features.roots,
                rows: frame.rows,
                noise: maximum,
                source: self.blob_count,
                posture: self.palm.active,
                virtual_region: p.virtual_region,
            },
            lookup,
        )?;
        if let Some(e) = lookup_error.get() {
            return Err(e);
        }
        let pairs = self
            .reports
            .group(&mut self.store, p.post.close_limits[selected])?;
        self.frames += 1;
        Ok(Output {
            blobs,
            features,
            classification,
            labels,
            pairs,
        })
    }
}
