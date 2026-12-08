//! Owned, bounded touch input. No vendor runtime, device writes or event injection.
#![forbid(unsafe_code)]
pub mod packet;

pub mod pair;

pub mod segmentation;

pub mod metadata;

pub mod features;

pub mod classifier;

pub mod detection;

pub mod assignment;

pub mod palm;

pub mod transition;

pub mod tap;

pub mod reports;

pub mod postpolicy;

pub mod pen_rejection;

pub mod detector;

pub mod tracker_store;

pub mod tracker_motion;

pub mod tracker_filters;

pub mod tracker_update;

pub mod tracker_coordinates;

pub mod tracker_post;

pub mod tracker_matching;

pub mod tracker;

pub mod firmware;

pub mod pipeline;

pub mod framing;

pub mod linux_touch;

pub mod independent;

pub mod pen_gate;
