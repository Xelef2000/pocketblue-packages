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
fn window(q: &Value) -> Result<duo2_pen_core::magnitude_free::Window, E> {
    Ok(duo2_pen_core::magnitude_free::Window {
        index: get(&q["index"])?,
        raw: bytes(&q["raw"])?,
        powers: get(&q["powers"])?,
        blocked: get(&q["blocked"])?,
    })
}
struct CompensationEvents<'a> {
    events: &'a [Value],
    used: usize,
    need: Option<Value>,
}
impl duo2_pen_core::magnitude_blocked::Compensator for CompensationEvents<'_> {
    fn apply(
        &mut self,
        data: &mut [u8; 0x5b7],
        out: &mut u32,
        request: duo2_pen_core::magnitude_blocked::CompensationRequest,
    ) -> Result<u8, String> {
        let req = json!({"axis":request.axis,"antenna":request.antenna,"which":request.which,"local":request.local});
        let Some(event) = self.events.get(self.used) else {
            self.need = Some(json!({"request":req,"data":hex(data),"out":out}));
            return Err("compensation provider required".into());
        };
        if event["request"] != req || event["input"].as_u64() != Some(u64::from(*out)) {
            return Err("compensation provider order mismatch".into());
        }
        self.used += 1;
        *data = bytes(&event["data"]).map_err(|e| e.to_string())?;
        *out = get(&event["out"]).map_err(|e| e.to_string())?;
        if let Some(error) = event["error"].as_str() {
            return Err(error.into());
        }
        get(&event["code"]).map_err(|e| e.to_string())
    }
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::magnitude_compensation::*;
    if q["op"] == "flow" {
        use duo2_pen_core::magnitude_flow::{Calibration, Input as FlowInput};
        let flags: Vec<Vec<bool>> = get(&q["flags"])?;
        if flags.len() != 2 || flags.iter().any(|v| v.len() != 262) {
            return Err("invalid magnitude mask shape".into());
        }
        let source: [u8; 0x68] = bytes(&q["source"])?;
        let raw = bytes(&q["raw"])?;
        let jnr: [u8; 64] = bytes(&q["jnr"])?;
        let input = FlowInput {
            source,
            raw,
            jnr,
            flags: [
                flags[0].as_slice().try_into()?,
                flags[1].as_slice().try_into()?,
            ],
            bounds: get(&q["bounds"])?,
            noise: get(&q["noise"])?,
            powers: get(&q["powers"])?,
        };
        let c = &q["calibration"];
        let calibration = Calibration {
            lookup_present: get(&c["lookup_present"])?,
            indices: get(&c["indices"])?,
            axis_lookup: get(&c["axis_lookup"])?,
            sigma: get(&c["sigma"])?,
            peak_policy: get(&c["peak_policy"])?,
            regions: get(&c["regions"])?,
            selected_region: get(&c["selected_region"])?,
            edge_gain: f32::from_bits(get(&c["edge_gain"])?),
            threshold_base: get(&c["threshold_base"])?,
            minimum_multiplier: get(&c["minimum_multiplier"])?,
            radius: get(&c["radius"])?,
            power_indices: get(&c["power_indices"])?,
            compensation_thresholds: get(&c["compensation_thresholds"])?,
            compensation: Input {
                mode: source[0x41],
                axis: 0,
                antenna: 0,
                which: 0,
                local: false,
                shift: get(&c["shift"])?,
                selections: get(&c["selections"])?,
                jnr: jnr[..48].try_into()?,
                raw,
                sigma: 0,
                free: false,
                powers: [0; 2],
                jnr_threshold: 0,
                local_multiplier: get(&c["local_multiplier"])?,
            },
        };
        let mut data = bytes(&q["data"])?;
        let mut out = bytes(&q["out"])?;
        let error =
            duo2_pen_core::magnitude_flow::run(&mut data, &mut out, &input, &calibration).err();
        return Ok(json!({"ok":{"data":hex(&data),"out":hex(&out),"error":error}}));
    }

    if q["op"] == "search_blocked" {
        use duo2_pen_core::magnitude_blocked::*;
        let mut data = bytes(&q["data"])?;
        let mut work = bytes(&q["work"])?;
        let mut state = get(&q["state"])?;
        let mut scratch = get(&q["scratch"])?;
        let input = SearchInput {
            mode: get(&q["mode"])?,
            indices: get(&q["indices"])?,
            masks: get(&q["masks"])?,
            noise_enabled: get(&q["noise_enabled"])?,
            sigma: get(&q["sigma"])?,
            powers: get(&q["powers"])?,
            noise: get(&q["noise"])?,
            starts: get(&q["starts"])?,
            peaks: get(&q["peaks"])?,
        };
        let mut provider = CompensationEvents {
            events: q["events"]
                .as_array()
                .ok_or("missing compensation events")?,
            used: 0,
            need: None,
        };
        let (value, error) = match search(
            &mut data,
            &mut work,
            &mut state,
            &mut scratch,
            &input,
            &mut provider,
        ) {
            Ok(v) => (Some(u32::from(v)), None),
            Err(e) => (None, Some(e)),
        };
        if let Some(need) = provider.need {
            return Ok(json!({"need":need}));
        }
        return Ok(
            json!({"ok":{"data":hex(&data),"work":hex(&work),"state":state,"scratch":scratch,"value":value,"error":error,"events_used":provider.used}}),
        );
    }

    if q["op"] == "search_free" {
        use duo2_pen_core::magnitude_free::*;
        let mut work = bytes(&q["work"])?;
        let mut state = get(&q["state"])?;
        let input = SearchInput {
            windows: [
                [window(&q["windows"][0][0])?, window(&q["windows"][0][1])?],
                [window(&q["windows"][1][0])?, window(&q["windows"][1][1])?],
            ],
            sigma: get(&q["sigma"])?,
            bounds: get(&q["bounds"])?,
        };
        let (value, error) = match search(
            &bytes(&q["data"])?,
            &mut work,
            &mut state,
            get(&q["axis"])?,
            &input,
        ) {
            Ok(v) => (Some(u32::from(v)), None),
            Err(e) => (None, Some(e)),
        };
        return Ok(json!({"ok":{"work":hex(&work),"state":state,"value":value,"error":error}}));
    }
    if q["op"] == "process_free" || q["op"] == "process_blocked" {
        use duo2_pen_core::magnitude_free::*;
        let input = DecisionInput {
            windows: [window(&q["windows"][0])?, window(&q["windows"][1])?],
            sigma: get(&q["sigma"])?,
            axis: get(&q["axis"])?,
            primary: get(&q["primary"])?,
            ring: get(&q["ring"])?,
            retain: get(&q["retain"])?,
            mode: get(&q["mode"])?,
            minimum: get(&q["minimum"])?,
            minimum_multiplier: get(&q["minimum_multiplier"])?,
            radius: get(&q["radius"])?,
        };
        let result = if q["op"] == "process_blocked" {
            duo2_pen_core::magnitude_blocked::process(
                &bytes(&q["data"])?,
                &bytes(&q["work"])?,
                &input,
            )
        } else {
            process(&bytes(&q["data"])?, &bytes(&q["work"])?, &input)
        };
        return Ok(match result {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e}),
        });
    }

    use duo2_pen_core::magnitude_helpers::*;
    if q["op"] == "attributes" {
        return Ok(match attributes(get(&q["bit"])?, get(&q["mode"])?) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e}),
        });
    }
    if q["op"] == "noise" || q["op"] == "local" {
        let mut data = bytes(&q["data"])?;
        if q["op"] == "noise" {
            clear_noise(&mut data, get(&q["noise"])?, get(&q["sigma"])?);
        } else {
            clear_local(
                &mut data,
                get(&q["free"])?,
                get(&q["powers"])?,
                get(&q["sigma"])?,
            );
        }
        return Ok(json!({"ok":{"data":hex(&data)}}));
    }
    if q["op"] == "accumulate" {
        let mut state = Accumulator {
            real: get(&q["real"])?,
            imag: get(&q["imag"])?,
            maximum: get(&q["maximum"])?,
            antenna: get(&q["antenna"])?,
        };
        let error = accumulate(
            &mut state,
            &bytes(&q["raw"])?,
            &get(&q["powers"])?,
            get(&q["which"])?,
            get(&q["index"])?,
        )
        .err();
        return Ok(
            json!({"ok":{"real":state.real,"imag":state.imag,"maximum":state.maximum,"antenna":state.antenna,"error":error}}),
        );
    }

    if q["op"] == "threshold" {
        let regions: Vec<[u8; 4]> = get(&q["regions"])?;
        return Ok(
            match threshold(
                &bytes(&q["raw"])?,
                get(&q["window"])?,
                get(&q["axis"])?,
                &regions,
                get(&q["selected"])?,
                f32::from_bits(get(&q["gain"])?),
                get(&q["base"])?,
            ) {
                Ok(value) => json!({"ok":value}),
                Err(e) => json!({"error":e}),
            },
        );
    }
    let mut data = bytes(&q["data"])?;
    let mut out = get(&q["out"])?;
    let input = Input {
        mode: get(&q["mode"])?,
        axis: get(&q["axis"])?,
        antenna: get(&q["antenna"])?,
        which: get(&q["which"])?,
        local: get(&q["local"])?,
        shift: get(&q["shift"])?,
        selections: get(&q["selections"])?,
        jnr: bytes(&q["jnr"])?,
        raw: bytes(&q["raw"])?,
        sigma: get(&q["sigma"])?,
        free: get(&q["free"])?,
        powers: get(&q["powers"])?,
        jnr_threshold: get(&q["jnr_threshold"])?,
        local_multiplier: get(&q["local_multiplier"])?,
    };
    let result = compensate(&mut data, &mut out, &input);
    let (value, error) = match result {
        Ok(v) => (Some(v), None),
        Err(e) => (None, Some(e)),
    };
    Ok(json!({"ok":{"data":hex(&data),"out":out,"value":value,"error":error}}))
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
