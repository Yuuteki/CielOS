from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parents[2]


class MindConfig(BaseModel):
    sysd_url: str = Field(default_factory=lambda: os.getenv("CIEL_SYSD_URL", "http://127.0.0.1:9001"))
    local_base_url: str = Field(
        default_factory=lambda: os.getenv("CIEL_LOCAL_LLM_URL", "http://127.0.0.1:8081/v1")
    )
    local_model: str = Field(
        default_factory=lambda: os.getenv("CIEL_LOCAL_LLM_MODEL", "qwen2.5-1.5b-instruct-q4_k_m")
    )
    cloud_enabled: bool = Field(
        default_factory=lambda: bool(os.getenv("CIEL_CLOUD_API_KEY", "").strip())
    )
    cloud_base_url: str = Field(
        default_factory=lambda: os.getenv("CIEL_CLOUD_BASE_URL", "https://api.openai.com/v1")
    )
    cloud_api_key: str = Field(default_factory=lambda: os.getenv("CIEL_CLOUD_API_KEY", ""))
    cloud_model: str = Field(default_factory=lambda: os.getenv("CIEL_CLOUD_MODEL", "gpt-4o-mini"))
    autonomy_enabled: bool = True
    debounce_seconds: float = 2.0
    max_agent_steps: int = 8

    @property
    def has_cloud(self) -> bool:
        return self.cloud_enabled and bool(self.cloud_api_key.strip()) and bool(self.cloud_base_url.strip())

    def public_dict(self) -> dict[str, Any]:
        d = self.model_dump()
        key = self.cloud_api_key.strip()
        if len(key) > 8:
            d["cloud_api_key_masked"] = f"{key[:4]}…{key[-4:]}"
        elif key:
            d["cloud_api_key_masked"] = "••••"
        else:
            d["cloud_api_key_masked"] = ""
        d["cloud_api_key_configured"] = bool(key)
        d.pop("cloud_api_key", None)
        return d


class ConfigStore:
    def __init__(self, state_dir: Path):
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = state_dir / "mind_config.json"
        self.config = self._load()

    def _load(self) -> MindConfig:
        if self.file_path.is_file():
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                return MindConfig(**raw)
            except Exception:
                pass
        return MindConfig()

    def save(self) -> None:
        self.file_path.write_text(
            json.dumps(self.config.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def update(self, patch: dict[str, Any]) -> MindConfig:
        data = self.config.model_dump()
        for k, v in patch.items():
            if k not in data:
                continue
            # Keep existing API key if UI sends empty string when not editing the key
            if k == "cloud_api_key" and (v is None or v == ""):
                continue
            data[k] = v
        self.config = MindConfig(**data)
        self.save()
        return self.config
