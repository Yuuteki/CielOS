from __future__ import annotations

from typing import Any

import httpx

from app.config import ConfigStore
from app.memory import HabitMemoryStore

# Orthogonal, general-purpose Linux OS tools exposed to the autonomous agent.
# Zero hardcoded domain plugins — any OS task composes naturally from these primitives.
OPENAI_OS_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "fs_list",
            "description": "Deterministically list real files and directories on the Linux filesystem (default '~' = user home, or '/' for system root).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path (e.g. '~', '~/Desktop', '~/Downloads', '~/Projects', '/etc')"},
                    "recursive": {"type": "boolean", "description": "Recursively list subdirectories"},
                    "limit": {"type": "integer", "description": "Max entries to return (default 200)"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_read",
            "description": "Read text/code/config contents of a file on disk.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_write",
            "description": "Create or overwrite a file (automatically recorded with CoW Undo snapshot).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_patch",
            "description": "Replace an exact target snippet in an existing file with replacement text (preferred for bug fixes; auto-recorded for CoW Undo).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "target": {"type": "string"},
                    "replacement": {"type": "string"},
                },
                "required": ["path", "target", "replacement"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_mkdir",
            "description": "Create a directory (and missing parents).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_move",
            "description": "Move or rename a file or directory (auto-recorded for CoW Undo).",
            "parameters": {
                "type": "object",
                "properties": {
                    "src": {"type": "string"},
                    "dst": {"type": "string"},
                },
                "required": ["src", "dst"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_delete",
            "description": "Delete a file or directory (auto-backed up for CoW Undo).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fs_search",
            "description": "Search filenames and file text contents under a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "path": {"type": "string", "description": "Root path to search, default '~'"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "shell_run",
            "description": (
                "Execute a real Linux bash command. Use background=false for running/debugging scripts, "
                "installing packages (pip/uv/apt/npm), running tests, or inspecting state. "
                "Use background=true for long-running tasks like aria2c downloads, dev servers, or conversions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "cwd": {"type": "string", "description": "Working directory, default '~'"},
                    "background": {"type": "boolean", "description": "Run asynchronously in Background Jobs queue"},
                    "label": {"type": "string", "description": "Human-friendly task label when background=true"},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "system_inspect",
            "description": "Inspect real Linux system CPU/RAM/Disk metrics, top /proc processes, and active background jobs.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "app_launch",
            "description": (
                "Launch a real native Linux GUI application on the user's desktop "
                "(e.g. 'chromium https://github.com', 'thunar ~/Downloads', 'geany ~/Projects/app.py', 'xfce4-terminal')."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "GUI app command line to launch on DISPLAY=:0"},
                    "label": {"type": "string", "description": "Short human label"},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_upsert",
            "description": "Save or refine a learned user habit/preference rule in persistent Habit Memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string", "description": "Clear, concise habit rule in user's language"},
                    "category": {"type": "string", "description": "Category e.g. files, coding, downloads, workflow"},
                },
                "required": ["rule"],
            },
        },
    },
]


