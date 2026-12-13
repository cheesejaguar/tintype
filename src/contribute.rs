//! Deletion and expiry for old demo crop stores only. The checker has no
//! code path to persist new contributions. See docs/CONTRIBUTIONS.md for
//! the separate, screened reporting service.

use crate::demo;
use anyhow::{ensure, Context, Result};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use subtle::ConstantTimeEq;

pub const RETENTION_DAYS: u64 = 730;
const DAY: u64 = 86_400;

/// Why a request about a stored contribution failed.
#[derive(Debug)]
pub enum Refused {
    /// No such contribution, or not its key: one answer for both, so that
    /// a guess learns nothing.
    NotFound,
    Failed(anyhow::Error),
}

/// The legacy directory must already exist. Never create it on startup.
pub struct Store {
    dir: PathBuf,
}

impl Store {
    pub fn open(dir: &Path) -> Result<Self> {
        ensure!(dir.is_dir(), "expected an existing legacy contributions directory");
        Ok(Self { dir: dir.to_owned() })
    }

    /// Delete a contribution: its crop, its record and its feedback.
    pub fn delete(&self, id: &str, token: &str) -> std::result::Result<(), Refused> {
        let stem = self.authorized(id, token)?;
        // The record last, so a failure part-way can be tried again.
        for extension in ["png", "feedback.json", "json"] {
            match std::fs::remove_file(stem.with_extension(extension)) {
                Ok(()) => {}
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                Err(e) => return Err(Refused::Failed(e.into())),
            }
        }
        Ok(())
    }

    /// Delete every contribution whose day is more than [`RETENTION_DAYS`]
    /// ago. Returns how many day directories went. The server runs this at
    /// start and every few hours; a lifecycle rule on the bucket is the
    /// backstop (docs/CONTRIBUTIONS.md).
    pub fn prune(&self, now: u64) -> Result<usize> {
        let cutoff = day_of(now.saturating_sub(RETENTION_DAYS * DAY)).replace('-', "/");
        let numbered = |dir: &Path, digits: usize| -> Vec<(String, PathBuf)> {
            let Ok(entries) = std::fs::read_dir(dir) else { return Vec::new() };
            entries
                .flatten()
                .filter_map(|e| {
                    let name = e.file_name().into_string().ok()?;
                    (name.len() == digits && name.bytes().all(|b| b.is_ascii_digit()) && e.path().is_dir())
                        .then(|| (name, e.path()))
                })
                .collect()
        };
        let mut removed = 0;
        for (year, year_dir) in numbered(&self.dir, 4) {
            for (month, month_dir) in numbered(&year_dir, 2) {
                for (day, day_dir) in numbered(&month_dir, 2) {
                    if format!("{year}/{month}/{day}") < cutoff {
                        std::fs::remove_dir_all(&day_dir).with_context(|| format!("removing {}", day_dir.display()))?;
                        removed += 1;
                    }
                }
                let _ = std::fs::remove_dir(&month_dir); // only if empty
            }
            let _ = std::fs::remove_dir(&year_dir);
        }
        Ok(removed)
    }

    /// `<dir>/YYYY/MM/DD/<id>` for a well-formed id, and nothing else: an
    /// id is `YYYYMMDD-` and 32 lowercase hex digits, so it names no other
    /// path.
    fn stem(&self, id: &str) -> Option<PathBuf> {
        let (date, random) = id.split_once('-')?;
        let valid = date.len() == 8
            && date.bytes().all(|b| b.is_ascii_digit())
            && random.len() == 32
            && random.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'));
        valid.then(|| self.dir.join(&date[..4]).join(&date[4..6]).join(&date[6..]).join(id))
    }

    /// The contribution's path, if `token` is its key.
    fn authorized(&self, id: &str, token: &str) -> std::result::Result<PathBuf, Refused> {
        let stem = self.stem(id).ok_or(Refused::NotFound)?;
        let record = match std::fs::read(stem.with_extension("json")) {
            Ok(bytes) => bytes,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Err(Refused::NotFound),
            Err(e) => return Err(Refused::Failed(e.into())),
        };
        let record: Value = serde_json::from_slice(&record).map_err(|e| Refused::Failed(e.into()))?;
        let expected = record["token_sha256"].as_str().unwrap_or("");
        let given = hex(&Sha256::digest(token.as_bytes()));
        if bool::from(expected.as_bytes().ct_eq(given.as_bytes())) {
            Ok(stem)
        } else {
            Err(Refused::NotFound)
        }
    }
}

/// `YYYY-MM-DD` in UTC.
pub fn day_of(unix: u64) -> String {
    demo::timestamp(unix)[..10].to_owned()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn legacy_contributions_still_expire() {
        let dir = tempfile::tempdir().unwrap();
        let store = Store::open(dir.path()).unwrap();
        let noon = 1_796_212_800; // 2026-12-02T12:00:00Z
        for day in ["02", "03"] {
            let path = dir.path().join("2026/12").join(day);
            std::fs::create_dir_all(&path).unwrap();
            std::fs::write(path.join("legacy.json"), b"{}").unwrap();
        }
        assert_eq!(store.prune(noon + RETENTION_DAYS * DAY).unwrap(), 0);
        assert_eq!(store.prune(noon + (RETENTION_DAYS + 1) * DAY).unwrap(), 1);
        assert!(!dir.path().join("2026/12/02").exists());
        assert!(dir.path().join("2026/12/03").exists());
        assert_eq!(store.prune(noon + (RETENTION_DAYS + 2) * DAY).unwrap(), 1);
        assert!(!dir.path().join("2026").exists());
    }
}
