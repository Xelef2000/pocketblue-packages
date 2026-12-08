//! Read-only HID input lengths and bounded pen framing. No device configuration.
use crate::Result;
#[derive(Clone, Copy, Default)]
struct Globals {
    size: u32,
    count: u32,
    id: u32,
}
pub fn input_lengths(descriptor: &[u8]) -> Result<[usize; 256]> {
    if descriptor.len() > 65536 {
        return Err("descriptor exceeds bound".into());
    }
    let mut g = Globals::default();
    let mut stack = Vec::new();
    let mut depth = 0_u32;
    let mut bits = [None; 256];
    let mut pos = 0;
    while pos < descriptor.len() {
        let prefix = descriptor[pos];
        pos += 1;
        if prefix == 0xfe {
            return Err("unsupported long HID item".into());
        }
        let n = [0, 1, 2, 4][usize::from(prefix & 3)];
        let field = descriptor.get(pos..pos + n).ok_or("truncated HID item")?;
        let value = field
            .iter()
            .enumerate()
            .fold(0_u32, |v, (i, b)| v | u32::from(*b) << (i * 8));
        pos += n;
        match ((prefix >> 2) & 3, prefix >> 4) {
            (1, 7) => g.size = value,
            (1, 9) => g.count = value,
            (1, 8) => {
                if !(1..=255).contains(&value) {
                    return Err("invalid explicit report ID".into());
                }
                g.id = value;
            }
            (1, 10) => {
                if stack.len() >= 64 {
                    return Err("HID global nesting exceeds bound".into());
                }
                stack.push(g);
            }
            (1, 11) => g = stack.pop().ok_or("HID global stack underflow")?,
            (0, 10) => {
                depth += 1;
                if depth > 64 {
                    return Err("HID collection nesting exceeds bound".into());
                }
            }
            (0, 12) => depth = depth.checked_sub(1).ok_or("HID collection underflow")?,
            (0, 8) => {
                let added = u64::from(g.size) * u64::from(g.count);
                let total = bits[g.id as usize]
                    .unwrap_or(0_u64)
                    .checked_add(added)
                    .ok_or("HID size overflow")?;
                if total > 65535 * 8 {
                    return Err("input report exceeds bound".into());
                }
                bits[g.id as usize] = Some(total);
            }
            (3, _) => return Err("reserved HID item type".into()),
            _ => {}
        }
    }
    if !stack.is_empty() || depth != 0 {
        return Err("unclosed HID stack or collection".into());
    }
    let mut lengths = [0; 256];
    for (id, size) in bits.iter().enumerate() {
        if let Some(bits) = size {
            let bytes = bits.div_ceil(8) as usize + usize::from(id != 0);
            if bytes == 0 {
                return Err("empty input report".into());
            }
            lengths[id] = bytes;
        }
    }
    Ok(lengths)
}
pub fn split<'a>(data: &'a [u8], lengths: &[usize; 256]) -> Result<Vec<(usize, &'a [u8])>> {
    if data.is_empty() || data.len() > 65536 || lengths[0] != 0 {
        return Err("expected bounded numbered report bundle".into());
    }
    let mut out = Vec::new();
    let mut at = 0;
    while at < data.len() {
        let n = lengths[usize::from(data[at])];
        if n == 0 {
            return Err(format!("unknown report ID {}", data[at]));
        }
        let end = at.checked_add(n).ok_or("report length overflow")?;
        out.push((at, data.get(at..end).ok_or("truncated input report")?));
        at = end;
    }
    Ok(out)
}
/// D6 IDs 0x0b/0x3d are shared by pen and extended touch reports. Only route
/// away a completely validated heat-touch packet; malformed or unknown
/// envelopes still reach the strict pen parser and fail closed.
pub fn is_heat_touch(frame: &[u8]) -> bool {
    matches!(frame.first(), Some(0x0b | 0x3d))
        && duo2_touch_core::packet::decode(frame).is_ok_and(|p| p.heat.is_some())
}
pub fn pen_payload(frame: &[u8]) -> Result<&[u8]> {
    if frame.len() < 17 {
        return Err("truncated pen envelope".into());
    }
    let declared =
        u32::from_le_bytes(frame[3..7].try_into().expect("checked envelope")) as usize + 3;
    let size = u32::from_le_bytes(frame[10..14].try_into().expect("checked envelope")) as usize;
    if !(7..=5007).contains(&size)
        || declared > frame.len()
        || declared != 10 + size
        || frame[14..16] != [0, 255]
    {
        return Err("unsupported pen envelope".into());
    }
    Ok(&frame[17..17 + size - 7])
}
pub fn section_headers(payload: &[u8]) -> Result<Vec<(u8, u16)>> {
    let mut at = 0;
    let mut out = Vec::new();
    while at < payload.len() {
        let h = payload.get(at..at + 4).ok_or("truncated section header")?;
        let n = u16::from_le_bytes([h[2], h[3]]);
        let end = at + 4 + usize::from(n);
        if end > payload.len() {
            return Err("section exceeds payload".into());
        }
        out.push((h[0], n));
        if out.len() > 100 {
            return Err("section count exceeds bound".into());
        }
        at = end;
    }
    Ok(out)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn shared_report_ids_route_only_valid_heat_touch() {
        let captured = include_bytes!("../tests/fixtures/shared-id-touch.bin");
        for id in [0x0b, 0x3d] {
            let mut frame = captured.to_vec();
            frame[0] = id;
            assert!(is_heat_touch(&frame));
            // This is the old live failure: report ID alone sent touch to pen.
            assert_eq!(pen_payload(&frame).unwrap_err(), "unsupported pen envelope");
            let declared = u32::from_le_bytes(frame[3..7].try_into().unwrap()) as usize + 3;
            for n in 0..declared {
                assert!(!is_heat_touch(&frame[..n]));
            }
            frame[22] ^= 1; // heat sample count is no longer 630
            assert!(!is_heat_touch(&frame));
        }
        // A valid pen envelope with a cycle header must remain on the pen path.
        let mut pen = vec![0; 29];
        pen[0] = 0x0b;
        pen[3..7].copy_from_slice(&26u32.to_le_bytes());
        pen[10..14].copy_from_slice(&19u32.to_le_bytes());
        pen[14..16].copy_from_slice(&[0, 255]);
        pen[19..21].copy_from_slice(&8u16.to_le_bytes());
        assert!(!is_heat_touch(&pen));
        assert_eq!(pen_payload(&pen).unwrap().len(), 12);
    }
    #[test]
    fn push_pop_and_bundle_bounds() {
        let d = [
            0x85, 1, 0x75, 8, 0x95, 1, 0x81, 2, 0xa4, 0x85, 2, 0x75, 16, 0x95, 2, 0x81, 2, 0xb4,
            0x81, 2,
        ];
        let l = input_lengths(&d).unwrap();
        assert_eq!((l[1], l[2]), (3, 5));
        assert_eq!(split(&[1, 0, 0, 2, 0, 0, 0, 0], &l).unwrap().len(), 2);
        assert!(split(&[1, 0], &l).is_err());
    }
    #[test]
    fn rejects_malformed_descriptor() {
        for d in [
            &[0xfe][..],
            &[0x76, 0xff],
            &[0xb4],
            &[0xc0],
            &[0xa1, 1],
            &[0x85, 0],
            &[0xa4],
        ] {
            assert!(input_lengths(d).is_err());
        }
    }
}
