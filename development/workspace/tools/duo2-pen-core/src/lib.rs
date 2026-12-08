//! Bounded pen-processing components. No embedded calibration or device I/O.
#![forbid(unsafe_code)]
pub mod angles;
pub mod blackprint;
pub mod border;
pub mod centroid;
pub mod correction;
pub mod digital;
pub mod entry;
pub mod feature_flow;
pub mod features;
pub mod framing;
pub mod geometry;
pub mod history;
pub mod hover;
pub mod identity;
pub mod ink_flow;
pub mod ink_support;
pub mod interpolation;
pub mod kalman;
pub mod legacy;
pub mod manager_report;
pub mod manager_window;
pub mod outbound;
pub mod position;
pub mod position_flow;
pub mod pre_solver;
pub mod prediction;
pub mod pressure;
pub mod process_state;
pub mod recent;
pub mod report_interpolation;
pub mod reset;
pub mod scheduling;
pub mod sections;
pub mod selection;
pub mod signal;
pub mod signal_clean;
mod snapshot;
pub mod solver_transfer;
pub mod speed;
pub mod stage_io;
pub mod support_state;
pub mod tilt_flow;
pub mod tip;
pub mod track;
pub mod track_input;
pub mod transition_correction;
pub mod z_distance;
pub mod zero_force;
use serde_json::Value;
use std::collections::HashMap;

type Result<T> = std::result::Result<T, String>;
const LIMIT: usize = 100_000;
const FEATURE_BASE: u64 = u64::MAX - 4095;

#[derive(Clone, Copy)]
enum Cond {
    Mi,
    Pl,
    Eq,
    Ne,
}
impl Cond {
    fn parse(v: &Value) -> Result<Self> {
        match v.as_str() {
            Some("mi") => Ok(Self::Mi),
            Some("pl") => Ok(Self::Pl),
            Some("eq") => Ok(Self::Eq),
            Some("ne") => Ok(Self::Ne),
            _ => Err("unsupported condition".into()),
        }
    }
    fn test(self, n: bool, z: bool) -> bool {
        match self {
            Self::Mi => n,
            Self::Pl => !n,
            Self::Eq => z,
            Self::Ne => !z,
        }
    }
}
enum Op {
    Save(Vec<usize>, i64),
    Restore(Vec<usize>, i64),
    Literal(usize, u64),
    Insert(usize, u64, u64),
    Copy(usize, usize, u64),
    Feature(usize, usize, u64, Option<(usize, i64)>),
    Lookup(usize, usize, Option<usize>, u32, i64, bool),
    Add(usize, usize, i64, u64),
    Shift(usize, usize, u32, u64),
    Missing(usize),
    Compare(usize, usize),
    Sum(usize, usize, usize),
    Bit(usize, Cond),
    Select(usize, usize, usize, Cond),
    Branch(Cond, usize),
    Jump(usize),
    Return(usize),
}
pub struct Program {
    ops: Vec<Op>,
    constants: HashMap<u64, u64>,
    registers: usize,
    zero: usize,
    feature_base: usize,
}
fn uint(v: &Value) -> Result<u64> {
    v.as_u64().ok_or("expected unsigned word".into())
}
fn signed(v: &Value) -> Result<i64> {
    v.as_i64().ok_or("expected signed offset".into())
}
fn mask(v: &Value) -> Result<u64> {
    match uint(v)? {
        32 => Ok(u32::MAX as u64),
        64 => Ok(u64::MAX),
        _ => Err("unsupported word width".into()),
    }
}
fn reg(v: &Value, names: &mut HashMap<String, usize>) -> Result<usize> {
    let name = v.as_str().ok_or("expected register name")?;
    if name.len() > 32 || name.is_empty() {
        return Err("invalid register name".into());
    }
    if let Some(i) = names.get(name) {
        return Ok(*i);
    }
    if names.len() >= 256 {
        return Err("register bound exceeded".into());
    }
    let i = names.len();
    names.insert(name.into(), i);
    Ok(i)
}
fn get(regs: &[Option<u64>], r: usize) -> Result<u64> {
    regs[r].ok_or("uninitialized register".into())
}
fn offset(base: u64, delta: i64) -> Result<u64> {
    base.checked_add_signed(delta)
        .ok_or("address overflow".into())
}

