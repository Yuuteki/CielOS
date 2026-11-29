# CielOS

A **standalone, native Linux Autonomous AI Operating System** — a real multi-window Linux desktop OS (`Xorg + XFCE4 + native Linux apps`) on the surface, with a general-purpose, event-driven autonomous agent (`ciel-sysd` + `ciel-mind`) running quietly underneath.

> *Ciel* (French for "clear sky") — a real, calm Porcelain Daylight Linux desktop on the surface; quietly proactive system intelligence underneath.

## Core Design

- **100% Real Native Linux Desktop OS (Zero Web-Shell Kiosk)**: Boots directly from a real Linux kernel (`7.3.x`, `systemd`) into a native `Xorg + XFCE4` Porcelain Daylight desktop with full native Linux software (`Thunar` File Manager, full `Chromium` Web Browser, `xfce4-terminal`, `Geany` IDE, `xfce4-taskmanager`, `Ristretto`, `File Roller`, `Galculator`, `aria2c`, plus any Linux GUI app installed via `pacman`).
- **Native GTK3 OS-Level AI Integration (`shell/`)**:
  - **Top Status Bar (`ciel_topbar.py`)**: Real X11 `_NET_WM_STRUT_PARTIAL` system dock featuring the CielOS Applications Menu, live active window indicator, clock, running background jobs badge, live AI status pill, **hardware-enforced 3-way Permission Switcher (`关闭 / 沙箱 / 全部`)**, and `⌘K` button.
  - **Global `Alt+Space` Spotlight (`ciel_spotlight.py`)**: Instant native GTK3 floating command & chat bar over any Linux app.
  - **Interactive Native Desktop Notifications (`ciel_notifier.py`)**: Real `libnotify` / D-Bus OS popups with clickable **`[允许执行]` / `[拒绝]`** (Sandbox mode) and **`[一键撤销]`** (Full autonomy mode) buttons.
  - **Native GTK3 Ciel Control Center (`ciel_control.py`)**: Live autonomy feed, pending approvals, Cloud OpenAI-compatible API presets (`DeepSeek` / `OpenAI` / `OpenRouter` / `Gemini`), transparent editable Habit Memory, CoW Undo Time-Machine, SHA-256 Audit Chain, and Background Jobs.
- **General-Purpose Autonomous Daemon (`ciel-mind`) — Zero Hardcoded Workflows**: One unified **Observe → Relevance Gate → Multi-Step ReAct → Verify → Learn Habit** loop operating ~12 orthogonal Linux OS primitives (`fs.*`, `shell_run`, `app_launch`, `system_inspect`, `memory_upsert`).
- **Status Bar Permission Gate (`ciel-sysd` — Rust)**:
  - **Off (`关闭`)**: Pure silent traditional Linux OS, zero observation or AI actions.
  - **Sandbox (`沙箱`)** *(default)*: Observes & plans freely; auto-executes inside `~/Sandbox`, and holds external mutations for one-click approval via native desktop notifications or Control Center.
  - **Full Autonomous (`全部`)**: Executes package installs, multi-step code debugging/fixes, background downloads, and habit-driven organization directly — protected by automatic **CoW Undo Snapshots**, **SHA-256 Audit Logs**, and a kernel-level anti-destruction guardrail.
- **100% Standalone (Local + Cloud Hybrid)**: Ships as a self-contained bootable Linux QCOW2 image (`image/cielos.qcow2`) with built-in offline `ciel-inferd` (`Ollama` + embedded `qwen2.5-1.5b-instruct-q4_k_m`), plus instant Cloud OpenAI-compatible API configuration in Ciel Control Center.

## Architecture

- `sysd/` — Rust L1 System Kernel Daemon (`ciel-sysd`, `:9001`): Full Linux VFS, Permission Gate (`OFF`/`SANDBOX`/`FULL`), CoW Undo TxFS, real Linux PTY, `/proc` telemetry, async Job Manager, noise-filtered `inotify` FS watcher, SHA-256 audit log.
- `braind/` — Python Autonomous OS Brain (`ciel-mind`, `:9002`): Debounced Event Observer, active-window context, Relevance Gate, general multi-step ReAct Tool-Use Agent (`app_launch` + `fs_*` + `shell_run`), SQLite Habit Memory, Cloud + Local LLM router.
- `shell/` — Native GTK3 CielOS System Shell & XFCE4 Porcelain Daylight desktop configurator (`ciel_topbar.py`, `ciel_spotlight.py`, `ciel_notifier.py`, `ciel_control.py`, `setup_xfce_desktop.sh`, `generate_wallpaper.py`).
- `desktop/` — Optional web-accessible diagnostic mirror served at `http://127.0.0.1:19002`.
- `image/` — Standalone bootable Arch Linux `glibc` QCOW2 image builder (`image/cielos.qcow2`).
- `scripts/` — Build & boot helpers (`scripts/build_os.ps1`, `scripts/boot_os.ps1`).

## Quick Start

```powershell
# Boot standalone CielOS 2.1 native Linux Desktop OS (QEMU WHPX + GTK)
.\scripts\boot_os.ps1

# Rebuild standalone Linux QCOW2 image from scratch
.\scripts\build_os.ps1
```
