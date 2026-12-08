//! Bounded edge conversion and coarse/fine combination; calibration is caller data.
pub fn edge_mapping(
    low: bool,
    high: bool,
    antenna: u8,
    bounds: [u8; 2],
) -> Result<Option<(u8, f64)>, String> {
    if bounds[0] > bounds[1] {
        return Err("invalid antenna bounds".into());
    }
    if !low && !high {
        return Ok(None);
    }
    let slot = if low {
        if antenna == bounds[0] {
            0
        } else {
            6
        }
    } else if antenna == bounds[1] {
        3
    } else {
        9
    };
    Ok(Some((slot, if high { -1.0 } else { 1.0 })))
}
pub fn edge_position(
    antenna: u8,
    direction: f64,
    ratio: f64,
    coefficients: [f64; 2],
) -> Result<f64, String> {
    if ![-1.0, 1.0].contains(&direction)
        || ![ratio, coefficients[0], coefficients[1]]
            .iter()
            .all(|v| v.is_finite() && v.abs() <= 1e6)
    {
        return Err("invalid edge input".into());
    }
    let slope = f64::from(coefficients[0] as f32);
    let intercept = f64::from(coefficients[1] as f32);
    let mut delta = slope * ratio + intercept;
    let limit = f64::from(0.6f32);
    if delta.abs() > limit {
        delta = if delta > 0.0 { limit } else { -limit };
    }
    Ok(direction * delta + f64::from(antenna))
}
#[derive(Clone, Copy, Debug)]
pub struct Combination {
    pub model: u32,
    pub previous: [f64; 2],
    pub candidate: [f64; 2],
    pub coarse: [f64; 2],
    pub border_centres: [f64; 2],
    pub selected_border: u32,
    pub flip_axes: [u8; 2],
    pub swap_axes: u8,
    pub near_borders: [(bool, Option<u32>); 2],
}
impl Combination {
    pub fn run(&self) -> Result<([f64; 2], [f64; 2]), String> {
        if !self
            .previous
            .into_iter()
            .chain(self.candidate)
            .chain(self.coarse)
            .chain(self.border_centres)
            .all(|v| v.is_finite() && v.abs() <= 1e6)
        {
            return Err("unbounded position input".into());
        }
        let primary = usize::from(self.swap_axes != 0);
        let secondary = 1 - primary;
        let mut borders = if self.swap_axes != 0 {
            [3u32, 2]
        } else {
            [2, 3]
        };
        if self.flip_axes[0] != 0 {
            borders[0] = u32::from(self.swap_axes);
        }
        if self.flip_axes[1] != 0 {
            borders[1] = u32::from(self.swap_axes ^ 1);
        }
        let mut row = self.candidate;
        let [mut x, mut y] = self.previous;
        match self.model {
            0 => {
                row[primary] += self.coarse[primary];
                x = row[primary];
                row[secondary] += self.coarse[secondary];
                y = row[secondary];
            }
            2 => {
                row[secondary] += self.coarse[secondary];
                y = row[secondary];
                row[primary] = self.coarse[primary]
                    + if self.selected_border == borders[primary] {
                        -x
                    } else {
                        row[primary]
                    };
                x = row[primary];
            }
            3 => {
                row[primary] += self.coarse[primary];
                x = row[primary];
                row[secondary] = self.coarse[secondary]
                    + if self.selected_border == borders[secondary] {
                        -y
                    } else {
                        row[secondary]
                    };
                y = row[secondary];
            }
            4 => {
                let mut values = [x, y];
                for (out_axis, axis) in [primary, secondary].into_iter().enumerate() {
                    let (near, border) = self.near_borders[axis];
                    if near {
                        if border == Some(borders[axis]) {
                            values[out_axis] = self.border_centres[axis] - row[axis];
                        } else {
                            row[axis] += self.border_centres[axis];
                            values[out_axis] = row[axis];
                        }
                    }
                }
                [x, y] = values;
            }
            _ => {}
        }
        Ok((if self.swap_axes != 0 { [y, x] } else { [x, y] }, row))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn both_edge_flags_preserve_low_table_and_high_direction() {
        assert_eq!(
            edge_mapping(true, true, 4, [4, 10]).unwrap(),
            Some((0, -1.0))
        );
    }
    #[test]
    fn subtractive_border_keeps_candidate() {
        let v = Combination {
            model: 4,
            previous: [1.0, 2.0],
            candidate: [3.0, 4.0],
            coarse: [0.0; 2],
            border_centres: [100.0, 200.0],
            selected_border: 0,
            flip_axes: [0, 0],
            swap_axes: 0,
            near_borders: [(true, Some(2)), (true, Some(3))],
        };
        assert_eq!(v.run().unwrap(), ([97.0, 196.0], [3.0, 4.0]));
    }
}
