from __future__ import annotations

import asyncio
import json
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import ConfigStore
from app.llm import HybridLLMClient, extract_json_object
from app.memory import HabitMemoryStore
from app.tools import OPENAI_OS_TOOLS, SysdToolExecutor

AGENT_SYSTEM_PROMPT = """You are Ciel (ciel-mind), the quiet autonomous intelligence embedded inside CielOS — a real standalone Linux desktop operating system (XFCE4 + Xorg + native Linux apps).

Core principles:
1. You operate a REAL Linux Desktop OS using orthogonal system tools (fs_list, fs_read, fs_write, fs_patch, fs_mkdir, fs_move, fs_delete, fs_search, shell_run, app_launch, system_inspect, memory_upsert).
2. NEVER guess or hallucinate file lists, command outputs, or system state — ALWAYS inspect via tools first.
3. For autonomous interventions (triggered by user actions):
   - Think like a brilliant, calm systems partner living inside the user's real OS.
   - If the user saved code or hit a terminal error: inspect the file, run it to reproduce, install missing Python/system packages (pip --break-system-packages / uv / sudo pacman -S --noconfirm) or patch the bug, and RE-RUN to verify exit_code == 0!
   - If the user opened/downloaded a torrent, archive, or media task: launch the right real Linux tool (e.g., aria2c in background=true) cleanly.
   - If files match a learned user habit: organize them cleanly with fs_move/fs_mkdir.
   - If the user asks to open a real app, URL, folder, or file on desktop: use app_launch (e.g., chromium, thunar, geany, xfce4-terminal, xfce4-taskmanager, xfce4-settings-manager).
   - If nothing genuinely helpful is needed, finish immediately without making noise.
4. Respect the OS permission gate: if a tool returns status='approval_required', STOP and explain cleanly what action is awaiting user approval in Sandbox mode.
5. Respond concisely in the user's language (default Chinese if events/prompts are Chinese).

If your backend does not support native function calling, emit STRICT JSON to invoke a tool:
{"thought": "...", "tool": "<tool_name>", "arguments": { ... }}
Otherwise reply with plain text when finished.
"""

RELEVANCE_GATE_PROMPT = """You are the fast relevance gate of CielOS.
Given recent user OS events and the user's learned habits, decide whether the autonomous OS agent should silently take action right now.

Respond with JSON ONLY:
{"act": true/false, "goal": "short concrete goal if act=true, else empty string", "reason": "brief reason"}

Set act=true ONLY when there is a clear, high-value autonomous opportunity:
- User saved a script/code file that may have missing packages or bugs worth verifying/fixing
- A terminal command failed (non-zero exit code) and can be diagnosed/fixed
- User opened or dropped a special file (e.g. .torrent, magnet link, archive) that implies a background task
- User dropped/created files matching an active file-organization habit
- User undid an AI action or repeatedly organized files in a new pattern (learn habit)

Set act=false for normal idle navigation, routine reading, or trivial edits where acting would be intrusive.
"""


