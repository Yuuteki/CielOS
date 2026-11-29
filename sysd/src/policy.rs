use std::path::Path;

use crate::models::{Actor, PermissionMode};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PolicyDecision {
    Allow,
    RequireApproval(String),
    Deny(String),
}

const DESTRUCTIVE_CMD_PATTERNS: &[&str] = &[
    "rm -rf / ",
    "rm -rf /*",
    "rm -rf --no-preserve-root",
    "rm -fr / ",
    "rm -fr /*",
    "mkfs.",
    "dd if=/dev/zero of=/dev/",
    "dd if=/dev/random of=/dev/",
    ":(){ :|:& };:",
    "> /dev/sda",
    "> /dev/vda",
    "> /dev/nvme",
    "chmod -r 000 /",
    "chown -r",
];

const SENSITIVE_PATH_SEGMENTS: &[&str] = &[
    "/.ssh/",
    "/.gnupg/",
    "/etc/shadow",
    "/etc/gshadow",
    "/boot/",
    "/dev/sd",
    "/dev/vd",
    "/dev/nvme",
];

pub fn check_fs_read(
    actor: Actor,
    mode: PermissionMode,
    target: &Path,
    home_dir: &Path,
) -> PolicyDecision {
    if actor == Actor::User {
        return PolicyDecision::Allow;
    }
    match mode {
        PermissionMode::Off => PolicyDecision::Deny("AI is currently OFF".into()),
        PermissionMode::Sandbox => {
            if is_sensitive_path(target) {
                return PolicyDecision::Deny(format!(
                    "Sensitive path blocked in Sandbox mode: {}",
                    target.display()
                ));
            }
            if target.starts_with(home_dir) {
                PolicyDecision::Allow
            } else {
                PolicyDecision::RequireApproval(format!(
                    "AI read outside home directory requires approval in Sandbox mode: {}",
                    target.display()
                ))
            }
        }
        PermissionMode::Full => {
            if is_sensitive_path(target) {
                return PolicyDecision::Deny(format!(
                    "Credential/boot path hard-protected by kernel: {}",
                    target.display()
                ));
            }
            PolicyDecision::Allow
        }
    }
}

pub fn check_fs_write(
    actor: Actor,
    mode: PermissionMode,
    target: &Path,
    sandbox_dir: &Path,
) -> PolicyDecision {
    if actor == Actor::User {
        return PolicyDecision::Allow;
    }
    if is_sensitive_path(target) {
        return PolicyDecision::Deny(format!(
            "Kernel hard-blocks AI mutation of critical system/secret path: {}",
            target.display()
        ));
    }
    match mode {
        PermissionMode::Off => PolicyDecision::Deny("AI is currently OFF".into()),
        PermissionMode::Sandbox => {
            if target.starts_with(sandbox_dir) {
                PolicyDecision::Allow
            } else {
                PolicyDecision::RequireApproval(format!(
                    "Sandbox mode: AI mutation of {} requires user approval",
                    target.display()
                ))
            }
        }
        PermissionMode::Full => PolicyDecision::Allow,
    }
}

pub fn check_shell_exec(
    actor: Actor,
    mode: PermissionMode,
    command: &str,
    cwd: &Path,
    sandbox_dir: &Path,
) -> PolicyDecision {
    if actor == Actor::User {
        return PolicyDecision::Allow;
    }
    let lowered = format!("{} ", command.to_lowercase());
    for pat in DESTRUCTIVE_CMD_PATTERNS {
        if lowered.contains(pat) {
            return PolicyDecision::Deny(format!(
                "Kernel anti-destruction guardrail blocked command matching '{pat}'"
            ));
        }
    }
    if lowered.trim() == "rm -rf /" || lowered.trim() == "rm -fr /" {
        return PolicyDecision::Deny("Kernel anti-destruction guardrail blocked root wipe".into());
    }

    match mode {
        PermissionMode::Off => PolicyDecision::Deny("AI is currently OFF".into()),
        PermissionMode::Sandbox => {
            if cwd.starts_with(sandbox_dir) && is_safe_sandbox_cmd(&lowered) {
                PolicyDecision::Allow
            } else {
                PolicyDecision::RequireApproval(format!(
                    "Sandbox mode: AI shell command `{}` requires user approval",
                    command.trim()
                ))
            }
        }
        PermissionMode::Full => PolicyDecision::Allow,
    }
}

fn is_sensitive_path(path: &Path) -> bool {
    let s = path.to_string_lossy().replace('\\', "/").to_lowercase();
    SENSITIVE_PATH_SEGMENTS.iter().any(|seg| s.contains(seg))
}

fn is_safe_sandbox_cmd(lowered: &str) -> bool {
    let cmd = lowered.trim();
    let safe_prefixes = [
        "ls ", "ls", "cat ", "head ", "tail ", "wc ", "find ", "grep ", "rg ",
        "python3 ", "python ", "node ", "pytest ", "pwd", "whoami", "uname", "df ", "free ",
    ];
    let has_shell_chain = cmd.contains("&&") || cmd.contains(';') || cmd.contains('|') || cmd.contains('>');
    !has_shell_chain && safe_prefixes.iter().any(|p| cmd == p.trim() || cmd.starts_with(p))
}
