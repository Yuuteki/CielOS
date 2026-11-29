from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from app.config import ConfigStore


class HybridLLMClient:
    """
    Unified OpenAI-compatible LLM client for CielOS:
      - Uses configured Cloud API as primary reasoning engine when enabled.
      - Automatically falls back to the OS's built-in local `ciel-inferd` (`llama-server`)
        so CielOS works 100% standalone even offline with zero host dependency.
    """

    def __init__(self, store: ConfigStore):
        self.store = store
        self._local_offline_until: float = 0.0
        self._local_ok_until: float = 0.0
        self._discovered_local_model: str | None = None

    async def probe_local(self) -> dict[str, Any]:
        cfg = self.store.config
        now = time.monotonic()
        if now < self._local_ok_until and self._discovered_local_model:
            return {"connected": True, "model": self._discovered_local_model}
        if now < self._local_offline_until:
            return {"connected": False, "model": self._discovered_local_model or cfg.local_model}
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(connect=1.5, read=5.0, write=2.0, pool=2.0),
                trust_env=False,
            ) as client:
                r = await client.get(f"{cfg.local_base_url.rstrip('/')}/models")
                if r.status_code == 200:
                    data = r.json()
                    models = data.get("data") or []
                    if models:
                        self._discovered_local_model = str(models[0].get("id") or cfg.local_model)
                    self._local_offline_until = 0.0
                    self._local_ok_until = time.monotonic() + 8.0
                    return {"connected": True, "model": self._discovered_local_model or cfg.local_model}
        except Exception:
            self._local_offline_until = time.monotonic() + 4.0
        return {"connected": False, "model": self._discovered_local_model or cfg.local_model}

    async def chat_with_tools(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1400,
        prefer_fast_local: bool = False,
    ) -> dict[str, Any]:
        """
        Returns normalized response:
        {
          "ok": bool,
          "provider": "cloud" | "local" | "none",
          "model": str,
          "content": str,
          "tool_calls": [{"id": str, "name": str, "arguments": dict}],
          "error": str | None,
        }
        """
        cfg = self.store.config
        attempts: list[tuple[str, str, str, str, float]] = []

        if prefer_fast_local:
            attempts.append(
                ("local", cfg.local_base_url, "local-no-key", self._discovered_local_model or cfg.local_model, 25.0)
            )
            if cfg.has_cloud:
                attempts.append(
                    ("cloud", cfg.cloud_base_url, cfg.cloud_api_key, cfg.cloud_model, 45.0)
                )
        else:
            if cfg.has_cloud:
                attempts.append(
                    ("cloud", cfg.cloud_base_url, cfg.cloud_api_key, cfg.cloud_model, 45.0)
                )
            attempts.append(
                ("local", cfg.local_base_url, "local-no-key", self._discovered_local_model or cfg.local_model, 35.0)
            )

        last_err: str | None = None
        for provider, base_url, api_key, model, timeout_s in attempts:
            is_local = provider == "local"
            if is_local and time.monotonic() < self._local_offline_until:
                continue
            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            body: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if tools and provider == "cloud":
                body["tools"] = tools
                body["tool_choice"] = "auto"
            elif is_local:
                body["cache_prompt"] = True

            try:
                req_timeout = (
                    httpx.Timeout(connect=1.5, read=timeout_s, write=5.0, pool=2.0)
                    if is_local
                    else httpx.Timeout(timeout_s)
                )
                async with httpx.AsyncClient(timeout=req_timeout, trust_env=not is_local) as client:
                    resp = await client.post(url, json=body, headers=headers)
                    if resp.status_code != 200:
                        last_err = f"{provider} HTTP {resp.status_code}: {resp.text[:240]}"
                        continue
                    data = resp.json()
                    msg = data["choices"][0]["message"]
                    content = str(msg.get("content") or "").strip()
                    parsed_calls: list[dict[str, Any]] = []

                    # 1. Native OpenAI tool_calls
                    raw_tcs = msg.get("tool_calls") or []
                    for tc in raw_tcs:
                        fn = tc.get("function") or {}
                        raw_args = fn.get("arguments", "{}")
                        if isinstance(raw_args, str):
                            try:
                                args_obj = json.loads(raw_args)
                            except Exception:
                                args_obj = {}
                        elif isinstance(raw_args, dict):
                            args_obj = raw_args
                        else:
                            args_obj = {}
                        parsed_calls.append(
                            {
                                "id": str(tc.get("id") or f"call_{len(parsed_calls)+1}"),
                                "name": str(fn.get("name") or ""),
                                "arguments": args_obj,
                            }
                        )

                    # 2. JSON-envelope fallback for small local models without native tool_calls
                    if not parsed_calls and tools and content:
                        json_obj = extract_json_object(content)
                        if json_obj and isinstance(json_obj.get("tool"), str):
                            parsed_calls.append(
                                {
                                    "id": "local_call_1",
                                    "name": json_obj["tool"],
                                    "arguments": json_obj.get("arguments")
                                    or json_obj.get("args")
                                    or {},
                                }
                            )
                            content = str(json_obj.get("thought") or "")

                    return {
                        "ok": True,
                        "provider": provider,
                        "model": model,
                        "content": content,
                        "tool_calls": parsed_calls,
                        "error": None,
                    }
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                if is_local:
                    self._local_offline_until = time.monotonic() + 5.0
                last_err = f"{provider} connect error: {exc}"
            except Exception as exc:
                last_err = f"{provider} error: {exc}"

        return {
            "ok": False,
            "provider": "none",
            "model": "offline",
            "content": "",
            "tool_calls": [],
            "error": last_err or "No LLM backend reachable",
        }


def extract_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                obj = json.loads(text[start : end + 1])
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None
