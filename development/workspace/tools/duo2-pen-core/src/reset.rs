//! Scalar reset contracts. Queue ownership is handled separately by each stage.
use crate::snapshot::*;
pub fn digital(data: &mut [u8; 0xd0]) {
    data[0x28..0xa9].fill(0);
    data[0xac..0xb5].fill(0);
    data[0xbc..0xbe].fill(0);
    put32(data, 0xb8, 1);
    put32(data, 0xc8, 0);
    let count = u32at(data, 0x18).wrapping_add(1);
    put32(data, 0x18, count);
}
pub fn zero(data: &mut [u8; 0x2f8]) {
    for (a, b) in [(0xf4, 0x100), (0x8e, 0x92), (0x58, 0x5c), (0x78, 0x8d)] {
        data[a..b].fill(0);
    }
    data[0x110] = 0;
    put32(data, 0x114, 0x7f7fffff);
}
pub fn border(data: &mut [u8; 0x110]) {
    data[0x109..0x10b].fill(0);
    data[0x22..0x26].fill(0);
}
pub fn smoothing(data: &mut [u8; 0x250]) {
    for off in [0x40, 0x70] {
        put64(data, off, 65535.0f64.to_bits());
    }
    for off in [0x60, 0x90] {
        put16(data, off, 65535);
    }
    data.copy_within(0x48..0x50, 0x50);
    data.copy_within(0x78..0x80, 0x80);
    for (a, b) in [
        (0xa4, 0xa8),
        (0x18, 0x22),
        (0x238, 0x250),
        (0x38, 0x3a),
        (0x68, 0x6a),
        (0xa0, 0xa2),
        (0x24, 0x2d),
        (0x30, 0x38),
        (0x200, 0x204),
        (0x230, 0x238),
    ] {
        data[a..b].fill(0);
    }
    data[0xb8] = 1;
}
pub fn initial_matrices() -> Vec<(usize, usize, usize, Vec<f64>)> {
    let diagonal = |n: usize, value: f64| {
        (0..n * n)
            .map(|i| if i / n == i % n { value } else { 0.0 })
            .collect()
    };
    vec![
        (
            0,
            4,
            4,
            vec![
                1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.8, 0.0, 0.8, 0.0, 0.0, 0.8, 0.0, 0.8,
            ],
        ),
        (0x18, 2, 4, vec![1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]),
        (0x30, 4, 4, diagonal(4, 0.04)),
        (0x48, 2, 2, diagonal(2, 0.4)),
        (0x90, 4, 4, diagonal(4, 0.1)),
        (0xd8, 4, 4, diagonal(4, 1.0)),
    ]
}
