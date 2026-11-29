use std::collections::VecDeque;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use chrono::{DateTime, Utc};
use uuid::Uuid;

use crate::models::{Actor, FsEntry, UndoOpKind, UndoRecord};

pub struct VfsEngine {
    pub home_dir: PathBuf,
    pub sandbox_dir: PathBuf,
    blobs_dir: PathBuf,
    undo_file: PathBuf,
    undo_log: Mutex<VecDeque<UndoRecord>>,
}

impl VfsEngine {
    pub fn new(home_dir: PathBuf, state_dir: &Path) -> std::io::Result<Self> {
        fs::create_dir_all(&home_dir)?;
        for sub in ["Desktop", "Documents", "Downloads", "Projects", "Pictures", "Sandbox"] {
            let _ = fs::create_dir_all(home_dir.join(sub));
        }
        let sandbox_dir = home_dir.join("Sandbox");
        let blobs_dir = state_dir.join("undo_blobs");
        fs::create_dir_all(&blobs_dir)?;
        let undo_file = state_dir.join("undo_log.json");

        let mut undo_log = VecDeque::new();
        if undo_file.is_file() {
            if let Ok(raw) = fs::read_to_string(&undo_file) {
                if let Ok(items) = serde_json::from_str::<Vec<UndoRecord>>(&raw) {
                    undo_log.extend(items);
                }
            }
        }

        Ok(Self {
            home_dir,
            sandbox_dir,
            blobs_dir,
            undo_file,
            undo_log: Mutex::new(undo_log),
        })
    }

    pub fn resolve_path(&self, raw: &str) -> PathBuf {
        let trimmed = raw.trim();
        if trimmed.is_empty() || trimmed == "~" {
            return self.home_dir.clone();
        }
        if let Some(rest) = trimmed.strip_prefix("~/").or_else(|| trimmed.strip_prefix("~\\")) {
            return self.home_dir.join(rest);
        }
        let p = PathBuf::from(trimmed);
        if p.is_absolute() {
            p
        } else {
            self.home_dir.join(p)
        }
    }

    pub fn list_dir(&self, path: &Path, recursive: bool, max_entries: usize) -> std::io::Result<Vec<FsEntry>> {
        let mut out = Vec::new();
        self.walk_dir(path, recursive, max_entries.min(2000), 0, &mut out)?;
        out.sort_by(|a, b| match (a.is_dir, b.is_dir) {
            (true, false) => std::cmp::Ordering::Less,
            (false, true) => std::cmp::Ordering::Greater,
            _ => a.path.to_lowercase().cmp(&b.path.to_lowercase()),
        });
        Ok(out)
    }

    fn walk_dir(
        &self,
        dir: &Path,
        recursive: bool,
        limit: usize,
        depth: usize,
        out: &mut Vec<FsEntry>,
    ) -> std::io::Result<()> {
        if out.len() >= limit || depth > 8 {
            return Ok(());
        }
        let read_dir = fs::read_dir(dir)?;
        for entry in read_dir.flatten() {
            if out.len() >= limit {
                break;
            }
            let name = entry.file_name().to_string_lossy().to_string();
            if matches!(
                name.as_str(),
                ".git" | "node_modules" | "__pycache__" | ".venv" | ".ciel_state" | ".cache"
            ) {
                continue;
            }
            let path = entry.path();
            let meta = match entry.metadata() {
                Ok(m) => m,
                Err(_) => continue,
            };
            let is_dir = meta.is_dir();
            let modified_at = meta.modified().ok().map(DateTime::<Utc>::from);
            let extension = if is_dir {
                String::new()
            } else {
                path.extension()
                    .and_then(|e| e.to_str())
                    .unwrap_or("")
                    .to_lowercase()
            };
            let readonly = meta.permissions().readonly();
            out.push(FsEntry {
                name,
                path: path.to_string_lossy().to_string(),
                is_dir,
                size_bytes: if is_dir { 0 } else { meta.len() },
                modified_at,
                extension,
                readonly,
            });
            if recursive && is_dir {
                let _ = self.walk_dir(&path, true, limit, depth + 1, out);
            }
        }
        Ok(())
    }

