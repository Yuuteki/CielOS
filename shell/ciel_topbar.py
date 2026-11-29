#!/usr/bin/env python3
"""CielOS Native GTK3 Top Status Bar (real X11 _NET_WM_WINDOW_TYPE_DOCK with STRUT reservation).

Lives natively across the top 36px of the real Linux XFCE4 desktop:
- Left  : CielOS Applications Menu (launches real native Linux apps + Power) + live Active Window title
- Center: Real-time clock
- Right : Running Jobs badge + Live AI Status Pill + 3-way [关闭 | 沙箱 | 全部] Permission Switcher + ⌘K Spotlight
"""
from __future__ import annotations

import datetime
import os
import signal
import struct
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

BAR_HEIGHT = 36


def _spawn(cmd: list[str]) -> None:
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def _read_active_window_title() -> str:
    try:
        root_out = subprocess.check_output(
            ["xprop", "-root", "_NET_ACTIVE_WINDOW"],
            stderr=subprocess.DEVNULL,
            timeout=1.0,
            text=True,
        )
        parts = root_out.strip().split()
        if not parts:
            return "桌面"
        wid = parts[-1]
        if wid in ("0x0", "found."):
            return "桌面"
        name_out = subprocess.check_output(
            ["xprop", "-id", wid, "_NET_WM_NAME", "WM_NAME"],
            stderr=subprocess.DEVNULL,
            timeout=1.0,
            text=True,
        )
        for line in name_out.splitlines():
            if "=" in line and '"' in line:
                val = line.split("=", 1)[1].strip().strip('"')
                if val and val not in ("ciel-topbar", "xfce4-panel", "Desktop"):
                    return val[:44] + ("…" if len(val) > 44 else "")
        return "桌面"
    except Exception:
        return "桌面"


