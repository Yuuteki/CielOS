use std::path::Path;
use std::sync::Mutex;

use sysinfo::{Disks, Pid, ProcessesToUpdate, System};

use crate::models::{ProcessInfo, SystemMetrics};

pub struct ProcMonitor {
    sys: Mutex<System>,
}

impl ProcMonitor {
    pub fn new() -> Self {
        let mut sys = System::new_all();
        sys.refresh_all();
        Self {
            sys: Mutex::new(sys),
        }
    }

    pub fn metrics(&self, home_dir: &Path, sandbox_dir: &Path) -> SystemMetrics {
        let mut sys = self.sys.lock().expect("sysinfo mutex");
        sys.refresh_cpu_usage();
        sys.refresh_memory();

        let disks = Disks::new_with_refreshed_list();
        let (mut disk_total, mut disk_avail) = (0u64, 0u64);
        if let Some(root_disk) = disks
            .iter()
            .find(|d| d.mount_point() == Path::new("/"))
            .or_else(|| disks.first())
        {
            disk_total = root_disk.total_space();
            disk_avail = root_disk.available_space();
        }
        let disk_used = disk_total.saturating_sub(disk_avail);

        SystemMetrics {
            hostname: System::host_name().unwrap_or_else(|| "cielos".into()),
            os_name: System::long_os_version().unwrap_or_else(|| "CielOS Linux".into()),
            kernel_version: System::kernel_version().unwrap_or_else(|| "6.x".into()),
            uptime_secs: System::uptime(),
            cpu_usage_pct: (sys.global_cpu_usage() * 10.0).round() / 10.0,
            cpu_cores: sys.cpus().len(),
            mem_used_mb: sys.used_memory() / (1024 * 1024),
            mem_total_mb: sys.total_memory() / (1024 * 1024),
            disk_used_gb: ((disk_used as f64 / 1_073_741_824.0) * 10.0).round() / 10.0,
            disk_total_gb: ((disk_total as f64 / 1_073_741_824.0) * 10.0).round() / 10.0,
            home_dir: home_dir.to_string_lossy().to_string(),
            sandbox_dir: sandbox_dir.to_string_lossy().to_string(),
        }
    }

    pub fn processes(&self, limit: usize) -> Vec<ProcessInfo> {
        let mut sys = self.sys.lock().expect("sysinfo mutex");
        sys.refresh_processes(ProcessesToUpdate::All, true);

        let mut list: Vec<ProcessInfo> = sys
            .processes()
            .iter()
            .map(|(pid, p)| {
                let cmd_parts: Vec<String> = p
                    .cmd()
                    .iter()
                    .take(5)
                    .map(|s| s.to_string_lossy().to_string())
                    .collect();
                ProcessInfo {
                    pid: pid.as_u32(),
                    name: p.name().to_string_lossy().to_string(),
                    cpu_pct: (p.cpu_usage() * 10.0).round() / 10.0,
                    memory_mb: ((p.memory() as f64 / (1024.0 * 1024.0)) * 10.0).round() / 10.0,
                    status: format!("{:?}", p.status()),
                    cmd: cmd_parts.join(" "),
                }
            })
            .collect();

        list.sort_by(|a, b| {
            b.memory_mb
                .partial_cmp(&a.memory_mb)
                .unwrap_or(std::cmp::Ordering::Equal)
        });
        list.truncate(limit.clamp(1, 200));
        list
    }

    pub fn kill_process(&self, pid: u32) -> Result<(), String> {
        let mut sys = self.sys.lock().expect("sysinfo mutex");
        sys.refresh_processes(ProcessesToUpdate::Some(&[Pid::from_u32(pid)]), true);
        if let Some(proc) = sys.process(Pid::from_u32(pid)) {
            if proc.kill() {
                return Ok(());
            }
            return Err(format!("Failed to signal PID {pid}"));
        }
        Err(format!("Process {pid} not found"))
    }

    pub fn power_action(&self, action: &str) -> Result<String, String> {
        #[cfg(target_os = "linux")]
        {
            let bin = match action {
                "reboot" => "/sbin/reboot",
                "poweroff" | "shutdown" => "/sbin/poweroff",
                _ => return Err(format!("Unsupported power action: {action}")),
            };
            std::process::Command::new("sudo")
                .args(["-n", bin])
                .spawn()
                .or_else(|_| std::process::Command::new(bin).spawn())
                .map_err(|e| format!("Failed to trigger {action}: {e}"))?;
            Ok(format!("Triggered Linux {action}"))
        }
        #[cfg(not(target_os = "linux"))]
        {
            Ok(format!("Simulated {action} (only executes hardware poweroff on Linux OS)"))
        }
    }
}