    pub fn read_file(&self, path: &Path, max_bytes: usize) -> std::io::Result<(String, usize, bool)> {
        let bytes = fs::read(path)?;
        let total = bytes.len();
        let truncated = total > max_bytes;
        let slice = if truncated { &bytes[..max_bytes] } else { &bytes[..] };
        let content = String::from_utf8_lossy(slice).to_string();
        Ok((content, total, truncated))
    }

    pub fn write_file(&self, path: &Path, content: &str, actor: Actor) -> std::io::Result<UndoRecord> {
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        let existed = path.is_file();
        let backup_blob = if existed {
            let blob_id = format!("blob_{}", Uuid::new_v4().simple());
            fs::copy(path, self.blobs_dir.join(&blob_id))?;
            Some(blob_id)
        } else {
            None
        };
        fs::write(path, content.as_bytes())?;

        let rec = UndoRecord {
            id: format!("undo_{}", Uuid::new_v4().simple()),
            timestamp: Utc::now(),
            actor,
            kind: if existed {
                UndoOpKind::OverwriteFile
            } else {
                UndoOpKind::CreateFile
            },
            path: path.to_string_lossy().to_string(),
            dest_path: None,
            backup_blob,
            summary: format!(
                "{} {}",
                if existed { "Updated" } else { "Created" },
                path.display()
            ),
            undone: false,
        };
        self.push_undo(rec.clone());
        Ok(rec)
    }

    pub fn patch_file(
        &self,
        path: &Path,
        target: &str,
        replacement: &str,
        actor: Actor,
    ) -> Result<UndoRecord, String> {
        let raw = fs::read_to_string(path).map_err(|e| format!("Failed to read file: {e}"))?;
        if !raw.contains(target) {
            return Err("Target text not found in file".into());
        }
        let updated = raw.replacen(target, replacement, 1);
        self.write_file(path, &updated, actor)
            .map_err(|e| format!("Failed to write patched file: {e}"))
    }

    pub fn create_dir(&self, path: &Path, actor: Actor) -> std::io::Result<UndoRecord> {
        fs::create_dir_all(path)?;
        let rec = UndoRecord {
            id: format!("undo_{}", Uuid::new_v4().simple()),
            timestamp: Utc::now(),
            actor,
            kind: UndoOpKind::CreateDir,
            path: path.to_string_lossy().to_string(),
            dest_path: None,
            backup_blob: None,
            summary: format!("Created directory {}", path.display()),
            undone: false,
        };
        self.push_undo(rec.clone());
        Ok(rec)
    }

    pub fn move_path(&self, src: &Path, dst: &Path, actor: Actor) -> std::io::Result<UndoRecord> {
        if let Some(parent) = dst.parent() {
            fs::create_dir_all(parent)?;
        }
        if let Err(_) = fs::rename(src, dst) {
            // Cross-device fallback
            if src.is_file() {
                fs::copy(src, dst)?;
                fs::remove_file(src)?;
            } else {
                return Err(std::io::Error::new(
                    std::io::ErrorKind::Other,
                    "Cross-device directory rename unsupported",
                ));
            }
        }
        let rec = UndoRecord {
            id: format!("undo_{}", Uuid::new_v4().simple()),
            timestamp: Utc::now(),
            actor,
            kind: UndoOpKind::MovePath,
            path: src.to_string_lossy().to_string(),
            dest_path: Some(dst.to_string_lossy().to_string()),
            backup_blob: None,
            summary: format!("Moved {} -> {}", src.display(), dst.display()),
            undone: false,
        };
        self.push_undo(rec.clone());
        Ok(rec)
    }

