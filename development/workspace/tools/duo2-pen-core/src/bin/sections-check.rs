//! Offline section snapshot adapter; returns patches including partial error mutations.
use duo2_pen_core::sections::{Sections, INFO_SIZE, PARSER_SIZE};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn bytes(q: &Value, key: &str, size: usize, fill: u8) -> Result<Vec<u8>, E> {
    if q[key].is_null() {
        Ok(vec![fill; size])
    } else {
        Ok(serde_json::from_value(q[key].clone())?)
    }
}
fn patches(before: &[u8], after: &[u8]) -> Vec<(usize, u8)> {
    before
        .iter()
        .zip(after)
        .enumerate()
        .filter_map(|(i, (a, b))| if a != b { Some((i, *b)) } else { None })
        .collect()
}
fn run(q: &Value, retained: &mut Option<Sections>) -> Result<Value, E> {
    let mut s = if q["resume"].as_bool() == Some(true) {
        let mut s = retained.take().ok_or("no retained parser")?;
        s.antennas = serde_json::from_value(q["antennas"].clone())?;
        if s.antennas.iter().any(|n| *n > 156) {
            return Err("antenna bank exceeds capacity".into());
        }
        s.protocol_update = None;
        s
    } else {
        let fills: [u8; 2] = serde_json::from_value(q["fill"].clone())?;
        let p = bytes(q, "parser", PARSER_SIZE, fills[0])?;
        let i = bytes(q, "info", INFO_SIZE, fills[1])?;
        Sections::new(&p, &i, serde_json::from_value(q["antennas"].clone())?)?
    };
    if let Some(edits) = q["edits"].as_array() {
        for edit in edits {
            let (which, offset, value): (u8, usize, u8) = serde_json::from_value(edit.clone())?;
            let dst = if which == 0 {
                &mut s.parser[..]
            } else {
                &mut s.info[..]
            };
            *dst.get_mut(offset).ok_or("edit outside snapshot")? = value;
        }
    }
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let before_p = s.parser.clone();
        let before_i = s.info.clone();
        let result: Result<Value, String> = match a[0].as_str().ok_or("missing operation")? {
            "apply" => s
                .apply(&serde_json::from_value::<Vec<u8>>(a[1].clone())?)
                .map(|v| json!(v)),
            "copy" => s
                .copy_window(serde_json::from_value(a[1].clone())?)
                .map(|()| Value::Null),
            "ready" => s
                .ready(serde_json::from_value(a[1].clone())?)
                .map(|v| json!(v)),
            "process" => s
                .process(
                    &serde_json::from_value::<Vec<u8>>(a[1].clone())?,
                    serde_json::from_value(a[2].clone())?,
                )
                .map(|()| Value::Null),
            _ => Err("unsupported operation".into()),
        };
        out.push(json!({"parser":patches(&before_p[..],&s.parser[..]),"info":patches(&before_i[..],&s.info[..]),"protocol":s.protocol_update,"result":match result{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}));
    }
    *retained = Some(s);
    Ok(json!(out))
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|a| a == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut retained = None;
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&q, &mut retained) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{result}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