class CielTopBar(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="ciel-topbar")
        self.get_style_context().add_class("ciel-topbar")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.stick()
        self.set_keep_above(True)

        self.permission_mode = "sandbox"
        self.mind_health: dict = {}
        self.running_jobs = 0
        self._last_emitted_win = ""
        self._poll_inflight = False

        # Compute primary monitor geometry
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        geo = mon.get_geometry()
        self.screen_x = geo.x
        self.screen_y = geo.y
        self.screen_w = geo.width

        self.set_default_size(self.screen_w, BAR_HEIGHT)
        self.set_size_request(self.screen_w, BAR_HEIGHT)
        self.move(self.screen_x, self.screen_y)

        # Layout: CenterBox-like 3-zone HBox
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.set_margin_start(8)
        root.set_margin_end(10)
        root.set_margin_top(4)
        root.set_margin_bottom(4)
        self.add(root)

        # --- LEFT: App Menu + Active Window ---
        left = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.brand_btn = Gtk.Button(label="☁ CielOS")
        self.brand_btn.get_style_context().add_class("topbar-brand")
        self.brand_btn.connect("clicked", self._on_brand_clicked)
        left.pack_start(self.brand_btn, False, False, 0)

        self.win_label = Gtk.Label(label="桌面")
        self.win_label.get_style_context().add_class("topbar-window-title")
        left.pack_start(self.win_label, False, False, 0)
        root.pack_start(left, False, False, 0)

        # --- CENTER: Clock ---
        self.clock_label = Gtk.Label(label="")
        self.clock_label.get_style_context().add_class("topbar-clock")
        root.set_center_widget(self.clock_label)

        # --- RIGHT: Jobs + AI Pill + Permission Switcher + ⌘K ---
        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.jobs_btn = Gtk.Button(label="")
        self.jobs_btn.get_style_context().add_class("jobs-pill")
        self.jobs_btn.set_no_show_all(True)
        self.jobs_btn.connect("clicked", lambda *_: _spawn(["python3", os.path.join(SHELL_DIR, "ciel_control.py"), "--tab", "jobs"]))
        right.pack_start(self.jobs_btn, False, False, 0)

        self.ai_btn = Gtk.Button(label="● 正在连接 Ciel…")
        self.ai_btn.get_style_context().add_class("ai-pill")
        self.ai_btn.set_tooltip_text("打开 Ciel AI 控制中心（自治动态 / 云端算力 / 习惯记忆 / 撤销时光机）")
        self.ai_btn.connect("clicked", lambda *_: _spawn(["python3", os.path.join(SHELL_DIR, "ciel_control.py")]))
        right.pack_start(self.ai_btn, False, False, 0)

        perm_track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        perm_track.get_style_context().add_class("perm-track")
        self.perm_buttons: dict[str, Gtk.Button] = {}
        for mode, text, tip in (
            ("off", "关闭", "关闭 AI 主动感知与执行，保持纯传统 Linux 体验"),
            ("sandbox", "沙箱", "默认：仅 ~/Sandbox 内免批自动执行，其余变更弹出审批通知"),
            ("full", "全部", "全权自主执行（含装包、自动修 Bug、后台下载、整理文件），全程可一键撤销"),
        ):
            b = Gtk.Button(label=text)
            b.get_style_context().add_class("perm-btn")
            b.set_tooltip_text(tip)
            b.connect("clicked", self._on_perm_clicked, mode)
            perm_track.pack_start(b, False, False, 0)
            self.perm_buttons[mode] = b
        right.pack_start(perm_track, False, False, 0)

        cmdk_btn = Gtk.Button(label="⌘K")
        cmdk_btn.get_style_context().add_class("cmdk-btn")
        cmdk_btn.set_tooltip_text("呼出 Ciel 悬浮指令/对话栏 (Alt+Space)")
        cmdk_btn.connect("clicked", lambda *_: _spawn(["python3", os.path.join(SHELL_DIR, "ciel_spotlight.py"), "--toggle"]))
        right.pack_start(cmdk_btn, False, False, 0)

        root.pack_end(right, False, False, 0)

        self.connect("realize", self._on_realize)
        self._build_app_menu()
        self._update_clock()
        self._apply_perm_styles()

        # Timers
        GLib.timeout_add(1500, self._reapply_strut_once)
        GLib.timeout_add(1000, self._update_clock)
        GLib.timeout_add(1000, self._poll_active_window)
        GLib.timeout_add(3000, self._poll_backend_timer)
        self._poll_backend_once()

        # Subscribe to real-time SSE from ciel-mind so UI reacts instantly (MUST return False for idle_add!)
        api.start_mind_sse(lambda _ev: GLib.idle_add(self._poll_backend_once))

    def _reapply_strut_once(self) -> bool:
        self._on_realize()
        return False

    def _on_realize(self, *_args: object) -> None:
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        # Reserve top BAR_HEIGHT pixels on X11 via xprop so xfwm4 & xfdesktop shift icons/windows cleanly below!
        top = self.screen_y + BAR_HEIGHT
        try:
            xid = gdk_win.get_xid()
            strut_val = f"0,0,{top},0"
            partial_val = f"0,0,{top},0,0,0,0,0,{self.screen_x},{self.screen_x + self.screen_w - 1},0,0"
            subprocess.Popen(
                ["xprop", "-id", str(xid), "-f", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", strut_val],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.Popen(
                ["xprop", "-id", str(xid), "-f", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL", partial_val],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass

    def _build_app_menu(self) -> None:
        self.app_menu = Gtk.Menu()
        items = [
            ("所有应用程序 (App Finder)", ["xfce4-appfinder"]),
            None,
            ("文件管理器 (Thunar)", ["thunar"]),
            ("Chromium 浏览器", ["chromium", "--ozone-platform=x11", "--disable-gpu", "--disable-dev-shm-usage", "--password-store=basic", "--no-first-run"]),
            ("Linux 终端 (Terminal)", ["xfce4-terminal"]),
            ("代码编辑器 (Geany)", ["geany"]),
            ("任务管理器 (Task Manager)", ["xfce4-taskmanager"]),
            None,
            ("Ciel AI 控制中心 & 算力设置", ["python3", os.path.join(SHELL_DIR, "ciel_control.py")]),
            ("系统设置 (XFCE Settings)", ["xfce4-settings-manager"]),
            None,
            ("重新启动 CielOS", "__REBOOT__"),
            ("关机", "__POWEROFF__"),
        ]
        for entry in items:
            if entry is None:
                self.app_menu.append(Gtk.SeparatorMenuItem())
                continue
            label, cmd = entry
            mi = Gtk.MenuItem(label=label)
            if cmd == "__REBOOT__":
                mi.connect("activate", lambda *_: threading.Thread(target=api.system_power, args=("reboot",), daemon=True).start())
            elif cmd == "__POWEROFF__":
                mi.connect("activate", lambda *_: threading.Thread(target=api.system_power, args=("poweroff",), daemon=True).start())
            else:
                mi.connect("activate", lambda _w, c=cmd: _spawn(c))
            self.app_menu.append(mi)
        self.app_menu.show_all()

    def _on_brand_clicked(self, btn: Gtk.Button) -> None:
        self.app_menu.popup_at_widget(btn, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _update_clock(self) -> bool:
        now = datetime.datetime.now()
        self.clock_label.set_text(now.strftime("%m月%d日  %H:%M"))
        return True

    def _poll_active_window(self) -> bool:
        def _worker() -> None:
            title = _read_active_window_title()
            GLib.idle_add(self.win_label.set_text, title)
            if title != "桌面" and title != self._last_emitted_win:
                self._last_emitted_win = title
                api.emit_event("window_focus", f"Focused window: {title}", {"title": title})

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def _poll_backend_timer(self) -> bool:
        self._poll_backend_once()
        return True

    def _poll_backend_once(self) -> bool:
        if self._poll_inflight:
            return False
        self._poll_inflight = True

        def _worker() -> None:
            try:
                health = api.get_mind_health()
                jobs = api.get_jobs()
                running = sum(1 for j in jobs if j.get("status") == "running")
                GLib.idle_add(self._apply_backend_state, health, running)
            except Exception:
                pass
            finally:
                self._poll_inflight = False

        threading.Thread(target=_worker, daemon=True).start()
        return False

    def _apply_backend_state(self, health: dict, running_jobs: int) -> bool:
        self.mind_health = health
        self.running_jobs = running_jobs
        mode = str(health.get("permission_mode") or self.permission_mode)
        self.permission_mode = mode
        self._apply_perm_styles()

        if running_jobs > 0:
            self.jobs_btn.set_label(f"⚡ {running_jobs} 后台任务")
            self.jobs_btn.show()
        else:
            self.jobs_btn.hide()

        ctx = self.ai_btn.get_style_context()
        for cls in ("ready", "acting", "pending", "off"):
            ctx.remove_class(cls)

        pending = int(health.get("pending_approvals") or 0)
        mind_status = str(health.get("mind_status") or "idle")
        provider = str(health.get("active_provider") or "offline")

        if mode == "off":
            self.ai_btn.set_label("○ AI 已关闭")
            ctx.add_class("off")
        elif pending > 0:
            self.ai_btn.set_label(f"● {pending} 项待审批")
            ctx.add_class("pending")
        elif mind_status == "acting":
            self.ai_btn.set_label("✦ Ciel 执行中…")
            ctx.add_class("acting")
        elif mind_status == "observing":
            self.ai_btn.set_label("✦ Ciel 观察中…")
            ctx.add_class("acting")
        elif provider == "cloud":
            model = str(health.get("active_model") or "Cloud")
            short = model.split("/")[-1][:18]
            self.ai_btn.set_label(f"● 云端就绪 ({short})")
            ctx.add_class("ready")
        elif provider == "local":
            self.ai_btn.set_label("● 本地小核就绪")
            ctx.add_class("ready")
        else:
            self.ai_btn.set_label("○ 推理引擎离线")
            ctx.add_class("off")
        return False

    def _apply_perm_styles(self) -> None:
        for mode, btn in self.perm_buttons.items():
            ctx = btn.get_style_context()
            for cls in ("active-off", "active-sandbox", "active-full"):
                ctx.remove_class(cls)
            if mode == self.permission_mode:
                ctx.add_class(f"active-{mode}")

    def _on_perm_clicked(self, _btn: Gtk.Button, mode: str) -> None:
        self.permission_mode = mode
        self._apply_perm_styles()

        def _worker() -> None:
            try:
                api.set_permission(mode)
                self._poll_backend_once()
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()


def main() -> None:
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    apply_theme()
    bar = CielTopBar()
    bar.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
