//! Retained feedback assembly. Transport is an explicit external responsibility.
fn u32at(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(b[o..o + 4].try_into().unwrap())
}
fn put32(b: &mut [u8], o: usize, v: u32) {
    b[o..o + 4].copy_from_slice(&v.to_le_bytes());
}
pub fn eligible(manager: &[u8; 0x3510], feedback: &[u8; 0x350], source: u32) -> bool {
    feedback[0x25b] != 0 && (u32at(manager, 0x34a8) >> (source & 31)) & 1 != 0
}
pub fn initialize(
    data: &mut [u8; 0x350],
    initialized: &mut bool,
    address: u64,
) -> Result<(), &'static str> {
    if *initialized {
        return Ok(());
    }
    let _ = address
        .checked_add(0x320)
        .ok_or("feedback address overflow")?;
    for off in (0x270..0x319).step_by(24) {
        data[off..off + 8].copy_from_slice(&(address + off as u64 + 8).to_le_bytes());
        data[off + 8..off + 24].fill(0);
    }
    data[0x330..0x338].fill(0);
    data[0x340..0x348].fill(0);
    *initialized = true;
    Ok(())
}
pub fn payload(
    manager: &mut [u8; 0x3510],
    source: &[u8; 0x1352],
    history: &[u8; 0x170],
) -> ([u8; 32], [u8; 12]) {
    let mut out = [0; 32];
    let mut extra = [0; 12];
    let identity = if manager[0x482] != 0 {
        u32at(manager, 0x474)
    } else {
        0
    };
    put32(&mut out, 0, identity);
    put32(&mut out, 4, u32at(history, 0x24));
    out[28] = manager[0x47c];
    out[29] = (if manager[0x2c4] != 0 {
        1
    } else {
        manager[0x2c1]
    }) | (u8::from(manager[0x47e] == 2) << 1)
        | history[0x144].wrapping_shl(2);
    out[30] = manager[0x483];
    for (o, v) in [
        (2, manager[0x4e9]),
        (3, source[0x1351]),
        (4, source[0x18]),
        (
            5,
            if manager[0x526] != 0 {
                manager[0x527]
            } else {
                255
            },
        ),
        (6, manager[0x3508]),
        (11, manager[0x47d]),
    ] {
        extra[o] = v;
    }
    put32(manager, 0x3508, 0);
    (out, extra)
}
pub fn debug_identity(
    data: &mut [u8; 0x350],
    previous: &mut u32,
    identity: u32,
) -> Result<(), &'static str> {
    if *previous == identity {
        return Ok(());
    }
    if data[0x25a] != 0 {
        return Err("active feedback transport is outside the recorded offline fixture");
    }
    put32(data, 0x79, identity);
    *previous = identity;
    Ok(())
}
pub struct Config {
    pub manager_initialized: bool,
    pub configuration_initialized: bool,
    pub manager_bytes: [u8; 2],
    pub flag: bool,
}
pub fn store(
    data: &mut [u8; 0x350],
    payload: &[u8; 32],
    extra: &[u8; 12],
    cfg: &Config,
) -> Result<(), &'static str> {
    for (target, origin, size) in [
        (0x178, 0, 4),
        (0x194, 28, 1),
        (0x196, 30, 1),
        (0x17c, 4, 4),
        (0x195, 29, 1),
    ] {
        data[target..target + size].copy_from_slice(&payload[origin..origin + size]);
    }
    if data[0x348] == 0 {
        data[0x15d] |= 4;
        return Ok(());
    }
    for (t, o) in [(0x1c5, 5), (0x1c4, 4), (0x1c3, 3)] {
        data[t] = extra[o];
    }
    if !cfg.manager_initialized {
        return Err("feedback requires initialized pen manager singleton");
    }
    data[0x1c0..0x1c2].copy_from_slice(&cfg.manager_bytes);
    for (t, o) in [(0x1c2, 2), (0x1c6, 6), (0x1c9, 9), (0x1ca, 10), (0x1cb, 11)] {
        data[t] = extra[o];
    }
    for (t, o) in [(0x1b8, 399), (0x1b0, 0x187), (0x1a9, 0x180), (0x1a1, 0x178)] {
        data.copy_within(o..o + 8, t);
    }
    if !cfg.configuration_initialized {
        return Err("feedback requires initialized configuration");
    }
    let mut bits = u16::from_le_bytes(data[0x1c7..0x1c9].try_into().unwrap()) | 0x252;
    for (condition, mask) in [
        (cfg.flag, 0x100),
        (u32at(data, 0x178) != 0, 0x81),
        (data[0x194] != 255, 8),
        (data[0x1c6] != 0, 0x800),
        (data[0x196] != 0, 0x20),
        (data[0x1c5] != 255, 0x400),
    ] {
        if condition {
            bits |= mask;
        }
    }
    data[0x1c7..0x1c9].copy_from_slice(&bits.to_le_bytes());
    data[0x19c] |= 2;
    Ok(())
}
