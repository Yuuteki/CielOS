# CielOS

A **standalone, GPU-accelerated, native Linux Autonomous AI Operating System** — built to match Ubuntu-grade everyday usability out of the box (`KDE Plasma 6 + Wayland + VirGL 3D GPU + PipeWire Audio + fcitx5 Chinese Pinyin + full native software suite`), with a general-purpose, event-driven autonomous agent (`ciel-sysd` + `ciel-mind`) seamlessly integrated into the OS layer.

> *Ciel* (French for "clear sky") — Porcelain Daylight & real GPU Liquid Glass on the surface; quietly proactive system intelligence underneath.

## Core Design (CielOS 3.0)

- **Complete Everyday Linux Desktop OS (Ubuntu-Grade Out of the Box)**:
  - **100% Localized Chinese (`zh_CN.UTF-8`) + Native Chinese Input (`fcitx5` Pinyin + zhwiki)**: Type Chinese anywhere with `Ctrl + Space`.
  - **VirGL 3D GPU Acceleration + Adaptive 1:1 Resolution + Real Audio**: Hardware-accelerated KWin 6 Wayland Kawase Blur, `virtio-vga-gl` (`edid=on` dynamically resizes the guest desktop 1:1 whenever you drag the QEMU window border or toggle fullscreen with `Ctrl + Alt + F`), and real stereo audio via `virtio-sound-pci` + `PipeWire`.
  - **Full Native Software Suite Preinstalled**: **Dolphin** File Manager, **Firefox** & **Chromium** Web Browsers, **VS Code (`code`)**, **Kate** IDE, **Konsole** Terminal, **VLC** Media Player, **Okular** PDF Reader, **Gwenview** Image Viewer, **Spectacle** Screenshot, **Ark** Archive Manager, **qBittorrent** + `aria2`, **Discover** Graphical Software Store, **Plasma System Monitor**, and complete **KDE System Settings**.
- **Native KDE Plasma 6 QML AI Integration (`shell/plasmoid/org.cielos.status/`)**:
  - **Frosted Top Status Bar**: `CielOS` App Launcher, Global Application Menu, centered clock, native System Tray (Network, Volume, `fcitx5` IME, Clipboard, Notifications), plus our **native QML CielOS widget**:
    - Live AI status pill (`● 本地小核就绪` / `● 云端就绪` / `✦ Ciel 执行中`)
    - **Hardware-enforced 3-way Permission Switcher (`关闭 / 沙箱 / 全部`)**
    - **`⌘K` Spotlight trigger**
  - **Global `Alt + Space` Frameless Spotlight (`ciel_spotlight.py`)**: Instant command & chat overlay above any Linux app.
  - **Interactive Native Desktop Notifications (`ciel_session_daemon.py`)**: Real Plasma notifications with clickable **`[允许执行]` / `[拒绝]`** (Sandbox) and **`[一键撤销]`** (Full autonomy) buttons.
  - **Ciel AI Control Center (`ciel_control.py`)**: Cloud API presets (`DeepSeek` / `OpenAI` / `OpenRouter` / `Gemini`) + **1-click API connectivity & latency test**, embedded offline Ollama engine status, transparent editable Habit Memory, CoW Undo Time-Machine, SHA-256 Audit Chain, and Background Jobs.
- **General-Purpose Autonomous Daemon (`ciel-sysd` Rust + `ciel-mind` Python)**:
  - Single unified **Observe → Relevance Gate → Multi-Step ReAct → Verify → Learn Habit** loop operating orthogonal Linux primitives (`fs.*`, `shell_run`, `app_launch`, `system_inspect`, `memory_upsert`) — zero hardcoded scenario plugins.
  - **100% Standalone**: Boots independently from `image/cielos.qcow2` with embedded offline `qwen2.5-1.5b-instruct-q4_k_m` (`OLLAMA_KEEP_ALIVE=3m`), plus instant Cloud API upgrade in Control Center.

## Architecture

- `sysd/` — Rust L1 System Kernel Daemon (`ciel-sysd`, `:9001`): Full Linux VFS, Permission Gate (`OFF`/`SANDBOX`/`FULL`) + anti-destruction guardrail, CoW Undo TxFS, PTY, `/proc` telemetry, async Job Manager, noise-filtered `inotify` watcher, SHA-256 hash-chained audit log.
- `braind/` — Python Autonomous OS Brain (`ciel-mind`, `:9002`): Debounced Event Observer, Relevance Gate, ReAct Agent, SQLite Habit Memory, Cloud + Local LLM router & API connectivity tester (`/v1/config/test`).
- `shell/` — Native Plasma 6 QML Top-Bar Plasmoid (`shell/plasmoid/org.cielos.status/`), Porcelain Daylight Plasma 6 configurator (`setup_plasma_desktop.sh`), 4 high-res KDE wallpaper packages (`generate_wallpaper.py`), Graphical Session & Notification Daemon (`ciel_session_daemon.py`), Frameless Spotlight (`ciel_spotlight.py`), and Ciel AI Control Center (`ciel_control.py`).
- `image/` — Standalone bootable 20 GiB Arch Linux `glibc` QCOW2 builder (`image/cielos.qcow2`).
- `scripts/` — Auto-scaled WHPX + VirGL + VirtIO Sound launcher (`scripts/boot_os.ps1`) and image builder (`scripts/build_os.ps1`).

## Quick Start

```powershell
# Boot CielOS 3.0 (auto-scales vCPU/RAM to host, enables VirGL 3D GPU + Audio + Adaptive Resolution)
.\scripts\boot_os.ps1

# Fallback if your host GPU driver has OpenGL issues
.\scripts\boot_os.ps1 -SoftwareGL

# Rebuild standalone image from scratch
.\scripts\build_os.ps1
```
