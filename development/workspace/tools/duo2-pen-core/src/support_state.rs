//! Bounded suspension queues and border-history policy.
use crate::snapshot::*;
#[derive(Clone, Copy)]
pub struct SuspendedReport {
    pub window: u32,
    pub category: u32,
}
pub struct Suspension {
    pub pending: Vec<usize>,
}
impl Suspension {
    pub fn update(
        &mut self,
        reports: &mut [SuspendedReport],
        incoming: &[usize],
    ) -> Result<(Vec<usize>, Option<usize>), String> {
        if reports.len() > 4096
            || self.pending.len() + incoming.len() > 4096
            || self
                .pending
                .iter()
                .chain(incoming)
                .any(|i| *i >= reports.len())
        {
            return Err("unbounded suspension graph".into());
        }
        if incoming.is_empty() {
            return Ok((Vec::new(), None));
        }
        let old_count = self.pending.len();
        let chain: Vec<_> = self.pending.iter().chain(incoming).copied().collect();
        let mut start = None;
        let mut first = None;
        for (i, &id) in chain.iter().enumerate() {
            if i == old_count && start.is_some() {
                first = Some(id);
            }
            if reports[id].category == 0 && reports[id].window == 2 {
                reports[id].window = 1;
            }
            if reports[id].category != 0 && reports[id].window == 2 {
                if start.is_none() {
                    start = Some(i);
                    if i >= old_count {
                        first = Some(id);
                    }
                }
            } else if let Some(from) = start {
                let window = reports[id].window;
                for &previous in &chain[from..i] {
                    reports[previous].window = window;
                }
                start = None;
                first = None;
            }
        }
        self.pending = start.map(|i| chain[i..].to_vec()).unwrap_or_default();
        Ok((
            if reports[chain[0]].window != 2 {
                chain
            } else {
                Vec::new()
            },
            first,
        ))
    }
}
#[allow(clippy::too_many_arguments)]
pub fn antenna(
    axis: u8,
    index: u8,
    margin: u8,
    regions: &[[u8; 4]],
    stitched: u32,
    lookup: &[u8],
    flip: [u8; 2],
    swap: u8,
) -> Result<(bool, Option<u32>), String> {
    if axis > 1 || regions.is_empty() || regions.len() > 32 || lookup.len() > 256 {
        return Err("unbounded antenna topology".into());
    }
    let offset = usize::from(axis) * 2;
    let mut lower = regions[0][offset];
    let mut upper = regions[0][offset + 1];
    if axis == 1 && stitched == 1 && index > upper && regions.len() >= 2 {
        let region = lookup.get(usize::from(index)).copied().unwrap_or(255);
        if region == 255 {
            return Ok((false, None));
        }
        let r = regions
            .get(usize::from(region))
            .ok_or("region outside topology")?;
        lower = r[2];
        upper = r[3];
    }
    let n = i32::from(index);
    let low = i32::from(lower) <= n && n <= i32::from(lower) + i32::from(margin);
    let high = i32::from(upper) - i32::from(margin) <= n && n <= i32::from(upper);
    let (first, second) = if flip[usize::from(axis)] != 0 {
        (high, low)
    } else {
        (low, high)
    };
    let logical = u32::from(axis) ^ u32::from(swap != 0);
    Ok((
        low || high,
        Some(if first {
            logical
        } else if second {
            logical + 2
        } else {
            4
        }),
    ))
}
pub struct BorderHistory {
    pub data: [u8; 0x30],
}
impl BorderHistory {
    pub fn reset(&mut self, defaults: [u8; 8]) {
        self.data[..8].copy_from_slice(&defaults);
        self.data[8] = 0;
        self.data[0x10..0x30].fill(0);
    }
    pub fn trigger(
        &self,
        source: &[u8; 0x408],
        out: &[u8; 0x128],
        criterion: u32,
        ring: u64,
        enabled: u64,
    ) -> u32 {
        let status = [i32at(out, 0x6c), i32at(out, 0x70)];
        if !status.contains(&4)
            || ![1, 2].contains(&source[0x2b0])
            || enabled & 1 == 0
            || self.data[8] == 0
        {
            return 0;
        }
        for (axis, s) in status.into_iter().enumerate() {
            if s == 4
                && (f64at(&self.data, 0x10 + axis * 8) == -1.0
                    || f64at(&self.data, 0x20 + axis * 8) == -1.0)
            {
                return 0;
            }
        }
        if criterion == 0 && out[0x85] != 0 {
            2
        } else {
            (!ring & 1) as u32
        }
    }
    pub fn update(&mut self, values: [u8; 32]) {
        put32(&mut self.data, 0, 0);
        self.data[8] = 1;
        self.data[0x10..0x30].copy_from_slice(&values);
    }
    pub fn history(&mut self, kind: u32) -> [u8; 32] {
        if ![1, 2].contains(&kind) || self.data[8] == 0 {
            let mut r = [0; 32];
            for i in 0..4 {
                put64(&mut r, i * 8, (-1.0f64).to_bits());
            }
            return r;
        }
        if kind == 2 {
            let mut count = u32at(&self.data, 0);
            if count == 0 {
                count = u32at(&self.data, 4);
            }
            count = count.wrapping_sub(1);
            put32(&mut self.data, 0, count);
            if count == 0 {
                self.data[8] = 0;
            }
        }
        self.data[0x10..0x30].try_into().unwrap()
    }
    pub fn new_position(&mut self, a: &[u8; 0xe78], kind: u32, defaults: [u8; 8]) {
        if u32at(a, 0xe44) == 5 && u32at(a, 0xe48) == 5 {
            return;
        }
        let damaged = [
            (7..=9).contains(&u32at(a, 0xe4c)),
            (7..=9).contains(&u32at(a, 0xe50)),
        ];
        let value = |o| -> u64 { u64at(a, o) };
        if !damaged[0] && !damaged[1] {
            self.reset(defaults);
            if u32at(a, 0xe70) == 1 {
                let mut values = [0; 32];
                put64(&mut values, 0, value(0xdf0));
                put64(&mut values, 8, value(0xdf8));
                self.update(values);
            }
            return;
        }
        let (mut x, mut dx) = if damaged[0] {
            if kind == 1 && self.data[8] == 0 {
                return;
            }
            (
                value(0xe10),
                if kind == 1 {
                    u64at(&self.data, 0x20)
                } else {
                    value(0xe20)
                },
            )
        } else {
            (value(0xdf0), 0)
        };
        let (y, dy) = if damaged[1] {
            if kind == 1 {
                if self.data[8] == 0 {
                    return;
                }
                x = u64at(&self.data, 0x10);
                dx = u64at(&self.data, 0x20);
                (value(0xe18), u64at(&self.data, 0x28))
            } else {
                (value(0xe18), value(0xe28))
            }
        } else {
            if kind == 1 && self.data[8] == 0 {
                return;
            }
            (value(0xdf8), 0)
        };
        let mut values = [0; 32];
        for (i, v) in [x, y, dx, dy].into_iter().enumerate() {
            put64(&mut values, i * 8, v);
        }
        if kind != 1 {
            self.update(values);
        } else {
            self.data[0x10..0x30].copy_from_slice(&values);
        }
    }
}
pub fn handle_history(
    out: &mut [u8; 0x128],
    aux: &mut [u8; 0xe78],
    scenario: &mut [u8; 8],
    kind: u32,
    categories: &[u32],
) -> Result<(), String> {
    put32(scenario, 0, 2);
    put32(scenario, 4, 2);
    put32(aux, 0xe44, 2);
    put32(aux, 0xe48, 2);
    let status = [i32at(out, 0x6c), i32at(out, 0x70)];
    if !status.contains(&4) {
        return Ok(());
    }
    let category = *categories
        .get(kind as usize)
        .ok_or("invalid border-history kind")?;
    for (i, s) in status.into_iter().enumerate() {
        let v = if s == 4 { category } else { 1 };
        put32(out, 0x6c + 4 * i, v);
        put32(aux, 0xe4c + 4 * i, v);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn outbound_chain_keeps_the_pending_tail() {
        let mut r = [
            SuspendedReport {
                window: 1,
                category: 1,
            },
            SuspendedReport {
                window: 2,
                category: 2,
            },
            SuspendedReport {
                window: 2,
                category: 2,
            },
        ];
        let mut s = Suspension { pending: vec![0] };
        let (out, first) = s.update(&mut r, &[1, 2]).unwrap();
        assert_eq!(out, vec![0, 1, 2]);
        assert_eq!(first, Some(1));
        assert_eq!(s.pending, vec![1, 2]);
    }
}