impl Program {
    /// Compile the private lowered operations into checked, typed operations.
    pub fn from_json(value: &Value) -> Result<Self> {
        let input = value["operations"].as_array().ok_or("missing operations")?;
        if input.is_empty() || input.len() > LIMIT {
            return Err("invalid operation count".into());
        }
        let mut names = HashMap::new();
        let zero = reg(&Value::from("zero"), &mut names)?;
        let feature_base = reg(&Value::from("r0"), &mut names)?;
        let mut ops = Vec::with_capacity(input.len());
        for raw in input {
            let a = raw.as_array().ok_or("operation must be array")?;
            let tag = a
                .first()
                .and_then(Value::as_str)
                .ok_or("missing operation tag")?;
            let arity = match tag {
                "save" | "restore" | "literal" | "missing_compare" | "compare" | "select_bit"
                | "branch" => match tag {
                    "missing_compare" => 2,
                    _ => 3,
                },
                "insert_bits" | "copy" | "sum" => 4,
                "feature" => 6,
                "lookup" => 7,
                "integer_add" | "integer_shift" | "select" => 5,
                "jump" | "return" => 2,
                _ => return Err("unsupported operation".into()),
            };
            if a.len() != arity {
                return Err("invalid operation arity".into());
            }
            let target = |v: &Value| -> Result<usize> {
                let n = usize::try_from(uint(v)?).map_err(|_| "target overflow")?;
                if n >= input.len() {
                    Err("branch outside program".into())
                } else {
                    Ok(n)
                }
            };
            let op = match tag {
                "save" | "restore" => {
                    let regs = a[1].as_array().ok_or("invalid register list")?;
                    if regs.len() > 256 {
                        return Err("save bound exceeded".into());
                    }
                    let rs = regs
                        .iter()
                        .map(|v| reg(v, &mut names))
                        .collect::<Result<Vec<_>>>()?;
                    let at = signed(&a[2])?;
                    at.checked_add(8 * rs.len() as i64)
                        .ok_or("save offset overflow")?;
                    if tag == "save" {
                        Op::Save(rs, at)
                    } else {
                        Op::Restore(rs, at)
                    }
                }
                "literal" => Op::Literal(reg(&a[1], &mut names)?, uint(&a[2])?),
                "insert_bits" => Op::Insert(reg(&a[1], &mut names)?, uint(&a[2])?, uint(&a[3])?),
                "copy" => Op::Copy(
                    reg(&a[1], &mut names)?,
                    reg(&a[2], &mut names)?,
                    mask(&a[3])?,
                ),
                "feature" => {
                    let i = uint(&a[2])?;
                    if i >= 25 {
                        return Err("feature outside vector".into());
                    }
                    Op::Feature(
                        reg(&a[1], &mut names)?,
                        i as usize,
                        mask(&a[3])?,
                        if a[4].is_null() {
                            None
                        } else {
                            Some((reg(&a[4], &mut names)?, signed(&a[5])?))
                        },
                    )
                }
                "lookup" => {
                    let shift = uint(&a[4])?;
                    if shift >= 64 {
                        return Err("invalid shift".into());
                    }
                    Op::Lookup(
                        reg(&a[1], &mut names)?,
                        reg(&a[2], &mut names)?,
                        if a[3].is_null() {
                            None
                        } else {
                            Some(reg(&a[3], &mut names)?)
                        },
                        shift as u32,
                        signed(&a[5])?,
                        a[6].as_bool().ok_or("invalid writeback")?,
                    )
                }
                "integer_add" => Op::Add(
                    reg(&a[1], &mut names)?,
                    reg(&a[2], &mut names)?,
                    signed(&a[3])?,
                    mask(&a[4])?,
                ),
                "integer_shift" => {
                    let n = uint(&a[3])?;
                    if n >= 64 {
                        return Err("invalid shift".into());
                    }
                    Op::Shift(
                        reg(&a[1], &mut names)?,
                        reg(&a[2], &mut names)?,
                        n as u32,
                        mask(&a[4])?,
                    )
                }
                "missing_compare" => Op::Missing(reg(&a[1], &mut names)?),
                "compare" => Op::Compare(reg(&a[1], &mut names)?, reg(&a[2], &mut names)?),
                "sum" => Op::Sum(
                    reg(&a[1], &mut names)?,
                    reg(&a[2], &mut names)?,
                    reg(&a[3], &mut names)?,
                ),
                "select_bit" => Op::Bit(reg(&a[1], &mut names)?, Cond::parse(&a[2])?),
                "select" => Op::Select(
                    reg(&a[1], &mut names)?,
                    reg(&a[2], &mut names)?,
                    reg(&a[3], &mut names)?,
                    Cond::parse(&a[4])?,
                ),
                "branch" => Op::Branch(Cond::parse(&a[1])?, target(&a[2])?),
                "jump" => Op::Jump(target(&a[1])?),
                "return" => Op::Return(reg(&a[1], &mut names)?),
                _ => unreachable!(),
            };
            ops.push(op);
        }
        let constants_input = value["constants"].as_array().ok_or("missing constants")?;
        if constants_input.len() > LIMIT {
            return Err("constant bound exceeded".into());
        }
        let mut constants = HashMap::new();
        for row in constants_input {
            let pair = row.as_array().ok_or("invalid constant")?;
            if pair.len() != 2 {
                return Err("invalid constant pair".into());
            }
            if constants.insert(uint(&pair[0])?, uint(&pair[1])?).is_some() {
                return Err("duplicate constant".into());
            }
        }
        Ok(Self {
            ops,
            constants,
            registers: names.len(),
            zero,
            feature_base,
        })
    }

