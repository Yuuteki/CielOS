from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent import AutonomousMind
from app.config import ROOT_DIR, ConfigStore
from app.llm import HybridLLMClient
from app.memory import HabitMemoryStore
from app.tools import SysdToolExecutor


class ChatReq(BaseModel):
    message: str = Field(..., min_length=1)


class HabitCreateReq(BaseModel):
    rule: str = Field(..., min_length=2)
    category: str = "general"


class HabitToggleReq(BaseModel):
    enabled: bool


class ApprovalDecisionReq(BaseModel):
    approved: bool


def create_app(state_dir: Path | None = None) -> FastAPI:
    default_state = Path(
        os.getenv(
            "CIEL_STATE_DIR",
            str(Path(os.getenv("CIEL_HOME_DIR", str(ROOT_DIR))) / ".ciel_state"),
        )
    )
    resolved_state = state_dir or default_state
    store = ConfigStore(resolved_state)
    memory = HabitMemoryStore(resolved_state / "habits.db")
    llm = HybridLLMClient(store)
    tools = SysdToolExecutor(store, memory)
    mind = AutonomousMind(store, memory, llm, tools)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        mind.start_observer()
        try:
            yield
        finally:
            mind.stop_observer()

    app = FastAPI(title="CielOS Autonomous Brain (ciel-mind)", version="2.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.store = store
    app.state.memory = memory
    app.state.llm = llm
    app.state.mind = mind

    @app.get("/v1/health")
    async def health() -> dict[str, Any]:
        local_info = await llm.probe_local()
        mode = await tools.get_permission_mode()
        cfg = store.config
        return {
            "status": "ok",
            "service": "ciel-mind",
            "version": "2.0.0",
            "mind_status": mind.status,
            "permission_mode": mode,
            "autonomy_enabled": cfg.autonomy_enabled,
            "active_provider": "cloud" if cfg.has_cloud else ("local" if local_info["connected"] else "offline"),
            "active_model": cfg.cloud_model if cfg.has_cloud else local_info["model"],
            "cloud_configured": cfg.has_cloud,
            "local_connected": local_info["connected"],
            "local_model": local_info["model"],
            "pending_approvals": sum(1 for a in mind.pending_approvals.values() if a["status"] == "pending"),
            "habits_count": len(memory.list_habits(only_enabled=True)),
        }

    @app.get("/v1/config")
    async def get_config() -> dict[str, Any]:
        return store.config.public_dict()

    @app.post("/v1/config")
    async def update_config(patch: dict[str, Any]) -> dict[str, Any]:
        updated = store.update(patch)
        return updated.public_dict()

    @app.post("/v1/config/test")
    async def test_cloud_config(payload: dict[str, Any] | None = None) -> dict[str, Any]:
        import time as _time
        import httpx as _httpx

        body = payload or {}
        cfg = store.config
        base_url = str(body.get("cloud_base_url") or cfg.cloud_base_url).strip().rstrip("/")
        api_key = str(body.get("cloud_api_key") or cfg.cloud_api_key).strip()
        model = str(body.get("cloud_model") or cfg.cloud_model).strip()
        if not base_url or not api_key or not model:
            return {"ok": False, "error": "请先填写 Base URL、Model 与 API Key"}
        t0 = _time.perf_counter()
        try:
            async with _httpx.AsyncClient(timeout=20.0) as client:
                r = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": "Reply OK"}],
                        "max_tokens": 5,
                        "temperature": 0.0,
                    },
                )
                ms = round((_time.perf_counter() - t0) * 1000)
                if r.status_code >= 400:
                    return {"ok": False, "latency_ms": ms, "error": f"HTTP {r.status_code}: {r.text[:200]}"}
                data = r.json()
                reply = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or "OK"
                return {"ok": True, "latency_ms": ms, "model": data.get("model") or model, "reply": str(reply).strip()[:40]}
        except Exception as exc:
            ms = round((_time.perf_counter() - t0) * 1000)
            return {"ok": False, "latency_ms": ms, "error": str(exc)[:220]}

    @app.post("/v1/chat")
    async def chat(req: ChatReq) -> dict[str, Any]:
        run = await mind.run_task(goal=req.message, source="chat")
        return {"run": run}

    @app.get("/v1/runs")
    async def list_runs() -> dict[str, Any]:
        return {"runs": list(mind.runs)}

    @app.post("/v1/mind/stop")
    async def stop_run() -> dict[str, Any]:
        mind.request_cancel()
        return {"status": "cancel_requested"}

    @app.get("/v1/approvals")
    async def list_approvals() -> dict[str, Any]:
        items = sorted(
            mind.pending_approvals.values(),
            key=lambda x: x["created_at"],
            reverse=True,
        )
        return {"approvals": items}

    @app.post("/v1/approvals/{approval_id}/decide")
    async def decide_approval(approval_id: str, req: ApprovalDecisionReq) -> dict[str, Any]:
        try:
            res = await mind.decide_approval(approval_id, req.approved)
            return {"approval": res}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/v1/habits")
    async def list_habits() -> dict[str, Any]:
        return {"habits": memory.list_habits()}

    @app.post("/v1/habits")
    async def create_habit(req: HabitCreateReq) -> dict[str, Any]:
        h = memory.upsert_habit(rule=req.rule, category=req.category, source="user", confidence=1.0)
        mind.broadcast("habits_updated", {"habits": memory.list_habits()})
        return {"habit": h}

    @app.post("/v1/habits/{habit_id}/toggle")
    async def toggle_habit(habit_id: str, req: HabitToggleReq) -> dict[str, Any]:
        if not memory.toggle_habit(habit_id, req.enabled):
            raise HTTPException(status_code=404, detail="Habit not found")
        mind.broadcast("habits_updated", {"habits": memory.list_habits()})
        return {"status": "ok"}

    @app.delete("/v1/habits/{habit_id}")
    async def delete_habit(habit_id: str) -> dict[str, Any]:
        if not memory.delete_habit(habit_id):
            raise HTTPException(status_code=404, detail="Habit not found")
        mind.broadcast("habits_updated", {"habits": memory.list_habits()})
        return {"status": "ok"}

    @app.get("/v1/mind/stream")
    async def mind_stream():
        q = mind.subscribe()

        async def gen():
            try:
                yield f"event: connected\ndata: {json.dumps({'status': mind.status})}\n\n"
                while True:
                    try:
                        msg = await asyncio.wait_for(q.get(), timeout=15.0)
                        yield f"event: mind\ndata: {json.dumps(msg, ensure_ascii=False)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                mind.unsubscribe(q)

        return StreamingResponse(gen(), media_type="text/event-stream")

    # Serve prebuilt CielOS Desktop statically at `/`
    desktop_dist = ROOT_DIR / "desktop" / "dist"
    if (desktop_dist / "index.html").is_file():
        assets_dir = desktop_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/", include_in_schema=False)
        async def serve_root():
            return FileResponse(str(desktop_dist / "index.html"))

    return app


app = create_app()
