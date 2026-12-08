//! D6 touch envelope and auxiliary decoding. Float fields retain their raw bits.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Blob {
    pub xy_bits: [u32; 2],
    pub bounds: [u8; 4],
    pub classification: u8,
    pub noise: u8,
    pub flags: u8,
    pub border_flags: u8,
    pub age: u16,
    pub area: u8,
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Auxiliary {
    Header(u8, u16, u32),
    Irregular(u8, u32),
    Gain([u8; 3]),
    NoisePen([u8; 2]),
    Scan(u32, Vec<u8>),
    Empty,
    Telemetry(Vec<u8>),
    Topology([u8; 8]),
    FrequencyNoise(u8, Vec<u16>),
    FirmwareBlobs(Vec<Blob>),
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Packet {
    pub region: u8,
    pub scan_time: u16,
    pub heat: Option<Box<[u8; 630]>>,
    pub auxiliary: Vec<Auxiliary>,
    pub skipped: Vec<u8>,
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error {
    pub message: &'static str,
    pub offset: Option<usize>,
    pub code: Option<u32>,
}
impl From<&'static str> for Error {
    fn from(message: &'static str) -> Self {
        Self {
            message,
            offset: None,
            code: None,
        }
    }
}
type Result<T> = std::result::Result<T, Error>;
fn bytes<const N: usize>(b: &[u8], at: usize) -> Result<[u8; N]> {
    b.get(at..at.checked_add(N).ok_or("offset overflow")?)
        .ok_or_else(|| Error::from("truncated field"))?
        .try_into()
        .map_err(|_| "invalid field".into())
}
fn u16at(b: &[u8], at: usize) -> Result<u16> {
    Ok(u16::from_le_bytes(bytes(b, at)?))
}
fn u32at(b: &[u8], at: usize) -> Result<u32> {
    Ok(u32::from_le_bytes(bytes(b, at)?))
}
fn byte(b: &[u8], at: usize) -> Result<u8> {
    Ok(bytes::<1>(b, at)?[0])
}
fn coded(message: &'static str, code: u32) -> Error {
    Error {
        message,
        offset: None,
        code: Some(code),
    }
}
fn record(b: &[u8]) -> Result<Auxiliary> {
    let kind = byte(b, 0)?;
    let length = u16at(b, 2)?;
    if let Some(expected) = match kind {
        0 | 2 => Some(8),
        6 | 7 => Some(4),
        _ => None,
    } {
        if length != expected {
            return Err(coded(
                "invalid auxiliary size",
                if kind == 0 { 0x80000029 } else { 0x80000030 },
            ));
        }
    }
    Ok(match kind {
        0 => Auxiliary::Header(byte(b, 5)?, u16at(b, 6)?, u32at(b, 8)?),
        2 => Auxiliary::Irregular(byte(b, 4)?, u32at(b, 8)?),
        6 => {
            bytes::<4>(b, 4)?;
            Auxiliary::Gain(bytes(b, 4)?)
        }
        7 => {
            bytes::<4>(b, 4)?;
            Auxiliary::NoisePen(bytes(b, 4)?)
        }
        50 => {
            let count = usize::from(byte(b, 8)?);
            if count > 10 {
                return Err(coded("scan count exceeds bound", 0x80000029));
            }
            Auxiliary::Scan(
                u32at(b, 4)?,
                b.get(9..9 + count).ok_or("truncated scan list")?.to_vec(),
            )
        }
        35 | 52 => Auxiliary::Empty,
        86 => Auxiliary::Telemetry(b[4..].to_vec()),
        3 => {
            let mut fields = bytes::<8>(b, 4)?;
            if fields[7] > 2 {
                fields[7] = 0;
            }
            Auxiliary::Topology(fields)
        }
        4 => {
            let count = usize::from(byte(b, 4)?);
            let selector = byte(b, 5)?;
            if count > 16 {
                return Err(coded("frequency count exceeds bound", 0x8000000f));
            }
            let mut values = Vec::with_capacity(count);
            for i in 0..count {
                values.push(u16at(b, 8 + i * 4)?);
            }
            Auxiliary::FrequencyNoise(selector, values)
        }
        18 => {
            bytes::<4>(b, 4)?;
            let count = usize::from(byte(b, 4)?);
            if count > 20 {
                return Err("firmware blob count exceeds bound".into());
            }
            if b.len() < 8 + count * 20 {
                return Err("truncated firmware blobs".into());
            }
            let mut values = Vec::with_capacity(count);
            for i in 0..count {
                let p = 8 + i * 20;
                values.push(Blob {
                    xy_bits: [u32at(b, p)?, u32at(b, p + 4)?],
                    bounds: bytes(b, p + 8)?,
                    classification: b[p + 12],
                    noise: b[p + 13],
                    flags: b[p + 14],
                    border_flags: b[p + 15],
                    age: u16at(b, p + 16)?,
                    area: b[p + 18],
                });
            }
            Auxiliary::FirmwareBlobs(values)
        }
        _ => return Err("unsupported auxiliary section".into()),
    })
}
pub fn auxiliary_stream(data: &[u8]) -> Result<(Vec<Auxiliary>, Vec<u8>)> {
    let mut updates = Vec::new();
    let mut skipped = Vec::new();
    let mut at = 0;
    let mut count = 0;
    while at < data.len() {
        let parse = || -> Result<(usize, Option<Auxiliary>, Option<u8>)> {
            let header = bytes::<4>(data, at)?;
            let kind = header[0];
            let length = usize::from(u16::from_le_bytes([header[2], header[3]]));
            let end = at + 4 + length;
            let r = data.get(at..end).ok_or("section exceeds payload")?;
            if kind > 128 {
                return Ok((end, None, Some(kind)));
            }
            if kind == 0 && length == 0 {
                return Err(coded("empty cycle header", 0x8000000c));
            }
            Ok((end, Some(record(r)?), None))
        };
        let (end, update, skip) = parse().map_err(|mut e| {
            e.offset = Some(at);
            e
        })?;
        if let Some(u) = update {
            updates.push(u);
        }
        if let Some(s) = skip {
            skipped.push(s);
        }
        count += 1;
        if count > 100 {
            return Err(Error {
                message: "section-count limit",
                offset: Some(at),
                code: Some(0x80000015),
            });
        }
        at = end;
    }
    Ok((updates, skipped))
}
pub fn region(id: u8) -> Option<u8> {
    match id {
        0x08 | 0x0a | 0x0b => Some(0),
        0x3a | 0x3c | 0x3d => Some(1),
        _ => None,
    }
}
pub fn decode(frame: &[u8]) -> Result<Packet> {
    if frame.len() < 10 || frame.len() > 65536 {
        return Err("invalid touch frame size".into());
    }
    let region = region(frame[0]).ok_or("unsupported touch report")?;
    let end = usize::try_from(u32at(frame, 3)?)
        .map_err(|_| "length overflow")?
        .checked_add(3)
        .ok_or("length overflow")?;
    if end < 10 || end > frame.len() {
        return Err("invalid declared payload length".into());
    }
    let mut at = 10;
    let mut heat = None;
    let mut auxiliary = None;
    while at < end {
        if end - at < 7 {
            return Err("truncated section header".into());
        }
        let size = usize::try_from(u32at(frame, at)?).map_err(|_| "size overflow")?;
        if size < 7 || size > end - at {
            return Err("section exceeds declared payload".into());
        }
        match u16at(frame, at + 4)? {
            0x100 if heat.is_none() => {
                if size != 646
                    || bytes::<2>(frame, at + 6)? != [1, 8]
                    || u32at(frame, at + 8)? != 0
                    || u32at(frame, at + 12)? != 630
                {
                    return Err("unsupported heat encoding".into());
                }
                heat = Some(Box::new(bytes(frame, at + 16)?));
            }
            0xff00 if auxiliary.is_none() => auxiliary = Some(&frame[at + 7..at + size]),
            _ => return Err("unsupported or duplicate envelope section".into()),
        }
        at += size;
    }
    let (auxiliary, skipped) = auxiliary_stream(auxiliary.ok_or("missing auxiliary section")?)?;
    Ok(Packet {
        region,
        scan_time: u16at(frame, 1)?,
        heat,
        auxiliary,
        skipped,
    })
}

/// Route shared-ID pen windows away from touch. Positive touch decoding wins.
/// This validates framing and a pen window marker, not pen signal semantics;
/// the pen pipeline remains responsible for interpreting those signals.
pub fn decode_for_touch(frame: &[u8]) -> Result<Option<Packet>> {
    match decode(frame) {
        Ok(packet) => Ok(Some(packet)),
        Err(_) if shared_pen_window(frame) => Ok(None),
        Err(error) => Err(error),
    }
}

fn shared_pen_window(frame: &[u8]) -> bool {
    let check = || -> Result<bool> {
        if !matches!(frame.first(), Some(0x0b | 0x3d)) || frame.len() > 65536 {
            return Ok(false);
        }
        let size = u32at(frame, 10)? as usize;
        let end = u32at(frame, 3)? as usize + 3;
        if !(7..=5007).contains(&size)
            || end != 10 + size
            || end > frame.len()
            || bytes::<2>(frame, 14)? != [0, 255]
        {
            return Ok(false);
        }
        let payload = frame.get(17..end).ok_or("truncated pen envelope")?;
        let mut at = 0;
        let mut count = 0;
        let mut marker = false;
        while at < payload.len() {
            let kind = byte(payload, at)?;
            let length = usize::from(u16at(payload, at + 2)?);
            let record = payload
                .get(at..at + 4 + length)
                .ok_or("truncated pen section")?;
            if count == 0 && (kind != 0 || length != 8) {
                return Ok(false);
            }
            let valid = match kind {
                0 => length == 8,
                87 | 89 => length == 64,
                88 => length == 96,
                128 => length == 100,
                90 => length == 148,
                91 => (8..=1256).contains(&length) && (length - 8) % 4 == 0,
                92 => length >= 12 && record[8] <= 16 && length == 12 + 96 * usize::from(record[8]),
                93 => length == 12,
                94 => length == 28,
                95 => {
                    let valid = length == 16 && (6..=11).contains(&record[9]);
                    marker |= valid;
                    valid
                }
                98 => length == 16,
                99 => length == 4,
                129..=255 => true,
                _ => false,
            };
            if !valid {
                return Ok(false);
            }
            count += 1;
            if count > 100 {
                return Ok(false);
            }
            at += record.len();
        }
        Ok(marker)
    };
    check().unwrap_or(false)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn shared_pen_windows_are_not_touch_and_malformed_packets_stay_errors() {
        let captured = include_bytes!("../tests/fixtures/shared-id-pen.bin");
        for id in [0x0b, 0x3d] {
            let mut frame = captured.to_vec();
            frame[0] = id;
            assert_eq!(decode(&frame).unwrap_err().offset, Some(12));
            assert!(decode_for_touch(&frame).unwrap().is_none());
            let end = u32at(&frame, 3).unwrap() as usize + 3;
            for n in 0..end {
                assert!(decode_for_touch(&frame[..n]).is_err());
            }
            frame[29] = 96; // unknown section must not be hidden as pen
            assert!(decode_for_touch(&frame).is_err());
        }
    }
    #[test]
    fn malformed_inputs_are_errors() {
        for n in 0..10 {
            assert!(decode(&vec![0; n]).is_err());
        }
        assert_eq!(
            auxiliary_stream(&[0, 0, 0, 0]).unwrap_err().code,
            Some(0x8000000c)
        );
        assert!(auxiliary_stream(&[128, 0, 0, 0]).is_err());
        assert_eq!(auxiliary_stream(&[255, 0, 0, 0]).unwrap().1, vec![255]);
        assert_eq!(
            auxiliary_stream(&[255, 0, 0, 0].repeat(101))
                .unwrap_err()
                .code,
            Some(0x80000015)
        );
    }
    #[test]
    fn firmware_float_payloads_retain_bits() {
        let mut r = vec![0; 28];
        r[0] = 18;
        r[2] = 24;
        r[4] = 1;
        r[8..12].copy_from_slice(&0x7fc01234u32.to_le_bytes());
        let (values, _) = auxiliary_stream(&r).unwrap();
        let Auxiliary::FirmwareBlobs(blobs) = &values[0] else {
            panic!()
        };
        assert_eq!(blobs[0].xy_bits, [0x7fc01234, 0]);
    }
}
