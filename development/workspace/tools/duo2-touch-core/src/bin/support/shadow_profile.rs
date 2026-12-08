//! Bounded shadow-only loading of exact, validated research fixtures.
//! Hashes are checked before the fixture parsers run. No arbitrary configuration
//! or captured runtime state is accepted by this transport.
#[path = "detector_profile.rs"]
pub(crate) mod detector;
#[path = "tracker_profile.rs"]
pub(crate) mod tracker;
use duo2_touch_core::{pipeline::Pipeline, tracker::Tracker};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{fs, path::Path};
fn checked(path: &Path, expected: &str) -> Result<Value, Box<dyn std::error::Error>> {
    if fs::metadata(path)?.len() > 4_000_000 {
        return Err("Profile exceeds bound".into());
    }
    let b = fs::read(path)?;
    if format!("{:x}", Sha256::digest(&b)) != expected {
        return Err("Unrecognized shadow profile checksum".into());
    }
    Ok(serde_json::from_slice(&b)?)
}
pub fn load(dir: &Path) -> Result<Pipeline, Box<dyn std::error::Error>> {
    let d = checked(
        &dir.join("portable-detector-profile-20261108-02.json"),
        "b0df6655ee5d8bc8808addfea97c2847d4362b80b2558b0d421755c4ec1fb8e4",
    )?;
    let t = checked(
        &dir.join("rust-tracker-research-profile-20261110-01.json"),
        "d751d76a16a809b0638b203aac26aafdca977f18e08ba69612910dd28229629a",
    )?;
    let detector = detector::load(&d);
    let cfg = tracker::pipeline(&t["profile"]);
    // Build clean tracker state explicitly: retain geometry, never native pointers.
    let mut state = Tracker::default();
    for r in state.store.records.iter_mut() {
        r[0x198..0x19c].copy_from_slice(&2u32.to_le_bytes());
        r[0x1c6..0x1c8].copy_from_slice(&420u16.to_le_bytes());
        r[0x1c8..0x1cc].copy_from_slice(&1u32.to_le_bytes());
    }
    Ok(Pipeline::new(detector, state, cfg))
}
