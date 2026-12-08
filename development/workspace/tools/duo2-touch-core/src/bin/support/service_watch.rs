//! Bound service checks without blocking the input reader on systemctl.
use std::{
    io,
    process::{Child, Command},
    time::{Duration, Instant},
};

pub struct ServiceWatch {
    unit: &'static str,
    pending: Option<(Child, Instant, bool)>,
    uncertain_since: Option<Instant>,
    last: Instant,
}
impl ServiceWatch {
    pub fn new(unit: &'static str) -> Self {
        Self {
            unit,
            pending: None,
            uncertain_since: None,
            last: Instant::now(),
        }
    }
    /// False means health is unknown: callers must release contacts and drain
    /// input without emitting until a successful check restores confidence.
    pub fn poll(&mut self) -> io::Result<bool> {
        if let Some((child, started, expired)) = &mut self.pending {
            if let Some(status) = child.try_wait()? {
                let expired = *expired;
                self.pending = None;
                if !expired {
                    if !status.success() {
                        return Err(io::Error::other(
                            "Pen service stopped during touch emission",
                        ));
                    }
                    if self.uncertain_since.take().is_some() {
                        eprintln!("Pen service health recovered; resuming touch emission");
                    }
                }
            } else if !*expired && started.elapsed() > Duration::from_secs(2) {
                // A slow systemd reply is not evidence that pen has stopped.
                // Kill once, reap on a later poll, and keep the input loop live.
                self.uncertain_since.get_or_insert(Instant::now());
                eprintln!("Pen service check timed out; pausing touch emission and retrying");
                *expired = true;
                child.kill()?;
            }
        }
        if self
            .uncertain_since
            .is_some_and(|since| since.elapsed() >= Duration::from_secs(30))
        {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "Pen service health unknown for 30 seconds",
            ));
        }
        if self.pending.is_none() && self.last.elapsed() >= Duration::from_secs(5) {
            self.pending = Some((
                Command::new("/usr/bin/systemctl")
                    .args(["is-active", "--quiet", self.unit])
                    .spawn()?,
                Instant::now(),
                false,
            ));
            self.last = Instant::now();
        }
        Ok(self.uncertain_since.is_none())
    }
}
impl Drop for ServiceWatch {
    fn drop(&mut self) {
        if let Some((mut child, _, _)) = self.pending.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn completed_checks_accept_success_and_reject_failure() {
        for (code, pass) in [(0, true), (1, false)] {
            let mut child = Command::new("/bin/sh")
                .args(["-c", &format!("exit {code}")])
                .spawn()
                .unwrap();
            child.wait().unwrap();
            let mut watch = ServiceWatch {
                unit: "unused.service",
                pending: Some((child, Instant::now(), false)),
                uncertain_since: None,
                last: Instant::now(),
            };
            assert_eq!(watch.poll().is_ok(), pass);
            assert!(watch.pending.is_none());
        }
    }
    #[test]
    fn stuck_check_is_bounded_and_reaped() {
        let child = Command::new("/bin/sleep").arg("30").spawn().unwrap();
        let mut watch = ServiceWatch {
            unit: "unused.service",
            pending: Some((child, Instant::now() - Duration::from_secs(3), false)),
            uncertain_since: None,
            last: Instant::now(),
        };
        assert!(!watch.poll().unwrap());
        // Reaping a killed checker is not a failed pen-service result.
        watch.pending.as_mut().unwrap().0.wait().unwrap();
        assert!(!watch.poll().unwrap());
        assert!(watch.pending.is_none());
        let mut child = Command::new("/bin/true").spawn().unwrap();
        child.wait().unwrap();
        watch.pending = Some((child, Instant::now(), false));
        assert!(watch.poll().unwrap());
        assert!(watch.uncertain_since.is_none());
    }
    #[test]
    fn prolonged_unknown_health_fails_closed() {
        let mut watch = ServiceWatch::new("unused.service");
        watch.uncertain_since = Some(Instant::now() - Duration::from_secs(31));
        assert_eq!(watch.poll().unwrap_err().kind(), io::ErrorKind::TimedOut);
    }
}