    /// Evaluate exactly 25 raw binary64/missing-tag words. Addition is ordered.
    pub fn evaluate(&self, features: &[u64; 25]) -> Result<u64> {
        let mut regs = vec![None; self.registers];
        regs[self.zero] = Some(0);
        regs[self.feature_base] = Some(FEATURE_BASE);
        let mut saved = HashMap::new();
        let (mut n, mut z) = (false, false);
        let mut pc = 0;
        for _ in 0..LIMIT {
            let op = self.ops.get(pc).ok_or("execution escaped program")?;
            match op {
                Op::Save(rs, at) => {
                    for (j, r) in rs.iter().enumerate() {
                        saved.insert(at + 8 * j as i64, regs[*r].unwrap_or(0));
                    }
                }
                Op::Restore(rs, at) => {
                    for (j, r) in rs.iter().enumerate() {
                        regs[*r] = Some(
                            *saved
                                .get(&(at + 8 * j as i64))
                                .ok_or("uninitialized save slot")?,
                        );
                    }
                }
                Op::Literal(d, v) => regs[*d] = Some(*v),
                Op::Insert(d, m, v) => regs[*d] = Some((get(&regs, *d)? & m) | v),
                Op::Copy(d, s, m) => regs[*d] = Some(get(&regs, *s)? & m),
                Op::Feature(d, i, m, wb) => {
                    regs[*d] = Some(features[*i] & m);
                    if let Some((r, delta)) = wb {
                        regs[*r] = Some(offset(get(&regs, *r)?, *delta)?);
                    }
                }
                Op::Lookup(d, b, i, shift, delta, wb) => {
                    let index = if let Some(r) = i {
                        let v = get(&regs, *r)?;
                        if v > u64::MAX >> shift {
                            return Err("address overflow".into());
                        }
                        v << shift
                    } else {
                        0
                    };
                    let address = offset(get(&regs, *b)?, *delta)?
                        .checked_add(index)
                        .ok_or("address overflow")?;
                    regs[*d] = Some(
                        *self
                            .constants
                            .get(&address)
                            .ok_or("unproved constant access")?,
                    );
                    if *wb {
                        regs[*b] = Some(address)
                    }
                }
                Op::Add(d, s, i, m) => regs[*d] = Some(get(&regs, *s)?.wrapping_add(*i as u64) & m),
                Op::Shift(d, s, i, m) => regs[*d] = Some((get(&regs, *s)? << i) & m),
                Op::Missing(r) => {
                    let v = (get(&regs, *r)? as u32).wrapping_add(1);
                    n = v & 0x80000000 != 0;
                    z = v == 0;
                }
                Op::Compare(a, b) => {
                    let a = f64::from_bits(get(&regs, *a)?);
                    let b = f64::from_bits(get(&regs, *b)?);
                    n = a < b;
                    z = a == b;
                }
                Op::Sum(d, a, b) => {
                    let a = f64::from_bits(get(&regs, *a)?);
                    let b = f64::from_bits(get(&regs, *b)?);
                    if !a.is_finite() || !b.is_finite() {
                        return Err("nonfinite model addition".into());
                    }
                    regs[*d] = Some((a + b).to_bits());
                }
                Op::Bit(d, c) => regs[*d] = Some(c.test(n, z) as u64),
                Op::Select(d, a, b, c) => {
                    regs[*d] = Some(get(&regs, if c.test(n, z) { *a } else { *b })?)
                }
                Op::Branch(c, to) => {
                    if c.test(n, z) {
                        pc = *to;
                        continue;
                    }
                }
                Op::Jump(to) => {
                    pc = *to;
                    continue;
                }
                Op::Return(r) => return get(&regs, *r),
            }
            pc += 1;
        }
        Err("execution bound exceeded".into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    fn p(ops: Value) -> Program {
        Program::from_json(&json!({"operations":ops,"constants":[]})).unwrap()
    }
    #[test]
    fn preserves_addition_order() {
        let x = p(json!([
            ["literal", "a", 1e16_f64.to_bits()],
            ["literal", "b", (-1e16_f64).to_bits()],
            ["sum", "c", "a", "b"],
            ["literal", "d", 1f64.to_bits()],
            ["sum", "c", "c", "d"],
            ["return", "c"]
        ]));
        assert_eq!(x.evaluate(&[0; 25]).unwrap(), 1f64.to_bits());
    }
    #[test]
    fn rejects_bounds_and_uninitialized() {
        assert!(Program::from_json(&json!({"operations":[["jump",1]],"constants":[]})).is_err());
        assert!(p(json!([["return", "unset"]])).evaluate(&[0; 25]).is_err());
        assert!(p(json!([["jump", 0]])).evaluate(&[0; 25]).is_err());
    }
    #[test]
    fn missing_tag_is_not_nan() {
        let x = p(json!([
            ["feature", "x", 0, 32, null, 0],
            ["missing_compare", "x"],
            ["select_bit", "r", "eq"],
            ["return", "r"]
        ]));
        let mut f = [0; 25];
        f[0] = 0x3ff00000ffffffff;
        assert_eq!(x.evaluate(&f).unwrap(), 1);
        f[0] = f64::NAN.to_bits();
        assert_eq!(x.evaluate(&f).unwrap(), 0);
    }
}

pub mod feedback;

pub mod process_flow;

pub mod linux_events;
pub mod linux_pen;

pub mod magnitude_compensation;

pub mod magnitude_helpers;

pub mod magnitude_free;

pub mod magnitude_blocked;

pub mod magnitude_flow;

pub mod power_assembly;

pub mod analog_zero;

pub mod beacon_transfer;

pub mod beacon_flow;

pub mod analog_pressure;

pub mod pressure_flow;

pub mod filter_flow;

pub mod smoothing_flow;

pub mod report_pipeline;

pub mod post_flow;

pub mod post_runtime;

pub mod process_runtime;

pub mod manager_flow;
pub mod native_pipeline;

pub mod calibration_manager;
pub mod calibration_memory;
pub mod calibration_position;
pub mod calibration_post;

pub mod calibration_bindings;
pub mod calibration_bundle;
