use std::path::PathBuf;
use std::sync::mpsc::channel;
use std::time::{Duration, Instant};

use notify::{Config, EventKind, RecommendedWatcher, RecursiveMode, Watcher};
use serde_json::json;

use crate::models::Actor;

pub fn spawn_fs_watcher<F>(watch_root: PathBuf, emit: F)
where
    F: Fn(String, Actor, Option<String>, String, serde_json::Value) + Send + 'static,
{
    std::thread::spawn(move || {
        let (tx, rx) = channel();
        let mut watcher = match RecommendedWatcher::new(tx, Config::default()) {
            Ok(w) => w,
            Err(e) => {
                tracing::warn!("FS watcher failed to initialize: {e}");
                return;
            }
        };
        if let Err(e) = watcher.watch(&watch_root, RecursiveMode::Recursive) {
            tracing::warn!("FS watcher failed to watch {}: {e}", watch_root.display());
            return;
        }
        tracing::info!("Linux inotify/FS watcher active on {}", watch_root.display());

        let mut last_path = String::new();
        let mut last_time = Instant::now() - Duration::from_secs(10);

        while let Ok(res) = rx.recv() {
            let Ok(event) = res else { continue };
            let kind_str = match event.kind {
                EventKind::Create(_) => "fs_created",
                EventKind::Modify(_) => "fs_modified",
                EventKind::Remove(_) => "fs_deleted",
                _ => continue,
            };
            for p in event.paths {
                let ps = p.to_string_lossy().to_string();
                let norm = ps.replace('\\', "/");
                let rel = p.strip_prefix(&watch_root).unwrap_or(p.as_path());
                let has_hidden_segment = rel.components().any(|c| {
                    let s = c.as_os_str().to_string_lossy();
                    s.starts_with('.')
                });
                if has_hidden_segment
                    || norm.contains("/node_modules/")
                    || norm.contains("/__pycache__/")
                    || norm.contains("/target/")
                    || norm.ends_with(".tmp")
                    || norm.ends_with(".swp")
                    || norm.ends_with(".part")
                    || norm.ends_with(".crdownload")
                    || norm.ends_with('~')
                {
                    continue;
                }
                // Simple 400ms dedup per path
                let now = Instant::now();
                if ps == last_path && now.duration_since(last_time) < Duration::from_millis(400) {
                    continue;
                }
                last_path = ps.clone();
                last_time = now;

                emit(
                    kind_str.to_string(),
                    Actor::User,
                    Some(ps.clone()),
                    format!("{kind_str}: {ps}"),
                    json!({ "source": "inotify", "path": ps }),
                );
            }
        }
    });
}
