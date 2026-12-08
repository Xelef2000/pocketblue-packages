use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn bytes<const N: usize>(v: &Value) -> Result<[u8; N], E> {
    let s = v.as_str().ok_or("expected hex")?;
    if s.len() != N * 2 {
        return Err("invalid snapshot size".into());
    }
    let mut out = [0; N];
    for (i, b) in out.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16)?;
    }
    Ok(out)
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::border::{Flow, Node};
    let mut nodes = std::collections::BTreeMap::new();
    for v in q["nodes"].as_array().ok_or("missing nodes")? {
        let id = v["id"].as_u64().ok_or("missing token")?;
        if nodes
            .insert(
                id,
                Node {
                    data: bytes(&v["data"])?,
                    next: v["next"].as_u64().ok_or("missing next")?,
                },
            )
            .is_some()
        {
            return Err("duplicate node".into());
        }
    }
    let mut s = Flow {
        data: bytes(&q["data"])?,
        config: bytes(&q["config"])?,
        first: q["first"].as_u64().ok_or("missing first")?,
        second: q["second"].as_u64().ok_or("missing second")?,
        nodes,
        free_head: q["free_head"].as_u64().ok_or("missing free head")?,
        allocation_failures: serde_json::from_value(q["allocation_failures"].clone())?,
    };
    let r = s.update(
        q["head"].as_u64().ok_or("missing head")?,
        serde_json::from_value(q["acquisition"].clone())?,
        serde_json::from_value(q["bounds"].clone())?,
    );
    Ok(
        json!({"ok":{"data":hex(&s.data),"first":s.first,"second":s.second,"nodes":s.nodes.iter().map(|(id,n)|json!({"id":id,"data":hex(&n.data),"next":n.next})).collect::<Vec<_>>(),"free_head":s.free_head,"allocation_failures":s.allocation_failures,"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}}),
    )
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q) {
            Ok(v) => v,
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