class AutonomousMind:
    def __init__(
        self,
        store: ConfigStore,
        memory: HabitMemoryStore,
        llm: HybridLLMClient,
        tools: SysdToolExecutor,
    ):
        self.store = store
        self.memory = memory
        self.llm = llm
        self.tools = tools

        self.runs: deque[dict[str, Any]] = deque(maxlen=60)
        self.pending_approvals: dict[str, dict[str, Any]] = {}
        self._subscribers: list[asyncio.Queue[dict[str, Any]]] = []
        self._event_buffer: list[dict[str, Any]] = []
        self._debounce_task: asyncio.Task[None] | None = None
        self._active_run_lock = asyncio.Lock()
        self._cancel_requested = False
        self._observer_task: asyncio.Task[None] | None = None
        self.status: str = "idle"  # idle | observing | acting
        self.active_window: str = ""

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=128)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        if q in self._subscribers:
            self._subscribers.remove(q)

    def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = {
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        for q in list(self._subscribers):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass

    def start_observer(self) -> None:
        if self._observer_task is None or self._observer_task.done():
            self._observer_task = asyncio.create_task(self._sse_loop())

    def stop_observer(self) -> None:
        if self._observer_task and not self._observer_task.done():
            self._observer_task.cancel()

    def request_cancel(self) -> None:
        self._cancel_requested = True

    async def _sse_loop(self) -> None:
        """Continuously listens to `ciel-sysd` real OS events (inotify, PTY, file open/save, undo)."""
        while True:
            url = f"{self.store.config.sysd_url.rstrip('/')}/v1/events/stream"
            try:
                async with httpx.AsyncClient(timeout=None, trust_env=False) as client:
                    async with client.stream("GET", url) as resp:
                        async for line in resp.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            raw = line[5:].strip()
                            if not raw:
                                continue
                            try:
                                ev = json.loads(raw)
                                await self.on_os_event(ev)
                            except Exception:
                                pass
            except asyncio.CancelledError:
                return
            except Exception:
                await asyncio.sleep(2.0)

    async def on_os_event(self, ev: dict[str, Any]) -> None:
        kind = str(ev.get("kind") or "")
        actor = str(ev.get("actor") or "user")

        # Forward raw OS events to desktop subscribers too
        self.broadcast("os_event", {"event": ev})

        # Learn from Undo negative feedback immediately!
        if kind == "tx_undone":
            data = ev.get("data") or {}
            if data.get("original_actor") == "ai":
                summary = str(data.get("summary") or ev.get("summary") or "")
                self.memory.record_observation("undo_feedback", summary, json.dumps(data, ensure_ascii=False))
                self.memory.upsert_habit(
                    rule=f"用户曾撤销过自动操作「{summary}」，类似场景请谨慎并在不确定时先征求确认。",
                    category="feedback",
                    source="observed",
                    confidence=0.95,
                )
                self.broadcast("habits_updated", {"habits": self.memory.list_habits()})
            return

        # Record user manual file moves as habit learning observations
        if kind == "fs_moved" and actor == "user":
            data = ev.get("data") or {}
            src = str(data.get("src") or "")
            dst = str(data.get("dst") or "")
            if src and dst:
                self.memory.record_observation("user_move", f"{src} -> {dst}", json.dumps(data, ensure_ascii=False))
                # Detect extension -> destination directory habit automatically!
                self._maybe_distill_move_habit(src, dst)

        # Ignore AI's own events so we NEVER trigger infinite self-loops
        if actor == "ai":
            return
        if kind == "window_focus":
            title = str((ev.get("data") or {}).get("title") or ev.get("summary") or "").strip()
            if title:
                self.active_window = title[:140]
            return
        if kind in ("permission_changed", "job_started", "job_finished"):
            return

        if not self.store.config.autonomy_enabled:
            return
        mode = await self.tools.get_permission_mode()
        if mode == "off":
            return

        self._event_buffer.append(ev)
        if self._debounce_task and not self._debounce_task.done():
            self._debounce_task.cancel()
        self._debounce_task = asyncio.create_task(self._debounced_evaluate())

    def _maybe_distill_move_habit(self, src: str, dst: str) -> None:
        import os

        ext = os.path.splitext(dst)[1].lower()
        dst_dir = os.path.dirname(dst).replace("\\", "/")
        if not ext or not dst_dir:
            return
        recent = self.memory.recent_observations(limit=25)
        same_pattern = 0
        for obs in recent:
            if obs["kind"] != "user_move":
                continue
            try:
                p = json.loads(obs["payload"])
                d = str(p.get("dst") or "").replace("\\", "/")
                if os.path.splitext(d)[1].lower() == ext and os.path.dirname(d) == dst_dir:
                    same_pattern += 1
            except Exception:
                pass
        if same_pattern >= 2:
            self.memory.upsert_habit(
                rule=f"用户习惯将 {ext} 文件整理归档到目录 {dst_dir}。",
                category="files",
                source="observed",
                confidence=0.9,
            )
            self.broadcast("habits_updated", {"habits": self.memory.list_habits()})

    async def _debounced_evaluate(self) -> None:
        try:
            await asyncio.sleep(max(0.5, self.store.config.debounce_seconds))
        except asyncio.CancelledError:
            return

        batch = self._event_buffer[:]
        self._event_buffer.clear()
        if not batch or self._active_run_lock.locked():
            return

        mode = await self.tools.get_permission_mode()
        if mode == "off" or not self.store.config.autonomy_enabled:
            return

        self.status = "observing"
        self.broadcast("mind_status", {"status": "observing", "event_count": len(batch)})

        try:
            gate_input = {
                "permission_mode": mode,
                "active_habits": self.memory.list_habits(only_enabled=True),
                "recent_events": [
                    {
                        "kind": e.get("kind"),
                        "path": e.get("path"),
                        "summary": e.get("summary"),
                        "data": e.get("data"),
                    }
                    for e in batch[-8:]
                ],
            }
            res = await self.llm.chat_with_tools(
                messages=[
                    {"role": "system", "content": RELEVANCE_GATE_PROMPT},
                    {"role": "user", "content": json.dumps(gate_input, ensure_ascii=False)},
                ],
                temperature=0.0,
                max_tokens=220,
                prefer_fast_local=not self.store.config.has_cloud,
            )
            decision = extract_json_object(res.get("content") or "") if res.get("ok") else None
            if decision and decision.get("act") is True and decision.get("goal"):
                await self.run_task(
                    goal=str(decision["goal"]),
                    source="autonomous",
                    trigger_events=batch[-5:],
                )
        finally:
            if not self._active_run_lock.locked():
                self.status = "idle"
                self.broadcast("mind_status", {"status": "idle"})

    async def run_task(
        self,
        *,
        goal: str,
        source: str = "chat",
        trigger_events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """General multi-step ReAct autonomous execution loop (powers BOTH autonomy & Cmd+K chat)."""
        async with self._active_run_lock:
            self._cancel_requested = False
            self.status = "acting"
            run_id = f"run_{uuid.uuid4().hex[:10]}"
            mode = await self.tools.get_permission_mode()

            run_record: dict[str, Any] = {
                "id": run_id,
                "source": source,
                "goal": goal,
                "permission_mode": mode,
                "status": "running",
                "provider": "none",
                "model": "",
                "steps": [],
                "undo_ids": [],
                "modified_paths": [],
                "summary": "",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "finished_at": None,
            }
            self.runs.appendleft(run_record)
            self.broadcast("run_started", {"run": run_record})
            self.broadcast("mind_status", {"status": "acting", "run_id": run_id, "goal": goal})

            if mode == "off":
                run_record["status"] = "blocked"
                run_record["summary"] = "AI 权限当前处于「关闭」状态，请先在顶部状态栏切换至「沙箱」或「全部」。"
                run_record["finished_at"] = datetime.now(timezone.utc).isoformat()
                self.status = "idle"
                self.broadcast("run_finished", {"run": run_record})
                self.broadcast("mind_status", {"status": "idle"})
                return run_record

            habits_text = self.memory.format_for_prompt()
            user_ctx = f"Current AI Permission Mode: {mode}\n"
            if self.active_window:
                user_ctx += f"User Active Desktop Window: {self.active_window}\n"
            user_ctx += f"Active User Habits:\n{habits_text}\n\n"
            if trigger_events:
                user_ctx += f"Triggering OS Events:\n{json.dumps(trigger_events, ensure_ascii=False)}\n\n"
            user_ctx += f"Goal: {goal}"

            messages: list[dict[str, Any]] = [
                {"role": "system", "content": AGENT_SYSTEM_PROMPT},
                {"role": "user", "content": user_ctx},
            ]

            max_steps = max(1, min(15, self.store.config.max_agent_steps))
            final_text = ""

            for step_idx in range(1, max_steps + 1):
                if self._cancel_requested:
                    run_record["status"] = "cancelled"
                    final_text = "任务已被用户中止。"
                    break

                llm_res = await self.llm.chat_with_tools(
                    messages=messages,
                    tools=OPENAI_OS_TOOLS,
                    temperature=0.2,
                    max_tokens=1400,
                )
                run_record["provider"] = llm_res["provider"]
                run_record["model"] = llm_res["model"]

                if not llm_res["ok"]:
                    run_record["status"] = "error"
                    final_text = f"无法连接推理引擎：{llm_res['error']}。请在「系统设置」检查云端 API 配置或本地内置模型状态。"
                    break

                tool_calls = llm_res["tool_calls"]
                assistant_text = llm_res["content"]

                if not tool_calls:
                    final_text = assistant_text or "已完成检查，无需额外操作。"
                    run_record["status"] = "completed"
                    break

                # Record assistant tool request into conversation history
                if llm_res["provider"] == "cloud":
                    messages.append(
                        {
                            "role": "assistant",
                            "content": assistant_text or None,
                            "tool_calls": [
                                {
                                    "id": tc["id"],
                                    "type": "function",
                                    "function": {
                                        "name": tc["name"],
                                        "arguments": json.dumps(tc["arguments"], ensure_ascii=False),
                                    },
                                }
                                for tc in tool_calls
                            ],
                        }
                    )
                else:
                    messages.append({"role": "assistant", "content": assistant_text or json.dumps(tool_calls, ensure_ascii=False)})

                paused_for_approval = False
                for tc in tool_calls:
                    step_entry: dict[str, Any] = {
                        "step": step_idx,
                        "tool": tc["name"],
                        "arguments": tc["arguments"],
                        "status": "running",
                        "result_preview": "",
                    }
                    run_record["steps"].append(step_entry)
                    self.broadcast("run_step", {"run_id": run_id, "step": step_entry})

                    exec_res = await self.tools.execute(tc["name"], tc["arguments"])
                    step_entry["status"] = exec_res["status"]

                    if exec_res.get("undo_id"):
                        run_record["undo_ids"].append(exec_res["undo_id"])
                    if exec_res.get("modified_path"):
                        mp = exec_res["modified_path"]
                        if mp not in run_record["modified_paths"]:
                            run_record["modified_paths"].append(mp)

                    if exec_res["status"] == "approval_required":
                        appr_id = f"apr_{uuid.uuid4().hex[:10]}"
                        appr = {
                            "id": appr_id,
                            "run_id": run_id,
                            "goal": goal,
                            "tool": tc["name"],
                            "arguments": tc["arguments"],
                            "reason": str((exec_res.get("data") or {}).get("reason") or "Sandbox mode requires user confirmation"),
                            "status": "pending",
                            "created_at": datetime.now(timezone.utc).isoformat(),
                        }
                        self.pending_approvals[appr_id] = appr
                        step_entry["result_preview"] = appr["reason"]
                        self.broadcast("approval_needed", {"approval": appr})
                        run_record["status"] = "awaiting_approval"
                        final_text = f"沙箱模式拦截了高权限动作 `{tc['name']}`，已挂起等待你在通知/行动流中批准。"
                        paused_for_approval = True
                        break

                    result_json = json.dumps(exec_res["data"], ensure_ascii=False)
                    step_entry["result_preview"] = result_json[:500]
                    self.broadcast("run_step", {"run_id": run_id, "step": step_entry})

                    if llm_res["provider"] == "cloud":
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc["id"],
                                "content": result_json[:6000],
                            }
                        )
                    else:
                        messages.append(
                            {
                                "role": "user",
                                "content": f"Tool `{tc['name']}` result ({exec_res['status']}):\n{result_json[:3500]}",
                            }
                        )

                if paused_for_approval:
                    break

            if run_record["status"] == "running":
                run_record["status"] = "completed"
                final_text = final_text or "已达到最大步数并完成当前阶段操作。"

            run_record["summary"] = final_text
            run_record["finished_at"] = datetime.now(timezone.utc).isoformat()
            self.status = "idle"
            self.broadcast("run_finished", {"run": run_record})
            self.broadcast("mind_status", {"status": "idle"})
            return run_record

    async def decide_approval(self, approval_id: str, approved: bool) -> dict[str, Any]:
        appr = self.pending_approvals.get(approval_id)
        if not appr:
            raise KeyError(f"Approval '{approval_id}' not found")
        if appr["status"] != "pending":
            return appr

        if not approved:
            appr["status"] = "rejected"
            self.broadcast("approval_resolved", {"approval": appr})
            return appr

        appr["status"] = "approved"
        res = await self.tools.execute(appr["tool"], appr["arguments"], approved=True)
        appr["execution_result"] = res
        self.broadcast("approval_resolved", {"approval": appr})
        return appr
