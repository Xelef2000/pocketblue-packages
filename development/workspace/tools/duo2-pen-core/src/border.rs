//! Border prediction over owned report nodes; tokens are identifiers, never pointers.
use crate::snapshot::*;
use std::collections::{BTreeMap, BTreeSet};
type E = String;
fn xy(d: &[u8], o: usize) -> [i32; 2] {
    [i32at(d, o), i32at(d, o + 4)]
}
fn set_xy(d: &mut [u8], p: [i32; 2]) {
    put32(d, 0, p[0] as u32);
    put32(d, 4, p[1] as u32);
}
fn quotient(a: i32, b: i32) -> i32 {
    if b == 0 {
        0
    } else {
        a.wrapping_div(b)
    }
}
fn divide(a: f32, b: f32) -> f32 {
    if b != 0.0 {
        a / b
    } else if a == 0.0 {
        f32::NAN
    } else {
        f32::INFINITY.copysign(a)
    }
}
fn norm(x: f32, y: f32) -> f32 {
    (x * x + y * y).sqrt()
}
fn bitmap(p: [i32; 2], b: [i32; 4], margin: i32) -> u32 {
    let [x, y] = p;
    let [a, c, d, e] = b;
    (if i64::from(x) < i64::from(a) + i64::from(margin) {
        1
    } else if i64::from(c) - i64::from(x) < i64::from(margin) {
        4
    } else {
        0
    }) | (if i64::from(y) < i64::from(d) + i64::from(margin) {
        2
    } else if i64::from(e) - i64::from(y) < i64::from(margin) {
        8
    } else {
        0
    })
}
fn intersection(p: [i32; 2], previous: [i32; 2], b: [i32; 4], mut mask: u32) -> [i32; 2] {
    let [x, y] = p;
    let [px, py] = previous;
    let [lx, hx, ly, hy] = b;
    let mut ox = x;
    let mut oy = -1;
    if mask & 5 != 0 {
        ox = if mask & 1 != 0 { lx } else { hx };
        oy = if x == px {
            y
        } else {
            py.wrapping_add(quotient(
                ox.wrapping_sub(px).wrapping_mul(y.wrapping_sub(py)),
                x.wrapping_sub(px),
            ))
        };
        if oy < ly {
            mask = 2;
        }
        if oy > hy {
            oy = -1;
        }
    }
    if oy < ly {
        oy = if mask & 2 != 0 { ly } else { hy };
        ox = if y == py {
            x
        } else {
            quotient(
                oy.wrapping_sub(y)
                    .wrapping_mul(px)
                    .wrapping_sub(oy.wrapping_sub(py).wrapping_mul(x)),
                py.wrapping_sub(y),
            )
        };
    }
    [ox, oy]
}
#[derive(Clone)]
pub struct Node {
    pub data: [u8; 0xc8],
    pub next: u64,
}
pub struct Flow {
    pub data: [u8; 0x110],
    pub config: [u8; 0x20],
    pub first: u64,
    pub second: u64,
    pub nodes: BTreeMap<u64, Node>,
    pub free_head: u64,
    pub allocation_failures: u32,
}
impl Flow {
    fn node(&self, id: u64) -> Result<&Node, E> {
        self.nodes
            .get(&id)
            .ok_or_else(|| "missing border node".into())
    }
    fn node_mut(&mut self, id: u64) -> Result<&mut Node, E> {
        self.nodes
            .get_mut(&id)
            .ok_or_else(|| "missing border node".into())
    }
    fn link(&mut self, id: u64, next: u64) -> Result<(), E> {
        if next != 0 {
            self.node(next)?;
        }
        let n = self.node_mut(id)?;
        n.next = next;
        put64(&mut n.data, 0x18, next);
        Ok(())
    }
    fn save(&mut self, first: bool, id: u64) {
        if first {
            self.first = id;
        } else {
            self.second = id;
        }
        put64(&mut self.data, if first { 0x10 } else { 0x18 }, id);
    }
    fn free(&mut self, id: u64) -> Result<(), E> {
        self.link(id, self.free_head)?;
        self.free_head = id;
        Ok(())
    }
    fn allocate(&mut self) -> Result<u64, E> {
        let id = self.free_head;
        if id == 0 {
            self.allocation_failures = self.allocation_failures.wrapping_add(1);
        } else {
            self.free_head = self.node(id)?.next;
            self.link(id, 0)?;
        }
        Ok(id)
    }
    fn release(&mut self, mut id: u64) -> Result<u64, E> {
        if self.data[0x25] > 1 {
            self.link(self.second, id)?;
            id = self.second;
        }
        self.link(self.first, id)?;
        self.data[0x25] = 0;
        Ok(self.first)
    }
    fn reduce_distance(&mut self) {
        let d = (f32::from(u16at(&self.data, 0x20) as i16) * 0.6f32) as i32;
        put16(&mut self.data, 0x20, d as u16);
    }
    fn backward(&mut self, id: u64, acquisition: u32, b: [i32; 4]) -> Result<u64, E> {
        let report = self.node(id)?.data;
        let category = u32at(&report, 0xa8);
        if category == 0 {
            self.data[0x22] = 0;
            return if self.data[0x25] != 0 {
                self.release(id)
            } else {
                Ok(id)
            };
        }
        if self.data[0x23] == 0 {
            if acquisition > 4 {
                return Err("unsupported acquisition".into());
            }
            let offset = 4 + acquisition as usize * 2;
            self.data[0x20..0x22].copy_from_slice(&self.config[offset..offset + 2]);
            let mut mask = bitmap(xy(&report, 0), b, 0);
            if mask == 0 {
                if self.data[0x24] != 0 {
                    self.data[0x24..0x26].fill(0);
                    if [2, 5].contains(&category) {
                        let point = intersection(
                            xy(&report, 0),
                            xy(&self.node(self.first)?.data, 0),
                            b,
                            u32at(&self.data, 0x28),
                        );
                        set_xy(&mut self.node_mut(self.first)?.data, point);
                        self.link(self.first, id)?;
                        self.data[0x22] = 1;
                        return Ok(self.first);
                    }
                    self.free(self.first)?;
                }
                if u32at(&report, 0x98) == 0 {
                    self.reduce_distance();
                }
                let margin =
                    (f32at(&self.data, 0x2c) * f32::from(u16at(&self.data, 0x20) as i16)) as i32;
                mask = bitmap(xy(&report, 0x2c), b, margin);
                put32(&mut self.data, 0x28, mask);
                if mask == 0 {
                    self.data[0x22] = 1;
                    return Ok(id);
                }
                self.save(true, id);
                self.data[0x23] = 1;
                self.data[0x25] = 1;
            } else if [2, 5].contains(&category) {
                put32(&mut self.data, 0x28, mask);
                if self.data[0x25] != 0 {
                    self.free(self.first)?;
                }
                self.save(true, id);
                self.data[0x24] = 1;
                self.data[0x25] = 1;
            } else {
                if self.data[0x24] != 0 {
                    self.free(self.first)?;
                    self.data[0x24..0x26].fill(0);
                }
                self.free(id)?;
            }
            return Ok(0);
        }
        if self.data[0x25] == 1 {
            if u32at(&report, 0x98) == 0 {
                self.reduce_distance();
            }
            self.save(false, id);
            self.data[0x25] = 2;
            return Ok(0);
        }
        if u32at(&report, 0x98) != 0 {
            let first = self.node(self.first)?.data;
            let mask = u32at(&self.data, 0x28);
            let threshold = if u32at(&first, 0x98) != 0 { 10 } else { 45 };
            let dt = report[8].wrapping_sub(first[8]);
            let mut valid = 0;
            for (axis, pair) in [(0, 5), (1, 10)] {
                let side = mask & pair;
                let delta =
                    i32at(&report, 0x2c + 4 * axis).wrapping_sub(i32at(&first, 0x2c + 4 * axis));
                let inward = if side == 1 << axis {
                    delta
                } else if side == 4 << axis {
                    delta.wrapping_neg()
                } else {
                    0
                };
                if side != 0 && quotient(inward, i32::from(dt)) >= threshold {
                    valid |= side;
                }
            }
            if valid != 0 {
                let point = intersection(
                    xy(&report, 0),
                    xy(&self.node(self.second)?.data, 0),
                    b,
                    valid,
                );
                let raw = xy(&first, 0x2c);
                let current = xy(&report, 0x2c);
                let displacement = norm(
                    current[0].wrapping_sub(raw[0]) as f32,
                    current[1].wrapping_sub(raw[1]) as f32,
                );
                let speed = divide(displacement, f32::from(dt) * 3.75f32);
                let limit = f32at(&self.data, 0x2c);
                let speed = if limit <= speed { limit } else { speed };
                let distance = norm(
                    raw[0].wrapping_sub(point[0]) as f32,
                    raw[1].wrapping_sub(point[1]) as f32,
                );
                if distance < speed * f32::from(u16at(&self.data, 0x20) as i16) {
                    set_xy(&mut self.node_mut(self.first)?.data, point);
                    for (target, source) in [(self.second, id), (self.first, self.second)] {
                        if u32at(&self.node(target)?.data, 0x98) == 0 {
                            let source = self.node(source)?.data;
                            let t = &mut self.node_mut(target)?.data;
                            t[0x84..0x8a].copy_from_slice(&source[0x84..0x8a]);
                            t[0x98..0x9c].copy_from_slice(&source[0x98..0x9c]);
                        }
                    }
                }
            }
        }
        self.data[0x22] = 1;
        self.release(id)
    }
    fn crop(&mut self, id: u64, b: [i32; 4]) -> Result<u32, E> {
        let r = self.node(id)?.data;
        let p = xy(&r, 0);
        let previous = xy(&self.data, 0x30);
        let category = u32at(&r, 0xa8);
        if p.into_iter()
            .chain(previous)
            .chain(b)
            .any(|v| i64::from(v).abs() > 1 << 20)
            || b[0] > b[1]
            || b[2] > b[3]
            || category > 5
        {
            return Err("unsupported crop geometry/state".into());
        }
        let mut result = p;
        let mut cat = category;
        let mut mask = 0;
        let mut clear = false;
        if (self.data[0x22] == 0 && self.config[0x1c] != 0) || category == 0 {
            cat = 0;
            clear = true;
        } else {
            let near = bitmap(p, b, i32::from(u16at(&self.config, 0x10) as i16));
            if near != 0 {
                mask = bitmap(p, b, -i32::from(u16at(&self.config, 0xe) as i16));
                if mask != 0 || self.data[0x109] == 0 {
                    cat = 0;
                    clear = true;
                } else {
                    result = intersection(p, previous, b, near);
                }
            }
        }
        let r = &mut self.node_mut(id)?.data;
        set_xy(r, result);
        put32(r, 0xa8, cat);
        if clear {
            self.data[0x22..0x24].fill(0);
        }
        Ok(mask)
    }
    fn forward(&mut self, mut id: u64, mut mask: u32, b: [i32; 4]) -> Result<u64, E> {
        let r = self.node(id)?.data;
        if u32at(&r, 0xa8) != 0 || self.data[0x10a] == 0 {
            return Ok(id);
        }
        if mask == 0 {
            let raw = xy(&self.data, 0x5c);
            mask = bitmap(raw, b, 0);
            if raw[1] > b[3] {
                mask &= !8;
            }
            if mask == 0 && raw[1] <= b[3] {
                let dt = r[8].wrapping_sub(self.data[0x38]);
                let old_dt = self.data[0x38].wrapping_sub(self.data[0x108]);
                let older = xy(&self.data, 0x100);
                let point = std::array::from_fn(|i| {
                    raw[i].wrapping_add(
                        (divide(raw[i].wrapping_sub(older[i]) as f32, f32::from(old_dt))
                            * f32::from(dt)) as i32,
                    )
                });
                mask = bitmap(point, b, 0);
                if point[1] > b[3] {
                    mask &= !8;
                }
                if mask == 0 && point[1] <= b[3] {
                    let margin = u16at(&self.config, if r[0xbb] != 0 { 0x16 } else { 0x12 }) as i16;
                    let near = bitmap(point, b, i32::from(margin));
                    if near == 0 {
                        return Ok(id);
                    }
                    let threshold =
                        i32::from(u16at(&self.config, if r[0xbb] != 0 { 0x18 } else { 0x14 }));
                    for (axis, pair) in [(0, 5), (1, 10)] {
                        let side = near & pair;
                        let delta = raw[axis].wrapping_sub(older[axis]);
                        let outward = if side == 1 << axis {
                            delta.wrapping_neg()
                        } else if side == 4 << axis {
                            delta
                        } else {
                            0
                        };
                        if side != 0 && quotient(outward, i32::from(old_dt)) >= threshold {
                            mask |= side;
                        }
                    }
                    if mask == 0 {
                        return Ok(id);
                    }
                }
            }
        }
        let allocated = self.allocate()?;
        if allocated != 0 {
            let next = self.node(id)?.next;
            let n = self.node_mut(allocated)?;
            n.data = r;
            put32(&mut n.data, 0x98, 1);
            n.next = next;
            let previous: [u8; 0xc8] = self.data[0x30..0xf8].try_into().unwrap();
            let point = intersection(xy(&self.data, 0x30), xy(&self.data, 0xf8), b, mask);
            let n = self.node_mut(id)?;
            n.data = previous;
            set_xy(&mut n.data, point);
            self.link(id, allocated)?;
            id = allocated;
        }
        self.data[0x109..0x10b].fill(0);
        Ok(id)
    }
    pub fn update(&mut self, head: u64, acquisition: u32, b: [i32; 4]) -> Result<u64, E> {
        if self.nodes.len() > 4096 || self.nodes.contains_key(&0) {
            return Err("unbounded border graph".into());
        }
        let mut result = head;
        if self.data[0x22] == 0 && head != 0 && self.config[0x1c] != 0 {
            let mut id = head;
            let mut seen = BTreeSet::new();
            while id != 0 && self.data[0x22] == 0 {
                if !seen.insert(id) {
                    return Err("cyclic border startup chain".into());
                }
                let following = self.node(id)?.next;
                result = self.backward(id, acquisition, b)?;
                id = following;
            }
        }
        let mut id = result;
        let mut seen = BTreeSet::new();
        while id != 0 {
            if !seen.insert(id) {
                return Err("cyclic border chain".into());
            }
            let mask = self.crop(id, b)?;
            if self.config[0x1c] != 0 {
                id = self.forward(id, mask, b)?;
            }
            let r = self.node(id)?.data;
            let category = u32at(&r, 0xa8);
            if category == 0 {
                self.data[0x109..0x10b].fill(0);
            } else {
                let valid = self.data[0x109] != 0 && ![1, 4].contains(&category);
                if valid {
                    self.data.copy_within(0x30..0x38, 0xf8);
                    self.data.copy_within(0x5c..0x64, 0x100);
                    self.data[0x108] = self.data[0x38];
                }
                self.data[0x10a] = u8::from(valid);
                self.data[0x30..0xf8].copy_from_slice(&r);
                self.data[0x109] = 1;
            }
            id = self.node(id)?.next;
        }
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejects_cycles_in_retained_report_graph() {
        let mut data = [0; 0x110];
        data[0x22] = 1;
        let mut report = [0; 0xc8];
        put32(&mut report, 0xa8, 1);
        put64(&mut report, 0x18, 1);
        let mut s = Flow {
            data,
            config: [0; 0x20],
            first: 0,
            second: 0,
            nodes: BTreeMap::from([(
                1,
                Node {
                    data: report,
                    next: 1,
                },
            )]),
            free_head: 0,
            allocation_failures: 0,
        };
        assert_eq!(
            s.update(1, 0, [0, 100, 0, 100]).unwrap_err(),
            "cyclic border chain"
        );
    }
}
