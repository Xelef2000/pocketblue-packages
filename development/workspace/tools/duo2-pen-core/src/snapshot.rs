//! Internal fixed-layout helpers; callers validate snapshot sizes first.
pub fn u16at(d: &[u8], o: usize) -> u16 {
    u16::from_le_bytes(d[o..o + 2].try_into().unwrap())
}
pub fn u32at(d: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(d[o..o + 4].try_into().unwrap())
}
pub fn u64at(d: &[u8], o: usize) -> u64 {
    u64::from_le_bytes(d[o..o + 8].try_into().unwrap())
}
pub fn i32at(d: &[u8], o: usize) -> i32 {
    u32at(d, o) as i32
}
pub fn f32at(d: &[u8], o: usize) -> f32 {
    f32::from_bits(u32at(d, o))
}
pub fn f64at(d: &[u8], o: usize) -> f64 {
    f64::from_bits(u64at(d, o))
}
pub fn put16(d: &mut [u8], o: usize, v: u16) {
    d[o..o + 2].copy_from_slice(&v.to_le_bytes());
}
pub fn put32(d: &mut [u8], o: usize, v: u32) {
    d[o..o + 4].copy_from_slice(&v.to_le_bytes());
}
pub fn put64(d: &mut [u8], o: usize, v: u64) {
    d[o..o + 8].copy_from_slice(&v.to_le_bytes());
}
