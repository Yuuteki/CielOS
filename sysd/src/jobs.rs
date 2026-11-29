use std::collections::HashMap;
use std::path::Path;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;

use chrono::Utc;
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Command;
use tokio::sync::Mutex;
use uuid::Uuid;

use crate::models::{Actor, JobRecord, JobStatus};

pub struct JobManager {
    jobs: Arc<Mutex<HashMap<String, JobRecord>>>,
    pids: Arc<Mutex<HashMap<String, u32>>>,
}

impl JobManager {
    pub fn new() -> Self {
        Self {
            jobs: Arc::new(Mutex::new(HashMap::new())),
            pids: Arc::new(Mutex::new(HashMap::new())),
        }
    }

    pub async fn run_foreground(
        &self,
        command: &str,
        cwd: &Path,
        timeout_secs: u64,
    ) -> Result<(i32, String, String), String> {
        let mut cmd = build_shell_command(command, cwd);
        cmd.stdout(Stdio::piped()).stderr(Stdio::piped());
        let child = cmd.spawn().map_err(|e| format!("Failed to spawn command: {e}"))?;
        let out = tokio::time::timeout(
            Duration::from_secs(timeout_secs.clamp(2, 180)),
            child.wait_with_output(),
        )
        .await
        .map_err(|_| format!("Command timed out after {timeout_secs}s"))?
        .map_err(|e| format!("Failed to wait on command: {e}"))?;

        let code = out.status.code().unwrap_or(-1);
        let stdout = trim_tail(&String::from_utf8_lossy(&out.stdout), 16_000);
        let stderr = trim_tail(&String::from_utf8_lossy(&out.stderr), 16_000);
        Ok((code, stdout, stderr))
    }

    pub async fn spawn_background(
        &self,
        label: String,
        command: String,
        cwd: &Path,
        actor: Actor,
        on_finish: impl FnOnce(JobRecord) + Send + 'static,
    ) -> Result<JobRecord, String> {
        let id = format!("job_{}", &Uuid::new_v4().simple().to_string()[..10]);
        let mut cmd = build_shell_command(&command, cwd);
        cmd.stdout(Stdio::piped()).stderr(Stdio::piped());
        let mut child = cmd.spawn().map_err(|e| format!("Failed to spawn background job: {e}"))?;
        let pid = child.id();

        let rec = JobRecord {
            id: id.clone(),
            label,
            command,
            cwd: cwd.to_string_lossy().to_string(),
            actor,
            pid,
            status: JobStatus::Running,
            exit_code: None,
            started_at: Utc::now(),
            finished_at: None,
            output_tail: String::new(),
        };

        self.jobs.lock().await.insert(id.clone(), rec.clone());
        if let Some(p) = pid {
            self.pids.lock().await.insert(id.clone(), p);
        }

        let jobs_ref = self.jobs.clone();
        let pids_ref = self.pids.clone();
        let job_id = id.clone();

        let stdout = child.stdout.take();
        let stderr = child.stderr.take();

        if let Some(out) = stdout {
            let jobs_c = jobs_ref.clone();
            let id_c = job_id.clone();
            tokio::spawn(async move {
                let mut reader = BufReader::new(out).lines();
                while let Ok(Some(line)) = reader.next_line().await {
                    let mut map = jobs_c.lock().await;
                    if let Some(j) = map.get_mut(&id_c) {
                        j.output_tail.push_str(&line);
                        j.output_tail.push('\n');
                        if j.output_tail.len() > 24_000 {
                            j.output_tail = trim_tail(&j.output_tail, 16_000);
                        }
                    }
                }
            });
        }

        if let Some(err) = stderr {
            let jobs_c = jobs_ref.clone();
            let id_c = job_id.clone();
            tokio::spawn(async move {
                let mut reader = BufReader::new(err).lines();
                while let Ok(Some(line)) = reader.next_line().await {
                    let mut map = jobs_c.lock().await;
                    if let Some(j) = map.get_mut(&id_c) {
                        j.output_tail.push_str(&line);
                        j.output_tail.push('\n');
                        if j.output_tail.len() > 24_000 {
                            j.output_tail = trim_tail(&j.output_tail, 16_000);
                        }
                    }
                }
            });
        }

        tokio::spawn(async move {
            let status = child.wait().await;
            let code = status.ok().and_then(|s| s.code());
            pids_ref.lock().await.remove(&job_id);
            let final_rec = {
                let mut map = jobs_ref.lock().await;
                if let Some(j) = map.get_mut(&job_id) {
                    if matches!(j.status, JobStatus::Running) {
                        j.status = if code == Some(0) {
                            JobStatus::Completed
                        } else {
                            JobStatus::Failed
                        };
                    }
                    j.exit_code = code;
                    j.finished_at = Some(Utc::now());
                    Some(j.clone())
                } else {
                    None
                }
            };
            if let Some(done) = final_rec {
                on_finish(done);
            }
        });

        Ok(rec)
    }

    pub async fn list(&self) -> Vec<JobRecord> {
        let map = self.jobs.lock().await;
        let mut items: Vec<JobRecord> = map.values().cloned().collect();
        items.sort_by(|a, b| b.started_at.cmp(&a.started_at));
        items
    }

    pub async fn get(&self, id: &str) -> Option<JobRecord> {
        self.jobs.lock().await.get(id).cloned()
    }

    pub async fn stop(&self, id: &str) -> Result<JobRecord, String> {
        let pid_opt = self.pids.lock().await.remove(id);
        if let Some(pid) = pid_opt {
            #[cfg(unix)]
            {
                let _ = Command::new("kill").args(["-TERM", &pid.to_string()]).status().await;
            }
            #[cfg(windows)]
            {
                let _ = Command::new("taskkill").args(["/PID", &pid.to_string(), "/F", "/T"]).status().await;
            }
        }
        let mut map = self.jobs.lock().await;
        let job = map.get_mut(id).ok_or_else(|| format!("Job '{id}' not found"))?;
        job.status = JobStatus::Stopped;
        job.finished_at = Some(Utc::now());
        Ok(job.clone())
    }
}

fn build_shell_command(command: &str, cwd: &Path) -> Command {
    #[cfg(unix)]
    let mut cmd = {
        let mut c = Command::new("/bin/bash");
        c.args(["-lc", command]);
        c
    };
    #[cfg(windows)]
    let mut cmd = {
        let mut c = Command::new("powershell");
        c.args(["-NoProfile", "-Command", command]);
        c
    };
    cmd.current_dir(cwd);
    cmd
}

fn trim_tail(text: &str, max_bytes: usize) -> String {
    if text.len() <= max_bytes {
        return text.to_string();
    }
    let start = text.len() - max_bytes;
    let safe_start = text.ceil_char_boundary(start);
    text[safe_start..].to_string()
}
