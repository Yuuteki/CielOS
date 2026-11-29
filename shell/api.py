"""Zero-proxy loopback HTTP & SSE client for CielOS native GTK3 shell components."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable

SYSD_URL = os.getenv("CIEL_SYSD_URL", "http://127.0.0.1:9001").rstrip("/")
MIND_URL = os.getenv("CIEL_MIND_URL", "http://127.0.0.1:9002").rstrip("/")

# Bypass any system HTTP_PROXY for local OS IPC
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _req(
    method: str,
    url: str,
    body: dict[str, Any] | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {"error": raw or str(exc)}
        raise RuntimeError(f"HTTP {exc.code}: {payload}") from exc


# ---------- ciel-sysd ----------

def get_permission() -> dict[str, Any]:
    return _req("GET", f"{SYSD_URL}/v1/permission", timeout=10.0)


def set_permission(mode: str) -> dict[str, Any]:
    return _req("POST", f"{SYSD_URL}/v1/permission", {"mode": mode}, timeout=10.0)


def emit_event(kind: str, summary: str, data: dict[str, Any] | None = None, path: str | None = None) -> None:
    try:
        _req(
            "POST",
            f"{SYSD_URL}/v1/events/emit",
            {"kind": kind, "actor": "user", "path": path, "summary": summary, "data": data or {}},
            timeout=2.0,
        )
    except Exception:
        pass


def get_jobs() -> list[dict[str, Any]]:
    return list(_req("GET", f"{SYSD_URL}/v1/jobs", timeout=10.0).get("jobs", []))


def stop_job(job_id: str) -> dict[str, Any]:
    return _req("POST", f"{SYSD_URL}/v1/jobs/{job_id}/stop", {}, timeout=10.0)


def get_undo_history() -> list[dict[str, Any]]:
    data = _req("GET", f"{SYSD_URL}/v1/undo", timeout=10.0)
    return list(data.get("items") or data.get("records") or [])


def undo_record(undo_id: str) -> dict[str, Any]:
    return _req("POST", f"{SYSD_URL}/v1/undo/{undo_id}", {}, timeout=15.0)


def get_audit(limit: int = 80) -> list[dict[str, Any]]:
    return list(_req("GET", f"{SYSD_URL}/v1/audit?limit={limit}", timeout=10.0).get("entries", []))


def verify_audit() -> dict[str, Any]:
    return _req("GET", f"{SYSD_URL}/v1/audit/verify", timeout=10.0)


def system_power(action: str) -> dict[str, Any]:
    return _req("POST", f"{SYSD_URL}/v1/system/power", {"action": action}, timeout=10.0)


# ---------- ciel-mind ----------

def get_mind_health() -> dict[str, Any]:
    return _req("GET", f"{MIND_URL}/v1/health", timeout=15.0)


def get_config() -> dict[str, Any]:
    return _req("GET", f"{MIND_URL}/v1/config", timeout=10.0)


def update_config(patch: dict[str, Any]) -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/config", patch, timeout=10.0)


def test_cloud_config(payload: dict[str, Any]) -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/config/test", payload, timeout=25.0)


def send_chat(message: str) -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/chat", {"message": message}, timeout=120.0)


def get_runs() -> list[dict[str, Any]]:
    return list(_req("GET", f"{MIND_URL}/v1/runs", timeout=10.0).get("runs", []))


def stop_mind() -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/mind/stop", {}, timeout=10.0)


def get_approvals() -> list[dict[str, Any]]:
    return list(_req("GET", f"{MIND_URL}/v1/approvals", timeout=10.0).get("approvals", []))


def decide_approval(approval_id: str, approved: bool) -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/approvals/{approval_id}/decide", {"approved": approved}, timeout=30.0)


def get_habits() -> list[dict[str, Any]]:
    return list(_req("GET", f"{MIND_URL}/v1/habits", timeout=10.0).get("habits", []))


def add_habit(rule: str, category: str = "files") -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/habits", {"rule": rule, "category": category}, timeout=5.0)


def toggle_habit(habit_id: str, enabled: bool) -> dict[str, Any]:
    return _req("POST", f"{MIND_URL}/v1/habits/{habit_id}/toggle", {"enabled": enabled}, timeout=5.0)


def delete_habit(habit_id: str) -> dict[str, Any]:
    return _req("DELETE", f"{MIND_URL}/v1/habits/{habit_id}", None, timeout=5.0)


def start_mind_sse(on_event: Callable[[dict[str, Any]], None]) -> threading.Thread:
    """Starts a daemon thread streaming JSON events from ciel-mind `/v1/mind/stream`."""

    def _worker() -> None:
        while True:
            try:
                req = urllib.request.Request(
                    f"{MIND_URL}/v1/mind/stream",
                    headers={"Accept": "text/event-stream"},
                    method="GET",
                )
                with _OPENER.open(req, timeout=60.0) as resp:
                    while True:
                        raw = resp.readline()
                        if not raw:
                            break
                        line = raw.decode("utf-8", errors="replace").strip()
                        if not line.startswith("data:"):
                            continue
                        payload_str = line[5:].strip()
                        if not payload_str:
                            continue
                        try:
                            payload = json.loads(payload_str)
                            if isinstance(payload, dict):
                                on_event(payload)
                        except Exception:
                            pass
            except Exception:
                time.sleep(2.0)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t