class SysdToolExecutor:
    """Dispatches AI agent tool calls strictly through Rust `ciel-sysd` permission gate."""

    def __init__(self, store: ConfigStore, memory: HabitMemoryStore):
        self.store = store
        self.memory = memory

    @property
    def base(self) -> str:
        return self.store.config.sysd_url.rstrip("/")

    async def get_permission_mode(self) -> str:
        try:
            async with httpx.AsyncClient(timeout=3.0, trust_env=False) as c:
                r = await c.get(f"{self.base}/v1/permission")
                if r.status_code == 200:
                    return str(r.json().get("mode", "sandbox"))
        except Exception:
            pass
        return "sandbox"

    async def execute(
        self,
        name: str,
        args: dict[str, Any],
        *,
        approved: bool = False,
    ) -> dict[str, Any]:
        """
        Executes one OS tool via `ciel-sysd` as `actor="ai"`.
        Returns {"status": "ok" | "approval_required" | "denied" | "error", "data": ..., "undo_id": ..., "modified_path": ...}
        """
        if name == "memory_upsert":
            rule = str(args.get("rule", "")).strip()
            if not rule:
                return {"status": "error", "data": {"error": "Empty habit rule"}}
            saved = self.memory.upsert_habit(
                rule=rule,
                category=str(args.get("category") or "general"),
                source="ai",
            )
            return {"status": "ok", "data": saved}

        async with httpx.AsyncClient(timeout=90.0, trust_env=False) as c:
            if name == "fs_list":
                r = await c.get(
                    f"{self.base}/v1/fs/list",
                    params={
                        "path": str(args.get("path") or "~"),
                        "recursive": str(bool(args.get("recursive", False))).lower(),
                        "limit": int(args.get("limit") or 200),
                        "actor": "user" if approved else "ai",
                    },
                )
            elif name == "fs_read":
                r = await c.get(
                    f"{self.base}/v1/fs/read",
                    params={
                        "path": str(args.get("path") or ""),
                        "actor": "user" if approved else "ai",
                    },
                )
            elif name == "fs_search":
                r = await c.get(
                    f"{self.base}/v1/fs/search",
                    params={
                        "q": str(args.get("query") or ""),
                        "path": str(args.get("path") or "~"),
                        "actor": "user" if approved else "ai",
                    },
                )
            elif name == "fs_write":
                r = await c.post(
                    f"{self.base}/v1/fs/write",
                    json={
                        "path": str(args.get("path") or ""),
                        "content": str(args.get("content") or ""),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "fs_patch":
                r = await c.post(
                    f"{self.base}/v1/fs/patch",
                    json={
                        "path": str(args.get("path") or ""),
                        "target": str(args.get("target") or ""),
                        "replacement": str(args.get("replacement") or ""),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "fs_mkdir":
                r = await c.post(
                    f"{self.base}/v1/fs/mkdir",
                    json={
                        "path": str(args.get("path") or ""),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "fs_move":
                r = await c.post(
                    f"{self.base}/v1/fs/move",
                    json={
                        "src": str(args.get("src") or ""),
                        "dst": str(args.get("dst") or ""),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "fs_delete":
                r = await c.post(
                    f"{self.base}/v1/fs/delete",
                    json={
                        "path": str(args.get("path") or ""),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "shell_run":
                r = await c.post(
                    f"{self.base}/v1/shell/run",
                    json={
                        "command": str(args.get("command") or ""),
                        "cwd": str(args.get("cwd") or "~"),
                        "background": bool(args.get("background", False)),
                        "label": args.get("label"),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "app_launch":
                gui_cmd = str(args.get("command") or "").strip()
                if not gui_cmd:
                    return {"status": "error", "data": {"error": "Empty app command"}}
                wrapped = (
                    'PID_ENV=$(pgrep -x plasmashell | head -n 1); [ -n "$PID_ENV" ] || PID_ENV=$(pgrep -x kded6 | head -n 1); '
                    'eval "$(tr \'\\0\' \'\\n\' < /proc/$PID_ENV/environ '
                    '| grep -E \'^(DISPLAY|WAYLAND_DISPLAY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|XAUTHORITY|LANG|LC_ALL)=\' '
                    '| sed \'s/^/export /\')"; '
                    f"nohup bash -lc {repr(gui_cmd)} >/tmp/ciel-app-launch.log 2>&1 </dev/null &"
                )
                r = await c.post(
                    f"{self.base}/v1/shell/run",
                    json={
                        "command": wrapped,
                        "cwd": "~",
                        "background": False,
                        "label": str(args.get("label") or f"Launch {gui_cmd}"),
                        "actor": "ai",
                        "approved": approved,
                    },
                )
            elif name == "system_inspect":
                m = (await c.get(f"{self.base}/v1/system/metrics")).json()
                p = (await c.get(f"{self.base}/v1/system/processes", params={"limit": 15})).json()
                j = (await c.get(f"{self.base}/v1/jobs")).json()
                return {
                    "status": "ok",
                    "data": {"metrics": m, "top_processes": p.get("processes", []), "jobs": j.get("jobs", [])},
                }
            else:
                return {"status": "error", "data": {"error": f"Unknown tool '{name}'"}}

        payload = r.json() if r.content else {}
        if r.status_code == 202 and payload.get("status") == "approval_required":
            return {"status": "approval_required", "data": payload}
        if r.status_code == 403:
            return {"status": "denied", "data": payload}
        if r.status_code >= 400:
            return {"status": "error", "data": payload}

        undo_obj = payload.get("undo") if isinstance(payload, dict) else None
        undo_id = undo_obj.get("id") if isinstance(undo_obj, dict) else None
        mod_path = payload.get("path") if isinstance(payload, dict) else None
        if not mod_path and name == "fs_move":
            mod_path = str(args.get("dst") or "")
        return {
            "status": "ok",
            "data": payload,
            "undo_id": undo_id,
            "modified_path": mod_path,
        }
