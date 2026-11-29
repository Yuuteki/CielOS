#!/usr/bin/env python3
"""CielOS Plasma 6 Graphical Session Daemon.

Runs inside the user's live KDE Plasma 6 Wayland/X11 session and bridges:
1. Native OS Desktop Notifications (`libnotify` -> Plasma blurred cards with [允许执行] / [拒绝] / [一键撤销])
2. Ultra-fast loopback launcher on 127.0.0.1:9003 for the native Plasma 6 QML Top-Bar Plasmoid
   (`/open/control`, `/toggle/spotlight`) inheriting exact Wayland / D-Bus / XDG session env!
"""
from __future__ import annotations

import http.server
import os
import signal
import socketserver
import subprocess
import sys
import threading
import urllib.parse

import gi

gi.require_version("Notify", "0.7")
from gi.repository import GLib, Notify

SHELL_DIR = os.path.dirname(os.path.abspath(__file__))
if SHELL_DIR not in sys.path:
    sys.path.insert(0, SHELL_DIR)

import api

_ACTIVE_NOTIFS: list[Notify.Notification] = []
SESSION_PORT = 9003


def _spawn(cmd: list[str]) -> None:
    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def _open_control(tab: str = "autonomy") -> None:
    _spawn(["python3", os.path.join(SHELL_DIR, "ciel_control.py"), "--tab", tab])


def _toggle_spotlight() -> None:
    _spawn(["python3", os.path.join(SHELL_DIR, "ciel_spotlight.py"), "--toggle"])


class _TriggerHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        pass

    def _ok(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(b'{"status":"ok"}')

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/open/control":
            tab = (qs.get("tab") or ["autonomy"])[0]
            _open_control(tab)
            self._ok()
            return
        if parsed.path == "/toggle/spotlight":
            _toggle_spotlight()
            self._ok()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/health":
            self._ok()
            return
        self.send_response(404)
        self.end_headers()


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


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
    if run.get("source") != "autonomous":
        return False
    status = str(run.get("status") or "")
    if status != "completed":
        return False

    steps = run.get("steps") or []
    summary = str(run.get("summary") or run.get("goal") or "已完成自主任务")[:200]
    undo_ids = list(run.get("undo_ids") or [])
    if not steps and not undo_ids:
        return False

    n = Notify.Notification.new("Ciel 已自动完成", summary, "emblem-default")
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

    srv = _Server(("127.0.0.1", SESSION_PORT), _TriggerHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    api.start_mind_sse(on_sse_event)
    loop = GLib.MainLoop()
    loop.run()


if __name__ == "__main__":
    main()
