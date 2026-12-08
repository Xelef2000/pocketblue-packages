//! Read-only HID descriptor framing, shared algorithm with the pen transport.
type Result<T> = std::result::Result<T, String>;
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
