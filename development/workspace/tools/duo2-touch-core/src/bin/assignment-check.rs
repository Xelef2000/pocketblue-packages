use duo2_touch_core::assignment::solve;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn main() {
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let matrix: Vec<Vec<i32>> = v
            .as_array()
            .unwrap()
            .iter()
            .map(|r| {
                r.as_array()
                    .unwrap()
                    .iter()
                    .map(|v| v.as_i64().unwrap() as i32)
                    .collect()
            })
            .collect();
        let result = match solve(&matrix) {
            Err(e) => json!({"error":e}),
            Ok(s) => {
                json!({"cost":s.cost,"match":s.matched,"forest":s.forest,"slack_row":s.slack_row,"column":s.column,"parent":s.parent,"row_dual":s.row_dual,"col_dual":s.col_dual,"slack":s.slack,"augmentations":s.augmentations})
            }
        };
        writeln!(out, "{result}").unwrap();
    }
}
