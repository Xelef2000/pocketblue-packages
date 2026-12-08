//! Deterministic bounded assignment, including the reference tie-breaking order.
use crate::detection::{float, EncodedBlob, Otfc, Store};
#[derive(Debug)]
pub struct Solution {
    pub cost: Vec<Vec<i32>>,
    pub matched: Vec<usize>,
    pub forest: Vec<usize>,
    pub slack_row: Vec<usize>,
    pub column: Vec<usize>,
    pub parent: Vec<usize>,
    pub row_dual: Vec<i32>,
    pub col_dual: Vec<i32>,
    pub slack: Vec<i32>,
    pub augmentations: usize,
}
pub fn solve(matrix: &[Vec<i32>]) -> Result<Solution, &'static str> {
    let n = matrix.len();
    if n > 48
        || matrix
            .iter()
            .any(|r| r.len() != n || r.iter().any(|v| !(0..=1000).contains(v)))
    {
        return Err("Invalid assignment matrix");
    }
    let mut s = Solution {
        cost: matrix.to_vec(),
        matched: vec![0; n],
        forest: vec![0; n],
        slack_row: vec![0; n],
        column: vec![255; n],
        parent: vec![255; n],
        row_dual: vec![0; n],
        col_dual: vec![0; n],
        slack: vec![32767; n],
        augmentations: 0,
    };
    if n == 0 {
        return Ok(s);
    }
    for j in 0..n {
        let minimum = s.cost.iter().map(|r| r[j]).min().unwrap();
        for row in &mut s.cost {
            row[j] -= minimum;
        }
    }
    let mut size = 0;
    for i in 0..n {
        s.row_dual[i] = *s.cost[i].iter().min().unwrap();
        if let Some(j) = (0..n).find(|j| s.cost[i][*j] == s.row_dual[i] && s.column[*j] == 255) {
            s.matched[i] = j;
            s.column[j] = i;
        } else {
            s.matched[i] = 255;
            s.forest[size] = i;
            size += 1;
        }
    }
    let mut remaining = size;
    while remaining != 0 {
        let mut scan = 0;
        let mut found = None;
        while found.is_none() {
            while scan < size && found.is_none() {
                let i = s.forest[scan];
                for j in 0..n {
                    if s.slack[j] == 0 {
                        continue;
                    }
                    let reduced = s.cost[i][j] - s.row_dual[i] + s.col_dual[j];
                    if reduced >= s.slack[j] {
                        continue;
                    }
                    if reduced == 0 {
                        if s.column[j] == 255 {
                            found = Some((i, j));
                            break;
                        }
                        s.slack[j] = 0;
                        s.parent[j] = i;
                        s.forest[size] = s.column[j];
                        size += 1;
                    } else {
                        s.slack[j] = reduced;
                        s.slack_row[j] = i;
                    }
                }
                scan += 1;
            }
            if found.is_some() {
                break;
            }
            let delta = *s
                .slack
                .iter()
                .filter(|v| **v != 0)
                .min()
                .ok_or("No assignment slack")?;
            for k in 0..size {
                s.row_dual[s.forest[k]] += delta;
            }
            scan = size;
            for j in 0..n {
                if s.slack[j] == 0 {
                    s.col_dual[j] += delta;
                    continue;
                }
                s.slack[j] -= delta;
                if s.slack[j] != 0 {
                    continue;
                }
                let i = s.slack_row[j];
                if s.column[j] != 255 {
                    s.parent[j] = i;
                    s.forest[size] = s.column[j];
                    size += 1;
                    continue;
                }
                for k in j + 1..n {
                    if s.slack[k] == 0 {
                        s.col_dual[k] += delta;
                    }
                }
                found = Some((i, j));
                break;
            }
        }
        let (mut i, mut j) = found.unwrap();
        loop {
            let old = s.matched[i];
            s.matched[i] = j;
            s.column[j] = i;
            if old == 255 {
                break;
            }
            i = s.parent[old];
            j = old;
        }
        s.augmentations += 1;
        remaining -= 1;
        if remaining != 0 {
            s.parent.fill(255);
            s.slack.fill(32767);
            size = 0;
            for i in 0..n {
                if s.matched[i] == 255 {
                    s.forest[size] = i;
                    size += 1;
                }
            }
        }
    }
    for i in 0..n {
        for j in 0..n {
            s.cost[i][j] = s.cost[i][j] - s.row_dual[i] + s.col_dual[j];
            if s.cost[i][j] < 0 {
                return Err("Negative reduced cost");
            }
        }
        if s.cost[i][s.matched[i]] != 0 {
            return Err("Nonzero assigned cost");
        }
    }
    Ok(s)
}
pub struct Profile {
    pub scale: [f32; 2],
    pub cost_squared_limit: u32,
    pub normal_limit: f32,
    pub special_limit: f32,
    pub open_threshold: f32,
    pub update_weight: f32,
    pub signals: [f32; 256],
}
#[derive(Debug)]
pub struct Action {
    pub kind: &'static str,
    pub track: Option<usize>,
    pub blob: Option<usize>,
}
fn position(p: [f32; 2], scale: [f32; 2], motion: [f32; 2]) -> [u16; 2] {
    std::array::from_fn(|i| ((((p[i] + motion[i]) * scale[i] + 0.5) as i32) as u32) as u16)
}
pub fn apply(
    store: &mut Store,
    blobs: &[EncodedBlob],
    p: &Profile,
    previous_count: usize,
    frame: u8,
    otfc: &mut Otfc,
) -> Result<Vec<Action>, &'static str> {
    if blobs.len() > 48 {
        return Err("Too many detector records");
    }
    let indices: Vec<usize> = blobs
        .iter()
        .enumerate()
        .filter(|(_, b)| b[0x41] != 0 && b[0x40] & 254 != 4)
        .map(|(i, _)| i)
        .collect();
    let tracks: Vec<usize> = (0..48)
        .filter(|i| matches!(store.status(*i), 1 | 2))
        .collect();
    let positions: Vec<_> = tracks
        .iter()
        .map(|i| {
            let t = &store.records[*i];
            position(
                [float(t, 0), float(t, 4)],
                p.scale,
                [float(t, 0x1c), float(t, 0x20)],
            )
        })
        .collect();
    let detected: Vec<_> = indices
        .iter()
        .map(|i| {
            position(
                [float(&blobs[*i], 0x24), float(&blobs[*i], 0x28)],
                p.scale,
                [0.; 2],
            )
        })
        .collect();
    let n = tracks.len().max(indices.len());
    let mut matrix = vec![vec![1000; n]; n];
    for (row, a) in positions.iter().enumerate() {
        for (col, b) in detected.iter().enumerate() {
            let dx = b[0] as f32 - a[0] as f32;
            let dy = b[1] as f32 - a[1] as f32;
            let d = dx * dx + dy * dy;
            matrix[row][col] = if f64::from(d) > f64::from(p.cost_squared_limit) {
                100
            } else {
                d.sqrt() as i32
            };
        }
    }
    let solution = solve(&matrix)?;
    let limit = if n == 1 && detected.len() == 1 && store.allocated == 1 && previous_count == 1 {
        p.special_limit
    } else {
        p.normal_limit
    };
    let limit = limit * limit;
    let mut actions = Vec::new();
    for (row, col) in solution.matched.iter().enumerate() {
        let index = tracks.get(row).copied();
        if *col >= detected.len() {
            if let Some(i) = index {
                store.records[i][0x47] = 0;
                actions.push(Action {
                    kind: "unmatched",
                    track: Some(i),
                    blob: None,
                });
            }
            continue;
        }
        let blob_index = indices[*col];
        let blob = &blobs[blob_index];
        let replace = index.is_some_and(|i| {
            let dx = float(&store.records[i], 0) - float(blob, 0x24);
            let dy = float(&store.records[i], 4) - float(blob, 0x28);
            dx * dx + dy * dy >= limit
        });
        if index.is_none() || replace {
            let opened = store.open(
                blob,
                p.signals[blob[0x4c] as usize],
                p.open_threshold,
                detected.len(),
                frame,
            );
            if replace {
                store.records[index.unwrap()][0x47] = 0;
            }
            actions.push(Action {
                kind: if replace { "replace" } else { "open" },
                track: opened,
                blob: Some(blob_index),
            });
        } else if let Some(i) = index {
            store.update(i, blob, detected.len(), p.update_weight, frame, otfc);
            actions.push(Action {
                kind: "update",
                track: Some(i),
                blob: Some(blob_index),
            });
        }
    }
    Ok(actions)
}
