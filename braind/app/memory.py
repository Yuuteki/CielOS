from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class HabitMemoryStore:
    """Persistent SQLite Habit & Behavioral Observation store for CielOS."""

    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS habits (
                    id TEXT PRIMARY KEY,
                    rule TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    source TEXT NOT NULL DEFAULT 'ai',
                    confidence REAL NOT NULL DEFAULT 0.8,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS observations (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            # Seed 2 transparent default OS conventions only if table is completely empty
            count = conn.execute("SELECT COUNT(*) FROM habits").fetchone()[0]
            if count == 0:
                now = datetime.now(timezone.utc).isoformat()
                defaults = [
                    (
                        "hab_default_deps",
                        "当用户编写或运行代码提示缺少依赖包/工具时，主动安装缺失依赖并重新验证运行结果。",
                        "coding",
                        "system",
                        0.9,
                    ),
                    (
                        "hab_default_downloads",
                        "当用户打开或保存 .torrent 种子文件或磁力链接时，使用 aria2c 自动在后台下载到 ~/Downloads/Completed。",
                        "downloads",
                        "system",
                        0.9,
                    ),
                ]
                for hid, rule, cat, src, conf in defaults:
                    conn.execute(
                        "INSERT INTO habits (id, rule, category, source, confidence, enabled, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                        (hid, rule, cat, src, conf, now, now),
                    )

    def list_habits(self, only_enabled: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM habits"
        if only_enabled:
            sql += " WHERE enabled = 1"
        sql += " ORDER BY updated_at DESC"
        with self._conn() as conn:
            rows = conn.execute(sql).fetchall()
            return [
                {
                    "id": r["id"],
                    "rule": r["rule"],
                    "category": r["category"],
                    "source": r["source"],
                    "confidence": r["confidence"],
                    "enabled": bool(r["enabled"]),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def upsert_habit(
        self,
        rule: str,
        category: str = "general",
        source: str = "ai",
        confidence: float = 0.85,
        habit_id: str | None = None,
    ) -> dict[str, Any]:
        clean = rule.strip()
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            if not habit_id:
                existing = conn.execute(
                    "SELECT id FROM habits WHERE lower(rule) = lower(?)", (clean,)
                ).fetchone()
                if existing:
                    habit_id = existing["id"]
            if habit_id:
                conn.execute(
                    "UPDATE habits SET rule = ?, category = ?, confidence = ?, updated_at = ? WHERE id = ?",
                    (clean, category, confidence, now, habit_id),
                )
            else:
                habit_id = f"hab_{uuid.uuid4().hex[:10]}"
                conn.execute(
                    "INSERT INTO habits (id, rule, category, source, confidence, enabled, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                    (habit_id, clean, category, source, confidence, now, now),
                )
            row = conn.execute("SELECT * FROM habits WHERE id = ?", (habit_id,)).fetchone()
            return {
                "id": row["id"],
                "rule": row["rule"],
                "category": row["category"],
                "source": row["source"],
                "confidence": row["confidence"],
                "enabled": bool(row["enabled"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def toggle_habit(self, habit_id: str, enabled: bool) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE habits SET enabled = ?, updated_at = ? WHERE id = ?",
                (1 if enabled else 0, now, habit_id),
            )
            return cur.rowcount > 0

    def delete_habit(self, habit_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
            return cur.rowcount > 0

    def record_observation(self, kind: str, summary: str, payload_json: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO observations (id, kind, summary, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                (f"obs_{uuid.uuid4().hex[:10]}", kind, summary, payload_json, now),
            )
            conn.execute(
                "DELETE FROM observations WHERE id NOT IN "
                "(SELECT id FROM observations ORDER BY created_at DESC LIMIT 120)"
            )

    def recent_observations(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM observations ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def format_for_prompt(self) -> str:
        habits = self.list_habits(only_enabled=True)
        if not habits:
            return "(No active user habits recorded yet)"
        return "\n".join(f"- [{h['category']}] {h['rule']}" for h in habits)
