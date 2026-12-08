//! Native interpolation, smoothing, border, suspension and report generation.
//! A fixed token arena preserves report identity across all retained queues.
use crate::{border, outbound, scheduling, smoothing_flow, snapshot::*, support_state};
use std::collections::BTreeSet;
pub struct Pipeline {
    pub arena: border::Flow,
    pub interpolation: scheduling::Flow,
    pub smoothing: smoothing_flow::State,
    pub suspension: support_state::Suspension,
    pub outbound: outbound::Manager,
    /// Stable sorted arena keys; pending queues use indices into this array.
    pub tokens: Vec<u64>,
}
pub struct Input<'a> {
    pub head: u64,
    pub noisy_mode: u32,
    pub acquisition: u32,
    pub bounds: [i32; 4],
    pub enabled: bool,
    pub current: &'a [u8; 0xc8],
    pub smoothing: &'a smoothing_flow::Config<'a>,
}
impl Pipeline {
    fn chain(&self, mut head: u64) -> Result<Vec<usize>, String> {
        let mut seen = BTreeSet::new();
        let mut out = Vec::new();
        while head != 0 {
            if out.len() >= 4096 || !seen.insert(head) {
                return Err("invalid report pipeline chain".into());
            }
            let id = self
                .tokens
                .binary_search(&head)
                .map_err(|_| "report token outside arena")?;
            out.push(id);
            head = self
                .arena
                .nodes
                .get(&head)
                .ok_or("report token outside arena")?
                .next;
        }
        Ok(out)
    }
    fn link(&mut self, chain: &[usize]) -> Result<u64, String> {
        for (i, &id) in chain.iter().enumerate() {
            let token = *self.tokens.get(id).ok_or("report index outside arena")?;
            let next = chain
                .get(i + 1)
                .map(|id| {
                    self.tokens
                        .get(*id)
                        .copied()
                        .ok_or("report index outside arena")
                })
                .transpose()?
                .unwrap_or(0);
            let node = self
                .arena
                .nodes
                .get_mut(&token)
                .ok_or("report token outside arena")?;
            node.next = next;
            put64(&mut node.data, 0x18, next);
        }
        Ok(chain.first().map(|id| self.tokens[*id]).unwrap_or(0))
    }
    fn free(&mut self, ids: &[usize]) -> Result<(), String> {
        for &id in ids {
            let token = *self
                .tokens
                .get(id)
                .ok_or("freed report index outside arena")?;
            let node = self
                .arena
                .nodes
                .get_mut(&token)
                .ok_or("freed report token outside arena")?;
            node.next = self.arena.free_head;
            put64(&mut node.data, 0x18, node.next);
            self.arena.free_head = token;
        }
        Ok(())
    }
    fn reports(&self) -> Vec<[u8; 0xc8]> {
        self.tokens
            .iter()
            .map(|token| {
                let mut data = self.arena.nodes[token].data;
                data[0x18..0x20].fill(0);
                data
            })
            .collect()
    }
    fn store(&mut self, reports: &[[u8; 0xc8]]) {
        for (&token, report) in self.tokens.iter().zip(reports) {
            let node = self.arena.nodes.get_mut(&token).unwrap();
            node.data = *report;
            put64(&mut node.data, 0x18, node.next);
        }
    }
    /// Release retained reports in the reference reset order.
    pub fn reset(&mut self) -> Result<(), String> {
        let count = usize::from(self.arena.data[0x25]);
        if count > 2 {
            return Err("Unbounded buffered border reports".into());
        }
        let border: Vec<usize> = [self.arena.first, self.arena.second][..count]
            .iter()
            .map(|token| {
                self.tokens
                    .binary_search(token)
                    .map_err(|_| "missing retained border report".to_string())
            })
            .collect::<Result<_, _>>()?;
        // Validate ownership before changing any links.
        let mut retained = BTreeSet::new();
        for &id in border
            .iter()
            .chain(&self.interpolation.pending)
            .chain(&self.suspension.pending)
        {
            if id >= self.tokens.len() || !retained.insert(id) {
                return Err("overlapping retained report ownership".into());
            }
        }
        for id in self.chain(self.arena.free_head)? {
            if retained.contains(&id) {
                return Err("retained report already free".into());
            }
        }
        self.free(&border)?;
        crate::reset::border(&mut self.arena.data);
        self.interpolation.reset_buffers();
        let freed = std::mem::take(&mut self.interpolation.freed);
        self.free(&freed)?;
        crate::reset::smoothing((&mut self.smoothing.data[..0x250]).try_into().unwrap());
        self.smoothing.angles = std::array::from_fn(|_| crate::angles::Smoother::default());
        self.smoothing.kalman = Some(crate::kalman::Kalman::default());
        let pending = std::mem::take(&mut self.suspension.pending);
        self.free(&pending)?;
        Ok(())
    }
    pub fn run(
        &mut self,
        output: &mut [u8; 0x1d0],
        input: &Input<'_>,
        clock: impl FnMut() -> Result<i64, String>,
    ) -> Result<(), String> {
        if self.tokens.is_empty()
            || self.tokens.len() > 4096
            || self.tokens[0] == 0
            || !self.tokens.windows(2).all(|p| p[0] < p[1])
            || self.tokens.len() != self.arena.nodes.len()
            || !self.tokens.iter().all(|v| self.arena.nodes.contains_key(v))
        {
            return Err("invalid fixed report arena".into());
        }
        let incoming = self.chain(input.head)?;
        let mut reports = self.reports();
        let mut short: Vec<[u8; 0xc0]> = reports
            .iter()
            .map(|r| r[..0xc0].try_into().unwrap())
            .collect();
        let interpolated =
            self.interpolation
                .push(&mut short, &incoming, input.noisy_mode, input.bounds, clock);
        for (report, updated) in reports.iter_mut().zip(short) {
            report[..0xc0].copy_from_slice(&updated);
        }
        self.store(&reports);
        let freed = std::mem::take(&mut self.interpolation.freed);
        self.free(&freed)?;
        let pending = self.interpolation.pending.clone();
        self.link(&pending)?;
        let interpolated = interpolated?;
        let mut aux: [u8; 0x2e] = output[0x190..0x1be].try_into().unwrap();
        let result = smoothing_flow::run(
            &mut self.smoothing,
            &mut reports,
            &interpolated,
            &mut aux,
            input.smoothing,
        );
        self.store(&reports);
        output[0x190..0x1be].copy_from_slice(&aux);
        result?;
        let head = self.link(&interpolated)?;
        let head = self.arena.update(head, input.acquisition, input.bounds)?;
        let arriving = self.chain(head)?;
        let old = self.suspension.pending.clone();
        if old.iter().any(|id| arriving.contains(id)) {
            return Err("overlapping suspension report chains".into());
        }
        let combined: Vec<usize> = old.iter().chain(&arriving).copied().collect();
        let mut reports = self.reports();
        let mut suspended: Vec<_> = reports
            .iter()
            .map(|r| support_state::SuspendedReport {
                window: u32at(r, 0x98),
                category: u32at(r, 0xa8),
            })
            .collect();
        let result = self.suspension.update(&mut suspended, &arriving);
        for (report, updated) in reports.iter_mut().zip(suspended) {
            put32(report, 0x98, updated.window);
        }
        self.store(&reports);
        if !arriving.is_empty() {
            self.link(&combined)?;
        }
        let (ready, first) = result?;
        let pending = if let Some(first) = first {
            let start = combined
                .iter()
                .position(|id| *id == first)
                .ok_or("missing pending report")?;
            combined[start..].to_vec()
        } else {
            Vec::new()
        };
        let (out, freed) = self.outbound.update(
            *output,
            &reports,
            &ready,
            &pending,
            input.current,
            input.enabled,
        )?;
        *output = out;
        self.free(&freed)?;
        Ok(())
    }
}