    pub fn delete_path(&self, path: &Path, actor: Actor) -> std::io::Result<UndoRecord> {
        let backup_blob = if path.is_file() {
            let blob_id = format!("blob_{}", Uuid::new_v4().simple());
            fs::copy(path, self.blobs_dir.join(&blob_id))?;
            fs::remove_file(path)?;
            Some(blob_id)
        } else if path.is_dir() {
            fs::remove_dir_all(path)?;
            None
        } else {
            return Err(std::io::Error::new(
                std::io::ErrorKind::NotFound,
                "Path does not exist",
            ));
        };

        let rec = UndoRecord {
            id: format!("undo_{}", Uuid::new_v4().simple()),
            timestamp: Utc::now(),
            actor,
            kind: UndoOpKind::DeleteFile,
            path: path.to_string_lossy().to_string(),
            dest_path: None,
            backup_blob,
            summary: format!("Deleted {}", path.display()),
            undone: false,
        };
        self.push_undo(rec.clone());
        Ok(rec)
    }

    pub fn search_files(&self, root: &Path, query: &str, max_hits: usize) -> Vec<FsEntry> {
        let q = query.trim().to_lowercase();
        if q.is_empty() {
            return Vec::new();
        }
        let entries = match self.list_dir(root, true, 1500) {
            Ok(v) => v,
            Err(_) => return Vec::new(),
        };
        let mut hits = Vec::new();
        for e in entries {
            if hits.len() >= max_hits {
                break;
            }
            if e.name.to_lowercase().contains(&q) || e.path.to_lowercase().contains(&q) {
                hits.push(e);
                continue;
            }
            if !e.is_dir && e.size_bytes <= 256 * 1024 {
                if let Ok(raw) = fs::read_to_string(&e.path) {
                    if raw.to_lowercase().contains(&q) {
                        hits.push(e);
                    }
                }
            }
        }
        hits
    }

    pub fn list_undo(&self, limit: usize) -> Vec<UndoRecord> {
        let guard = self.undo_log.lock().expect("undo mutex");
        guard.iter().rev().take(limit).cloned().collect()
    }

    pub fn execute_undo(&self, undo_id: &str) -> Result<UndoRecord, String> {
        let mut guard = self.undo_log.lock().expect("undo mutex");
        let rec = guard
            .iter_mut()
            .find(|r| r.id == undo_id)
            .ok_or_else(|| format!("Undo record '{undo_id}' not found"))?;
        if rec.undone {
            return Err("Operation has already been undone".into());
        }
        let path = PathBuf::from(&rec.path);
        match rec.kind {
            UndoOpKind::CreateFile => {
                if path.is_file() {
                    fs::remove_file(&path).map_err(|e| e.to_string())?;
                }
            }
            UndoOpKind::OverwriteFile | UndoOpKind::DeleteFile => {
                if let Some(blob) = &rec.backup_blob {
                    if let Some(parent) = path.parent() {
                        let _ = fs::create_dir_all(parent);
                    }
                    fs::copy(self.blobs_dir.join(blob), &path).map_err(|e| e.to_string())?;
                }
            }
            UndoOpKind::MovePath => {
                if let Some(dst) = &rec.dest_path {
                    let dst_p = PathBuf::from(dst);
                    if dst_p.exists() {
                        if let Some(parent) = path.parent() {
                            let _ = fs::create_dir_all(parent);
                        }
                        fs::rename(&dst_p, &path).map_err(|e| e.to_string())?;
                    }
                }
            }
            UndoOpKind::CreateDir => {
                let _ = fs::remove_dir(&path);
            }
        }
        rec.undone = true;
        let out = rec.clone();
        self.persist_undo_locked(&guard);
        Ok(out)
    }

    fn push_undo(&self, rec: UndoRecord) {
        let mut guard = self.undo_log.lock().expect("undo mutex");
        guard.push_back(rec);
        while guard.len() > 200 {
            guard.pop_front();
        }
        self.persist_undo_locked(&guard);
    }

    fn persist_undo_locked(&self, guard: &VecDeque<UndoRecord>) {
        let items: Vec<&UndoRecord> = guard.iter().collect();
        if let Ok(raw) = serde_json::to_string_pretty(&items) {
            let _ = fs::write(&self.undo_file, raw);
        }
    }
}
