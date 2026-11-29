# CielOS

A **standalone, Linux-based Autonomous AI Operating System** — designed to look, feel, and work like a crisp, familiar desktop OS first, with a general-purpose, event-driven autonomous agent running quietly underneath.

> *Ciel* (French for "clear sky") — calm, transparent Porcelain Daylight on the surface; quietly proactive intelligence underneath.

## Core Design

- **Real Desktop OS First**: Boot straight into a clean Linux desktop (`Files`, real `bash` PTY `Terminal`, `Editor`, real `/proc` `Activity Monitor`, `Background Tasks`, `Settings`) — zero chatbot-hero gimmicks.
- **General-Purpose Autonomous Daemon (`ciel-mind`) — Zero Hardcoded Workflows**: One unified **Observe → Decide → Act → Verify** agent loop powered by ~10 orthogonal Linux OS syscalls (`fs.*`, `shell_run`, `jobs.*`, `ui.*`, `memory.*`). Whether you write Python missing a dependency, hit a bug that needs debugging and patching, open a `.torrent` file for background downloading, or let the OS learn how you organize files — CielOS reasons, acts, verifies, and learns from your habits.
- **Status Bar Permission Gate (`ciel-sysd` — Rust)**: Switch live in the top status bar between:
  - **Off**: Pure silent Linux OS, zero observation or AI actions.
  - **Sandbox** *(default)*: Observes & plans freely; executes automatically inside `~/Sandbox`, and holds external mutations for one-click user approval.
  - **Full Autonomous**: Executes installs, multi-step code debugging/fixes, background downloads, and habit-driven organization directly — protected by automatic **CoW Undo Snapshots**, **SHA-256 Audit Logs**, and a kernel-level anti-destruction guardrail.
- **100% Standalone (Local + Cloud Hybrid)**: Ships as a self-contained bootable Linux QEMU image (`image/cielos.qcow2`) with a built-in native Linux `llama-server` (`ciel-inferd`) for offline autonomy, plus instant Cloud OpenAI-compatible API configuration in Settings for frontier-grade reasoning.

## Architecture

- `sysd/` — Rust L1 System Kernel Daemon (`ciel-sysd`, `:9001`): Full Linux VFS, Permission Gate (`OFF`/`SANDBOX`/`FULL`), CoW Undo TxFS, real Linux PTY over WebSocket, `/proc` telemetry, async Job Manager, `inotify` FS watcher, SHA-256 audit log.
- `braind/` — Python Autonomous OS Brain (`ciel-mind`, `:9002`): Debounced Event Observer, Relevance Gate, general multi-step ReAct Tool-Use Agent, SQLite Habit Memory, Cloud + Local LLM router, static L3 Desktop host.
- `desktop/` — Porcelain Daylight Spatial OS Desktop Shell (`React` + `TypeScript` + `Motion` + `xterm.js`).
- `image/` — Standalone bootable Linux QCOW2 image builder (`image/cielos.qcow2`).
- `scripts/` — Build & boot helpers (`build_os.ps1`, `boot_os.ps1`).
