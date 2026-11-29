#!/usr/bin/env python3
"""CielOS Native GTK3 Spotlight Command & Chat Overlay (bound to Alt+Space / ⌘K).

Opens instantaneously on top of ANY real Linux desktop app (Chromium, Thunar, Geany, Terminal...).
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

SHELL_DIR = os.path.dirname(os.path.abspath(__file__))
if SHELL_DIR not in sys.path:
    sys.path.insert(0, SHELL_DIR)

import api
from theme import apply_theme

PID_FILE = "/tmp/ciel-spotlight.pid"


def _toggle_existing() -> bool:
    if os.path.exists(PID_FILE):
        try:
            pid = int(open(PID_FILE, encoding="utf-8").read().strip())
            if pid != os.getpid():
                os.kill(pid, signal.SIGTERM)
                os.unlink(PID_FILE)
                return True
        except Exception:
            try:
                os.unlink(PID_FILE)
            except Exception:
                pass
    return False


class CielSpotlight(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="Ciel Spotlight")
        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
        self.get_style_context().add_class("ciel-spotlight-shell")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_default_size(680, 140)
        self.set_size_request(680, -1)

        self._last_undo_ids: list[str] = []

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("ciel-spotlight-card")
        self.add(card)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_margin_start(16)
        outer.set_margin_end(16)
        outer.set_margin_top(14)
        outer.set_margin_bottom(14)
        card.pack_start(outer, True, True, 0)

        # Header row
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_lbl = Gtk.Label(label="✦ Ciel 自主指令与对话")
        title_lbl.get_style_context().add_class("card-title")
        hdr.pack_start(title_lbl, False, False, 0)

        self.status_lbl = Gtk.Label(label="Esc 关闭 · Enter 执行")
        self.status_lbl.get_style_context().add_class("muted")
        hdr.pack_end(self.status_lbl, False, False, 0)
        outer.pack_start(hdr, False, False, 0)

        # Input row
        in_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry = Gtk.Entry()
        self.entry.get_style_context().add_class("spotlight-entry")
        self.entry.set_placeholder_text("输入任意系统指令，例如：帮我修复 ~/Projects/demo.py 的报错 / 打开浏览器 / 整理 Downloads…")
        self.entry.connect("activate", self._on_submit)
        in_row.pack_start(self.entry, True, True, 0)

        self.send_btn = Gtk.Button(label="执行")
        self.send_btn.get_style_context().add_class("btn-primary")
        self.send_btn.connect("clicked", self._on_submit)
        in_row.pack_end(self.send_btn, False, False, 0)
        outer.pack_start(in_row, False, False, 0)

        # Quick chips
        chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for text in (
            "列出 ~/Desktop 文件",
            "检查 CPU 与内存状态",
            "打开 Chromium 浏览器",
            "整理 ~/Downloads 目录",
        ):
            cb = Gtk.Button(label=text)
            cb.get_style_context().add_class("chip-btn")
            cb.connect("clicked", self._on_chip, text)
            chips_box.pack_start(cb, False, False, 0)
        outer.pack_start(chips_box, False, False, 0)

        # Result area (hidden until first query)
        self.result_scroll = Gtk.ScrolledWindow()
        self.result_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.result_scroll.set_min_content_height(180)
        self.result_scroll.set_max_content_height(320)
        self.result_scroll.set_no_show_all(True)

        self.result_view = Gtk.TextView()
        self.result_view.set_editable(False)
        self.result_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.result_view.set_left_margin(10)
        self.result_view.set_right_margin(10)
        self.result_view.set_top_margin(8)
        self.result_view.set_bottom_margin(8)
        self.result_scroll.add(self.result_view)
        outer.pack_start(self.result_scroll, True, True, 0)

        # Footer action bar
        self.action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.action_row.set_no_show_all(True)

        self.undo_btn = Gtk.Button(label="撤销本次 AI 修改")
        self.undo_btn.get_style_context().add_class("btn-danger")
        self.undo_btn.set_no_show_all(True)
        self.undo_btn.connect("clicked", self._on_undo)
        self.action_row.pack_start(self.undo_btn, False, False, 0)

        ctrl_btn = Gtk.Button(label="打开 Ciel 控制中心")
        ctrl_btn.get_style_context().add_class("btn-secondary")
        ctrl_btn.connect(
            "clicked",
            lambda *_: (
                subprocess.Popen(
                    ["python3", os.path.join(SHELL_DIR, "ciel_control.py")],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                ),
                self._quit(),
            ),
        )
        self.action_row.pack_end(ctrl_btn, False, False, 0)
        outer.pack_start(self.action_row, False, False, 0)

        self.connect("key-press-event", self._on_key)
        self.connect("destroy", self._quit)

    def _on_key(self, _win: Gtk.Widget, ev: Gdk.EventKey) -> bool:
        if ev.keyval == Gdk.KEY_Escape:
            self._quit()
            return True
        return False

    def _on_chip(self, _btn: Gtk.Button, text: str) -> None:
        self.entry.set_text(text)
        self._on_submit()

    def _set_output(self, text: str) -> None:
        buf = self.result_view.get_buffer()
        buf.set_text(text)
        self.result_scroll.show()
        self.result_view.show()

    def _on_submit(self, *_args: object) -> None:
        msg = self.entry.get_text().strip()
        if not msg:
            return
        self.entry.set_sensitive(False)
        self.send_btn.set_sensitive(False)
        self.status_lbl.set_text("✦ Ciel 正在思考与调用系统原语…")
        self._set_output("正在调用 Ciel 自主大脑执行任务，请稍候…")
        self.undo_btn.hide()
        self.action_row.show()

        def _worker() -> None:
            try:
                res = api.send_chat(msg)
                run = res.get("run") or {}
                GLib.idle_add(self._render_run, run)
            except Exception as exc:
                GLib.idle_add(self._render_error, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _render_run(self, run: dict) -> bool:
        self.entry.set_sensitive(True)
        self.send_btn.set_sensitive(True)
        self.entry.grab_focus()
        provider = run.get("provider", "local")
        model = run.get("model", "")
        status = run.get("status", "completed")
        self.status_lbl.set_text(f"完成 ({provider}: {model}) · {status}")

        lines: list[str] = []
        steps = run.get("steps") or []
        if steps:
            lines.append("【系统原语执行轨迹】")
            for st in steps:
                tool = st.get("tool", "")
                st_status = st.get("status", "")
                args_str = json.dumps(st.get("arguments") or {}, ensure_ascii=False)
                lines.append(f"  • {tool}({args_str[:100]}) -> {st_status}")
            lines.append("")
        lines.append(str(run.get("summary") or "已完成。"))
        self._set_output("\n".join(lines))

        self._last_undo_ids = list(run.get("undo_ids") or [])
        if self._last_undo_ids:
            self.undo_btn.show()
        self.action_row.show_all()
        if not self._last_undo_ids:
            self.undo_btn.hide()
        return False

    def _render_error(self, err: str) -> bool:
        self.entry.set_sensitive(True)
        self.send_btn.set_sensitive(True)
        self.status_lbl.set_text("执行出错")
        self._set_output(f"调用失败：{err}")
        return False

    def _on_undo(self, *_args: object) -> None:
        ids = list(reversed(self._last_undo_ids))
        if not ids:
            return
        self.undo_btn.set_sensitive(False)

        def _worker() -> None:
            reverted = 0
            for uid in ids:
                try:
                    api.undo_record(uid)
                    reverted += 1
                except Exception:
                    pass
            GLib.idle_add(self._set_output, f"已通过 CoW 撤销时光机回滚 {reverted} 项变更。")

        threading.Thread(target=_worker, daemon=True).start()

    def _quit(self, *_args: object) -> None:
        try:
            if os.path.exists(PID_FILE):
                os.unlink(PID_FILE)
        except Exception:
            pass
        Gtk.main_quit()


def main() -> None:
    if "--toggle" in sys.argv and _toggle_existing():
        return
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    apply_theme()
    win = CielSpotlight()
    win.show_all()
    win.present()
    win.entry.grab_focus()
    Gtk.main()


if __name__ == "__main__":
    main()
