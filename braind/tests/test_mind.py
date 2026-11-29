from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.main import create_app


@pytest.mark.asyncio
async def test_habit_memory_crud_and_undo_negative_feedback(tmp_path: Path) -> None:
    app = create_app(state_dir=tmp_path / "state")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # 1. Default habits exist and user can add/toggle/delete
        r = await client.get("/v1/habits")
        assert r.status_code == 200
        assert len(r.json()["habits"]) >= 2

        created = (
            await client.post(
                "/v1/habits",
                json={"rule": "把截图 png 归档到 ~/Pictures/Screenshots", "category": "files"},
            )
        ).json()["habit"]
        hid = created["id"]
        assert created["enabled"] is True

        await client.post(f"/v1/habits/{hid}/toggle", json={"enabled": False})
        habits = (await client.get("/v1/habits")).json()["habits"]
        assert next(h for h in habits if h["id"] == hid)["enabled"] is False

        await client.delete(f"/v1/habits/{hid}")
        habits_after = (await client.get("/v1/habits")).json()["habits"]
        assert all(h["id"] != hid for h in habits_after)

        # 2. Undo negative feedback automatically records a caution habit
        mind = app.state.mind
        await mind.on_os_event(
            {
                "kind": "tx_undone",
                "actor": "user",
                "path": "/home/ciel/Desktop/notes.md",
                "summary": "Undid Moved notes.md -> Documents/notes.md",
                "data": {"original_actor": "ai", "summary": "Moved notes.md -> Documents/notes.md"},
            }
        )
        all_h = app.state.memory.list_habits()
        assert any(h["category"] == "feedback" and "notes.md" in h["rule"] for h in all_h)

        # 3. Repeated user manual moves automatically distill an extension habit
        for name in ("a.pdf", "b.pdf"):
            await mind.on_os_event(
                {
                    "kind": "fs_moved",
                    "actor": "user",
                    "path": f"/home/ciel/Documents/Papers/{name}",
                    "summary": f"Moved {name}",
                    "data": {
                        "src": f"/home/ciel/Downloads/{name}",
                        "dst": f"/home/ciel/Documents/Papers/{name}",
                    },
                }
            )
        all_h2 = app.state.memory.list_habits()
        assert any(".pdf" in h["rule"] and "Documents/Papers" in h["rule"] for h in all_h2)


@pytest.mark.asyncio
async def test_config_persists_and_masks_cloud_api_key(tmp_path: Path) -> None:
    app = create_app(state_dir=tmp_path / "state")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        res = (
            await client.post(
                "/v1/config",
                json={
                    "cloud_enabled": True,
                    "cloud_base_url": "https://api.deepseek.com/v1",
                    "cloud_api_key": "sk-secret-1234567890abcd",
                    "cloud_model": "deepseek-chat",
                },
            )
        ).json()
        assert res["cloud_enabled"] is True
        assert res["cloud_api_key_configured"] is True
        assert "1234567890" not in json.dumps(res)
        assert res["cloud_api_key_masked"].endswith("abcd")
