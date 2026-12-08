//! Verified, owned initialized data for native calibration binding.
//! This does not construct a cold device state from a recorded snapshot.
use crate::{
    calibration_bindings::LIBRARY_SHA256,
    calibration_memory::{Memory, Region},
};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{
    fs::File,
    io::Read,
    path::{Component, Path},
};

pub struct Bundle {
    pub memory: Memory,
    pub manifest: Value,
    pub programs: Value,
}
fn bounded_file(path: &Path, limit: usize) -> Result<Vec<u8>, String> {
    let file = File::open(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let mut bytes = Vec::new();
    file.take(limit as u64 + 1)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    if bytes.len() > limit {
        return Err("calibration file exceeds size bound".into());
    }
    Ok(bytes)
}
fn number(v: &Value) -> Result<u64, String> {
    v.as_u64()
        .ok_or_else(|| "invalid calibration integer".into())
}
fn verified(bytes: &[u8], expected: &Value) -> Result<(), String> {
    let hash = format!("{:x}", Sha256::digest(bytes));
    if expected.as_str() != Some(hash.as_str()) {
        return Err("calibration checksum mismatch".into());
    }
    Ok(())
}
impl Bundle {
    pub fn load(directory: &Path) -> Result<Self, String> {
        let manifest: Value = serde_json::from_slice(&bounded_file(
            &directory.join("manifest.json"),
            8 * 1024 * 1024,
        )?)
        .map_err(|e| e.to_string())?;
        if manifest["format"] != "duo2-private-pen-data-v1"
            || manifest["library_sha256"] != LIBRARY_SHA256
        {
            return Err("unsupported calibration library/layout".into());
        }
        let entries = manifest["regions"]
            .as_array()
            .ok_or("missing calibration regions")?;
        if entries.len() > 256 {
            return Err("too many calibration regions".into());
        }
        let mut total = 0usize;
        let mut regions = Vec::new();
        for entry in entries {
            let size = usize::try_from(number(&entry["size"])?)
                .map_err(|_| "calibration size overflow")?;
            total = total.checked_add(size).ok_or("calibration size overflow")?;
            if total > 256 * 1024 * 1024 {
                return Err("calibration data exceeds bound".into());
            }
            let name = entry["file"].as_str().ok_or("missing region filename")?;
            let mut components = Path::new(name).components();
            if !matches!(components.next(), Some(Component::Normal(_)))
                || components.next().is_some()
            {
                return Err("invalid calibration region filename".into());
            }
            let bytes = bounded_file(&directory.join(name), size)?;
            if bytes.len() != size {
                return Err("calibration region size mismatch".into());
            }
            verified(&bytes, &entry["sha256"])?;
            regions.push(Region {
                address: number(&entry["start"])?,
                bytes,
            });
        }
        let memory = Memory::new(regions)?;
        let bytes = bounded_file(&directory.join("programs.json"), 256 * 1024 * 1024)?;
        verified(&bytes, &manifest["programs_sha256"])?;
        let programs = serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
        Ok(Self {
            memory,
            manifest,
            programs,
        })
    }
    pub fn symbol(&self, name: &str) -> Result<u64, String> {
        number(&self.manifest["symbols"][name])
    }
}
