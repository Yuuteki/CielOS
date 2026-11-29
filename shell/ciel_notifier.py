#!/usr/bin/env python3
"""CielOS Native Linux Desktop Notification Bridge (libnotify / D-Bus org.freedesktop.Notifications).

Streams `ciel-mind` SSE events and surfaces real interactive desktop notifications:
- Sandbox `approval_needed` -> popup with `[允许执行]` & `[拒绝]` buttons!
- Autonomous `run_finished` -> popup with summary & `[一键撤销]` (if files changed) or `[查看详情]`!
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading

import gi

gi.require_version("Notify", "0.7")
from gi.repository import GLib, Notify

SHELL_DIR = os.path.dirname(os.path.abspath(__file__))
if SHELL_DIR not in sys.path:
    sys.path.insert(0, SHELL_DIR)

import api

_ACTIVE_NOTIFS: list[Notify.Notification] = []


def _open_control(tab: str = "autonomy") -> None:
    try:
        subprocess.Popen(
            ["python3", os.path.join(SHELL_DIR, "ciel_control.py"), "--tab", tab],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def _show_approval_notification(appr: dict) -> bool:
    appr_id = str(appr.get("id") or "")
    tool = str(appr.get("tool") or "")
    reason = str(appr.get("reason") or "沙箱外系统变更请求审批")
    goal = str(appr.get("goal") or "")

    n = Notify.Notification.new(
        f"Ciel 请求审批（沙箱模式）· {tool}",
        f"{goal}\n{reason}",
        "dialog-question",
    )
    n.set_urgency(Notify.Urgency.NORMAL)

    def on_approve(_notif: object, _action: str) -> None:
        threading.Thread(target=api.decide_approval, args=(appr_id, True), daemon=True).start()

    def on_deny(_notif: object, _action: str) -> None:
        threading.Thread(target=api.decide_approval, args=(appr_id, False), daemon=True).start()

    n.add_action("approve", "允许执行", on_approve)
    n.add_action("deny", "拒绝", on_deny)
    n.add_action("open", "查看详情", lambda *_: _open_control("autonomy"))
    n.connect("closed", lambda x: _ACTIVE_NOTIFS.remove(x) if x in _ACTIVE_NOTIFS else None)
    _ACTIVE_NOTIFS.append(n)
    try:
        n.show()
    except Exception:
        pass
    return False


def _show_run_finished_notification(run: dict) -> bool:
    # Notify automatically for autonomous interventions (avoid spamming chat replies)
    if run.get("source") != "autonomous":
        return False
    status = str(run.get("status") or "")
    if status not in ("completed", "awaiting_approval"):
        return False
    if status == "awaiting_approval":
        return False  # approval_needed already notified

    steps = run.get("steps") or []
    summary = str(run.get("summary") or run.get("goal") or "已完成自主任务")[:200]
    undo_ids = list(run.get("undo_ids") or [])

    if not steps and not undo_ids:
        return False

    n = Notify.Notification.new(
        "Ciel 已自动完成",
        summary,
        "emblem-default",
    )
    n.set_urgency(Notify.Urgency.LOW)

    if undo_ids:
        def on_undo(_notif: object, _action: str) -> None:
            def _do() -> None:
                for uid in reversed(undo_ids):
                    try:
                        api.undo_record(uid)
                    except Exception:
                        pass
                done = Notify.Notification.new("CielOS 时光机", "已一键撤销刚才的 AI 变更并记录习惯反馈。", "edit-undo")
                try:
                    done.show()
                except Exception:
                    pass

            threading.Thread(target=_do, daemon=True).start()

        n.add_action("undo", "一键撤销", on_undo)

    n.add_action("open", "打开控制中心", lambda *_: _open_control("autonomy"))
    n.connect("closed", lambda x: _ACTIVE_NOTIFS.remove(x) if x in _ACTIVE_NOTIFS else None)
    _ACTIVE_NOTIFS.append(n)
    try:
        n.show()
    except Exception:
        pass
    return False


def on_sse_event(msg: dict) -> None:
    ev_type = msg.get("type")
    if ev_type == "approval_needed" and isinstance(msg.get("approval"), dict):
        GLib.idle_add(_show_approval_notification, msg["approval"])
    elif ev_type == "run_finished" and isinstance(msg.get("run"), dict):
        GLib.idle_add(_show_run_finished_notification, msg["run"])


def main() -> None:
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    Notify.init("CielOS")
    api.start_mind_sse(on_sse_event)
    loop = GLib.MainLoop()
    loop.run()


if __name__ == "__main__":
    main()
