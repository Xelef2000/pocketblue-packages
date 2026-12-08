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
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}

use duo2_pen_core::{
    manager_flow::{self, Telemetry},
    recent,
};
struct Events {
    items: Vec<Value>,
    used: usize,
    random: bool,
}
impl Events {
    fn next(&mut self, kind: &str) -> Result<Value, String> {
        let e = self
            .items
            .get(self.used)
            .ok_or_else(|| format!("missing manager event {kind}"))?;
        if e["kind"] != kind {
            return Err(format!(
                "manager event order: expected {kind}, got {}",
                e["kind"]
            ));
        }
        self.used += 1;
        Ok(e.clone())
    }
    fn stage(
        &mut self,
        kind: &str,
        m: &mut [u8; 0x3510],
        h: &mut [u8; 0x170],
        s: Option<&mut [u8; 0x1352]>,
    ) -> Result<(), String> {
        let e = self.next(kind)?;
        if e["before"]["manager"] != hex(m)
            || e["before"]["history"] != hex(h)
            || s.as_ref().is_some_and(|s| e["before"]["source"] != hex(*s))
        {
            return Err(format!("manager state before {kind} differs"));
        }
        *m = bytes(&e["after"]["manager"]).map_err(|e| e.to_string())?;
        *h = bytes(&e["after"]["history"]).map_err(|e| e.to_string())?;
        if let Some(s) = s {
            *s = bytes(&e["after"]["source"]).map_err(|e| e.to_string())?;
        }
        Ok(())
    }
}
impl recent::Providers for Events {
    fn time(&mut self) -> Result<i64, String> {
        get(&self.next("time")?["value"]).map_err(|e| e.to_string())
    }
    fn random_available(&self) -> bool {
        self.random
    }
    fn seed(&mut self, v: u32) -> Result<(), String> {
        if self.next("seed")?["value"] != v {
            return Err("manager random seed differs".into());
        }
        Ok(())
    }
    fn random(&mut self) -> Result<i32, String> {
        get(&self.next("random")?["value"]).map_err(|e| e.to_string())
    }
}
impl manager_flow::Providers for Events {
    fn process(
        &mut self,
        m: &mut [u8; 0x3510],
        h: &mut [u8; 0x170],
        s: &mut [u8; 0x1352],
    ) -> Result<(), String> {
        self.stage("process", m, h, Some(s))
    }
    fn post(&mut self, m: &mut [u8; 0x3510], h: &mut [u8; 0x170]) -> Result<(), String> {
        self.stage("post", m, h, None)
    }
    fn telemetry(
        &mut self,
        k: Telemetry,
        m: &mut [u8; 0x3510],
        h: &[u8; 0x170],
        s: &mut [u8; 0x1352],
    ) -> Result<(), String> {
        let mut history = *h;
        self.stage(
            match k {
                Telemetry::General => "general",
                Telemetry::Window => "window",
                Telemetry::Smoothing => "smoothing",
            },
            m,
            &mut history,
            Some(s),
        )?;
        if history != *h {
            return Err("telemetry mutated pen history".into());
        }
        Ok(())
    }
    fn end_clock(&mut self) -> Result<(), String> {
        self.next("end_clock")?;
        Ok(())
    }
    fn persist_history(&mut self, d: &[u8; 241]) -> Result<(), String> {
        if self.next("persist")?["data"] != hex(d) {
            return Err("persisted history differs".into());
        }
        Ok(())
    }
}
fn run(q: &Value, bundle: Option<&duo2_pen_core::calibration_bundle::Bundle>) -> Result<Value, E> {
    let mut state = manager_flow::State {
        window: duo2_pen_core::manager_window::WindowState {
            manager: bytes(&q["manager"])?,
            feedback: bytes(&q["feedback"])?,
            feedback_initialized: get(&q["initialized"])?,
            feedback_address: get(&q["feedback_address"])?,
        },
        history: bytes(&q["history"])?,
        previous_timestamp: get(&q["previous"])?,
        random_initialized: get(&q["random_initialized"])?,
        previous_debug_identity: get(&q["debug_identity"])?,
    };
    let table: [[u8; 8]; 49] = get::<Vec<[u8; 8]>>(&q["table"])?
        .try_into()
        .map_err(|_| "invalid vendor table")?;
    let report = duo2_pen_core::manager_report::ReportConfig {
        pi: f64::from_bits(get(&q["pi"])?),
        axis_order: get(&q["axis_order"])?,
        flip: get(&q["flip"])?,
        swap: get(&q["swap"])?,
        dimensions: get(&q["dimensions"])?,
    };
    let routing = duo2_pen_core::manager_report::Routing {
        enabled: get(&q["routing"])?,
        gap: get(&q["gap"])?,
        boundary_width: get(&q["width"])?,
        left: get(&q["left"])?,
        fold: get(&q["fold"])?,
        relative: get(&q["relative_routing"])?,
    };
    let feedback = duo2_pen_core::feedback::Config {
        manager_initialized: get(&q["manager_initialized"])?,
        configuration_initialized: get(&q["configuration_initialized"])?,
        manager_bytes: get(&q["manager_bytes"])?,
        flag: get(&q["flag"])?,
    };
    let cfg = manager_flow::Config {
        unsigned_time: get(&q["unsigned"])?,
        relative_time: get(&q["relative"])?,
        vendors: &table,
        border_defaults: bytes(&q["border_defaults"])?,
        report: &report,
        routing: &routing,
        feedback: &feedback,
    };
    let mut events = Events {
        items: get(&q["events"])?,
        used: 0,
        random: get(&q["random_available"])?,
    };
    let mut source = bytes(&q["source"])?;
    let result = if let Some(bundle) = bundle {
        let object = bundle.manifest["manager"]
            .as_u64()
            .ok_or("missing manager")?;
        let address = 0x100000000;
        let data = state.window.manager;
        let input = source;
        let fb = state.window.feedback;
        let view = duo2_pen_core::calibration_memory::View {
            memory: &bundle.memory,
            overlays: vec![
                duo2_pen_core::calibration_memory::Overlay {
                    address: object,
                    bytes: &data,
                },
                duo2_pen_core::calibration_memory::Overlay {
                    address,
                    bytes: &input,
                },
                duo2_pen_core::calibration_memory::Overlay {
                    address: state.window.feedback_address,
                    bytes: &fb,
                },
            ],
        };
        let enabled = get(&q["enabled"])?;
        duo2_pen_core::calibration_manager::with_config(
            &view,
            object,
            address,
            state.window.feedback_address,
            |cfg| state.run(&mut source, enabled, cfg, &mut events),
        )
    } else {
        state.run(&mut source, get(&q["enabled"])?, &cfg, &mut events)
    };
    let (value, mut error) = match result {
        Ok(v) => (Some(v), None),
        Err(e) => (None, Some(e)),
    };
    if error.is_none() && events.used != events.items.len() {
        error = Some("unconsumed manager events".into());
    }
    Ok(
        json!({"ok":{"manager":hex(&state.window.manager),"history":hex(&state.history),"feedback":hex(&state.window.feedback),"source":hex(&source),"initialized":state.window.feedback_initialized,"previous":state.previous_timestamp,"random_initialized":state.random_initialized,"debug_identity":state.previous_debug_identity,"value":value,"error":error}}),
    )
}
fn main() -> Result<(), E> {
    let args: Vec<String> = std::env::args().collect();
    let bundle = args
        .iter()
        .position(|s| s == "--calibration")
        .map(|i| {
            duo2_pen_core::calibration_bundle::Bundle::load(std::path::Path::new(
                args.get(i + 1).ok_or("missing calibration path")?,
            ))
        })
        .transpose()?;
    let stream = args.iter().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q, bundle.as_ref()) {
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
