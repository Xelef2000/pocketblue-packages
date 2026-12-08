//! Bounded reads of initialized private calibration data. Addresses are lookup
//! tokens inside owned byte arrays; they are never native pointers or executable.
use std::collections::BTreeSet;
pub struct Region {
    pub address: u64,
    pub bytes: Vec<u8>,
}
pub struct Memory {
    regions: Vec<Region>,
}
impl Memory {
    pub fn new(mut regions: Vec<Region>) -> Result<Self, String> {
        if regions.len() > 256 {
            return Err("too many calibration regions".into());
        }
        regions.sort_by_key(|r| r.address);
        let mut end = 0;
        let mut total = 0usize;
        for (i, r) in regions.iter().enumerate() {
            let next = r
                .address
                .checked_add(r.bytes.len() as u64)
                .ok_or("calibration address overflow")?;
            if i != 0 && r.address < end {
                return Err("overlapping calibration regions".into());
            }
            total = total
                .checked_add(r.bytes.len())
                .ok_or("calibration size overflow")?;
            if total > 256 * 1024 * 1024 {
                return Err("calibration data exceeds bound".into());
            }
            end = next;
        }
        Ok(Self { regions })
    }
    pub fn read(&self, address: u64, size: usize) -> Result<&[u8], String> {
        let i = self.regions.partition_point(|r| r.address <= address);
        let r = i
            .checked_sub(1)
            .and_then(|i| self.regions.get(i))
            .ok_or("calibration address outside regions")?;
        let offset =
            usize::try_from(address - r.address).map_err(|_| "calibration offset overflow")?;
        let end = offset
            .checked_add(size)
            .ok_or("calibration read overflow")?;
        r.bytes
            .get(offset..end)
            .ok_or_else(|| "calibration read outside region".into())
    }
}
pub struct Overlay<'a> {
    pub address: u64,
    pub bytes: &'a [u8],
}
pub struct View<'a> {
    pub memory: &'a Memory,
    pub overlays: Vec<Overlay<'a>>,
}
impl View<'_> {
    pub fn read_into(&self, address: u64, out: &mut [u8]) -> Result<(), String> {
        let end = address
            .checked_add(out.len() as u64)
            .ok_or("calibration view address overflow")?;
        let mut covered = None;
        for (index, o) in self.overlays.iter().enumerate().rev() {
            let top = o
                .address
                .checked_add(o.bytes.len() as u64)
                .ok_or("overlay address overflow")?;
            if o.address <= address && end <= top {
                out.copy_from_slice(
                    &o.bytes[(address - o.address) as usize..(end - o.address) as usize],
                );
                covered = Some(index);
                break;
            }
        }
        if covered.is_none() {
            out.copy_from_slice(self.memory.read(address, out.len())?);
        }
        for o in self.overlays.iter().skip(covered.map_or(0, |i| i + 1)) {
            let top = o
                .address
                .checked_add(o.bytes.len() as u64)
                .ok_or("overlay address overflow")?;
            let lo = address.max(o.address);
            let hi = end.min(top);
            if lo < hi {
                out[(lo - address) as usize..(hi - address) as usize].copy_from_slice(
                    &o.bytes[(lo - o.address) as usize..(hi - o.address) as usize],
                );
            }
        }
        Ok(())
    }
    pub fn array<const N: usize>(&self, address: u64) -> Result<[u8; N], String> {
        let mut out = [0; N];
        self.read_into(address, &mut out)?;
        Ok(out)
    }
    pub fn bytes(&self, address: u64, size: usize) -> Result<Vec<u8>, String> {
        if size > 1024 * 1024 {
            return Err("calibration field exceeds bound".into());
        }
        let mut out = vec![0; size];
        self.read_into(address, &mut out)?;
        Ok(out)
    }
    pub fn byte(&self, address: u64) -> Result<u8, String> {
        Ok(self.array::<1>(address)?[0])
    }
    pub fn u16(&self, address: u64) -> Result<u16, String> {
        Ok(u16::from_le_bytes(self.array(address)?))
    }
    pub fn u32(&self, address: u64) -> Result<u32, String> {
        Ok(u32::from_le_bytes(self.array(address)?))
    }
    pub fn u64(&self, address: u64) -> Result<u64, String> {
        Ok(u64::from_le_bytes(self.array(address)?))
    }
    pub fn f32(&self, address: u64) -> Result<f32, String> {
        Ok(f32::from_bits(self.u32(address)?))
    }
    pub fn f64(&self, address: u64) -> Result<f64, String> {
        Ok(f64::from_bits(self.u64(address)?))
    }
    /// Search the bounded initialized model map. Key storage begins at node+32.
    pub fn model_node(
        &self,
        mut node: u64,
        key: i32,
        byte_key: bool,
    ) -> Result<Option<u64>, String> {
        let mut seen = BTreeSet::new();
        while node != 0 {
            if seen.len() >= 1024 || !seen.insert(node) {
                return Err("invalid calibration model tree".into());
            }
            let at = node.checked_add(32).ok_or("model node address overflow")?;
            let value = if byte_key {
                i32::from(self.byte(at)?)
            } else {
                self.u32(at)? as i32
            };
            if key == value {
                return Ok(Some(node));
            }
            node = self.u64(
                node.checked_add(if key < value { 0 } else { 8 })
                    .ok_or("model link address overflow")?,
            )?;
        }
        Ok(None)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejects_overlapping_regions_and_overflow() {
        assert!(Memory::new(vec![
            Region {
                address: 4,
                bytes: vec![0; 8]
            },
            Region {
                address: 8,
                bytes: vec![0; 4]
            }
        ])
        .is_err());
        assert!(Memory::new(vec![Region {
            address: u64::MAX,
            bytes: vec![0; 2]
        }])
        .is_err());
        let m = Memory::new(vec![Region {
            address: 10,
            bytes: vec![1, 2, 3, 4],
        }])
        .unwrap();
        assert!(m.read(9, 1).is_err());
        assert!(m.read(12, 3).is_err());
        assert!(m.read(11, usize::MAX).is_err());
    }
    #[test]
    fn prospective_overlay_preserves_backing_and_float_words() {
        let m = Memory::new(vec![Region {
            address: 16,
            bytes: vec![1, 2, 3, 4, 5, 6, 7, 8],
        }])
        .unwrap();
        let v = View {
            memory: &m,
            overlays: vec![
                Overlay {
                    address: 18,
                    bytes: &[9, 10],
                },
                Overlay {
                    address: 19,
                    bytes: &[11],
                },
            ],
        };
        assert_eq!(v.array::<4>(17).unwrap(), [2, 9, 11, 5]);
        assert_eq!(v.array::<2>(18).unwrap(), [9, 11]);
        assert_eq!(m.read(16, 4).unwrap(), [1, 2, 3, 4]);
        let word = 0xffc01234u32.to_le_bytes();
        let v = View {
            memory: &m,
            overlays: vec![Overlay {
                address: 100,
                bytes: &word,
            }],
        };
        assert_eq!(v.f32(100).unwrap().to_bits(), 0xffc01234);
        assert!(v.array::<8>(100).is_err());
    }
}
