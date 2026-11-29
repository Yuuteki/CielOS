use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use chrono::Utc;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};

use crate::models::{Actor, AuditEntry, AuditVerification, PermissionMode};

pub struct AuditLog {
    file_path: PathBuf,
    entries: Mutex<Vec<AuditEntry>>,
}

impl AuditLog {
    pub fn open(state_dir: &Path) -> std::io::Result<Self> {
        fs::create_dir_all(state_dir)?;
        let file_path = state_dir.join("audit.jsonl");
        let mut entries = Vec::new();
        if file_path.is_file() {
            let raw = fs::read_to_string(&file_path)?;
            for line in raw.lines() {
                if line.trim().is_empty() {
                    continue;
                }
                if let Ok(entry) = serde_json::from_str::<AuditEntry>(line) {
                    entries.push(entry);
                }
            }
        }
        Ok(Self {
            file_path,
            entries: Mutex::new(entries),
        })
    }

    pub fn append(
        &self,
        actor: Actor,
        permission_mode: PermissionMode,
        action: impl Into<String>,
        target: impl Into<String>,
        outcome: impl Into<String>,
        detail: Value,
    ) -> AuditEntry {
        let mut guard = self.entries.lock().expect("audit mutex poisoned");
        let seq = guard.last().map(|e| e.seq + 1).unwrap_or(1);
        let prev_hash = guard
            .last()
            .map(|e| e.hash.clone())
            .unwrap_or_else(|| "GENESIS".to_string());
        let timestamp = Utc::now();
        let action = action.into();
        let target = target.into();
        let outcome = outcome.into();
        // Normalize JSON round-trip to prevent floating-point serialization drift on reload
        let normalized_detail: Value =
            serde_json::from_str(&serde_json::to_string(&detail).unwrap_or_else(|_| "{}".into()))
                .unwrap_or(Value::Null);

        let hash = compute_hash(
            seq,
            &timestamp.to_rfc3339(),
            actor,
            permission_mode,
            &action,
            &target,
            &outcome,
            &normalized_detail,
            &prev_hash,
        );

        let entry = AuditEntry {
            seq,
            timestamp,
            actor,
            permission_mode,
            action,
            target,
            outcome,
            detail: normalized_detail,
            prev_hash,
            hash,
        };

        if let Ok(mut f) = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&self.file_path)
        {
            if let Ok(line) = serde_json::to_string(&entry) {
                let _ = writeln!(f, "{line}");
            }
        }
        guard.push(entry.clone());
        if guard.len() > 2000 {
            let drain = guard.len() - 2000;
            guard.drain(0..drain);
        }
        entry
    }

    pub fn recent(&self, limit: usize) -> Vec<AuditEntry> {
        let guard = self.entries.lock().expect("audit mutex poisoned");
        let len = guard.len();
        guard[len.saturating_sub(limit)..].iter().rev().cloned().collect()
    }

    pub fn verify(&self) -> AuditVerification {
        let guard = self.entries.lock().expect("audit mutex poisoned");
        let mut expected_prev = "GENESIS".to_string();
        for entry in guard.iter() {
            let expected = compute_hash(
                entry.seq,
                &entry.timestamp.to_rfc3339(),
                entry.actor,
                entry.permission_mode,
                &entry.action,
                &entry.target,
                &entry.outcome,
                &entry.detail,
                &expected_prev,
            );
            if entry.prev_hash != expected_prev || entry.hash != expected {
                return AuditVerification {
                    total: guard.len(),
                    valid: false,
                    broken_seq: Some(entry.seq),
                    latest_hash: expected_prev,
                };
            }
            expected_prev = entry.hash.clone();
        }
        AuditVerification {
            total: guard.len(),
            valid: true,
            broken_seq: None,
            latest_hash: expected_prev,
        }
    }
}

#[allow(clippy::too_many_arguments)]
fn compute_hash(
    seq: u64,
    ts: &str,
    actor: Actor,
    mode: PermissionMode,
    action: &str,
    target: &str,
    outcome: &str,
    detail: &Value,
    prev_hash: &str,
) -> String {
    let payload = json!({
        "seq": seq,
        "ts": ts,
        "actor": actor,
        "mode": mode,
        "action": action,
        "target": target,
        "outcome": outcome,
        "detail": detail,
        "prev_hash": prev_hash,
    });
    let mut hasher = Sha256::new();
    hasher.update(serde_json::to_vec(&payload).unwrap_or_default());
    hex::encode(hasher.finalize())
}
