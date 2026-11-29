#!/usr/bin/env python3
"""CielOS Native GTK3 AI Control Center.

Normal native Linux window managed by xfwm4, providing:
1. 自治动态与审批 (Live Autonomous Runs, Sandbox Approve/Deny, Emergency Stop)
2. AI 算力配置 (Cloud OpenAI-compatible API presets + Embedded Offline Local Engine)
3. 习惯记忆库 (Transparent Editable Habit Memory)
4. 撤销时光机 & 安全审计链 (1-Click CoW Undo + SHA-256 Audit Verification)
5. 后台任务 (Background Jobs e.g. aria2c downloads)
"""
from __future__ import annotations

import json
import os
import signal
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

SHELL_DIR = os.path.dirname(os.path.abspath(__file__))
if SHELL_DIR not in sys.path:
    sys.path.insert(0, SHELL_DIR)

import api
from theme import apply_theme

CLOUD_PRESETS = [
    ("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat"),
    ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("OpenRouter", "https://openrouter.ai/api/v1", "anthropic/claude-3.5-sonnet"),
    ("Gemini Compat", "https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash"),
]


class CielControlCenter(Gtk.Window):
    def __init__(self, initial_tab: str = "autonomy") -> None:
        super().__init__(title="Ciel AI 控制中心 · CielOS")
        self.get_style_context().add_class("ciel-control")
        self.set_default_size(940, 650)
        self.set_position(Gtk.WindowPosition.CENTER)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_start(14)
        root.set_margin_end(14)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        self.add(root)

        # Header banner
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title = Gtk.Label(label="☁ CielOS · 系统级自主 AI 控制中心")
        title.get_style_context().add_class("card-title")
        hdr.pack_start(title, False, False, 0)

        self.hdr_badge = Gtk.Label(label="正在加载状态…")
        self.hdr_badge.get_style_context().add_class("badge-info")
        hdr.pack_start(self.hdr_badge, False, False, 0)

        refresh_btn = Gtk.Button(label="刷新")
        refresh_btn.get_style_context().add_class("btn-secondary")
        refresh_btn.connect("clicked", lambda *_: self.refresh_all_async())
        hdr.pack_end(refresh_btn, False, False, 0)

        stop_btn = Gtk.Button(label="紧急中止 AI")
        stop_btn.get_style_context().add_class("btn-danger")
        stop_btn.connect("clicked", lambda *_: threading.Thread(target=api.stop_mind, daemon=True).start())
        hdr.pack_end(stop_btn, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # Notebook tabs
        self.notebook = Gtk.Notebook()
        root.pack_start(self.notebook, True, True, 0)

        self._build_autonomy_tab()
        self._build_models_tab()
        self._build_habits_tab()
        self._build_undo_audit_tab()
        self._build_jobs_tab()

        tab_map = {"autonomy": 0, "models": 1, "habits": 2, "undo": 3, "jobs": 4}
        self.notebook.set_current_page(tab_map.get(initial_tab, 0))

        self.connect("destroy", Gtk.main_quit)
        self._refresh_inflight = False
        self.refresh_all_async()
        api.start_mind_sse(lambda _ev: GLib.idle_add(self.refresh_all_async))

    # ---------------- TAB 1: Autonomy & Approvals ----------------
    def _build_autonomy_tab(self) -> None:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.autonomy_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.autonomy_box.set_margin_start(12)
        self.autonomy_box.set_margin_end(12)
        self.autonomy_box.set_margin_top(12)
        self.autonomy_box.set_margin_bottom(12)
        scroll.add(self.autonomy_box)
        self.notebook.append_page(scroll, Gtk.Label(label="自治动态与审批"))

    def _render_autonomy(self, approvals: list[dict], runs: list[dict]) -> None:
        for child in self.autonomy_box.get_children():
            self.autonomy_box.remove(child)

        pending = [a for a in approvals if a.get("status") == "pending"]
        if pending:
            p_lbl = Gtk.Label(label=f"待你审批的沙箱外高权限操作 ({len(pending)})", xalign=0)
            p_lbl.get_style_context().add_class("card-title")
            self.autonomy_box.pack_start(p_lbl, False, False, 0)
            for a in pending:
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                card.get_style_context().add_class("card-box")
                top = Gtk.Label(label=f"工具: {a.get('tool')}   ·   目标: {a.get('goal')}", xalign=0)
                top.set_line_wrap(True)
                card.pack_start(top, False, False, 0)
                args_lbl = Gtk.Label(label=json.dumps(a.get("arguments") or {}, ensure_ascii=False), xalign=0)
                args_lbl.get_style_context().add_class("mono")
                args_lbl.set_line_wrap(True)
                card.pack_start(args_lbl, False, False, 0)
                reason = Gtk.Label(label=str(a.get("reason") or ""), xalign=0)
                reason.get_style_context().add_class("muted")
                card.pack_start(reason, False, False, 0)
                btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                ok_b = Gtk.Button(label="允许执行")
                ok_b.get_style_context().add_class("btn-approve")
                ok_b.connect("clicked", self._decide_approval, a["id"], True)
                no_b = Gtk.Button(label="拒绝")
                no_b.get_style_context().add_class("btn-danger")
                no_b.connect("clicked", self._decide_approval, a["id"], False)
                btns.pack_start(ok_b, False, False, 0)
                btns.pack_start(no_b, False, False, 0)
                card.pack_start(btns, False, False, 0)
                self.autonomy_box.pack_start(card, False, False, 0)

        r_lbl = Gtk.Label(label=f"最近 AI 自主执行与对话记录 ({len(runs)})", xalign=0)
        r_lbl.get_style_context().add_class("card-title")
        self.autonomy_box.pack_start(r_lbl, False, False, 0)

        if not runs:
            empty = Gtk.Label(
                label="当前暂无 AI 执行记录。在桌面终端运行报错代码、往 ~/Downloads 放文件、或按 Alt+Space 即可触发 Ciel 自主干活。",
                xalign=0,
            )
            empty.get_style_context().add_class("muted")
            empty.set_line_wrap(True)
            self.autonomy_box.pack_start(empty, False, False, 0)
        else:
            for run in runs[:20]:
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
                card.get_style_context().add_class("card-box")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                src = "自主感知" if run.get("source") == "autonomous" else "指令对话"
                g = Gtk.Label(label=f"[{src}] {run.get('goal')}", xalign=0)
                g.set_line_wrap(True)
                row.pack_start(g, True, True, 0)
                st = Gtk.Label(label=f"{run.get('status')} · {run.get('provider')}")
                st.get_style_context().add_class("badge-ok" if run.get("status") == "completed" else "badge-warn")
                row.pack_end(st, False, False, 0)
                card.pack_start(row, False, False, 0)

                for step in run.get("steps") or []:
                    sl = Gtk.Label(
                        label=f"  ↳ {step.get('tool')}({json.dumps(step.get('arguments') or {}, ensure_ascii=False)[:90]}) => {step.get('status')}",
                        xalign=0,
                    )
                    sl.get_style_context().add_class("mono")
                    sl.set_line_wrap(True)
                    card.pack_start(sl, False, False, 0)

                if run.get("summary"):
                    sm = Gtk.Label(label=str(run["summary"])[:320], xalign=0)
                    sm.get_style_context().add_class("muted")
                    sm.set_line_wrap(True)
                    card.pack_start(sm, False, False, 0)

                undo_ids = list(run.get("undo_ids") or [])
                if undo_ids:
                    ub = Gtk.Button(label=f"一键撤销本次变更 ({len(undo_ids)})")
                    ub.get_style_context().add_class("btn-danger")
                    ub.connect("clicked", self._undo_many, undo_ids)
                    hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
                    hb.pack_start(ub, False, False, 0)
                    card.pack_start(hb, False, False, 0)

                self.autonomy_box.pack_start(card, False, False, 0)
        self.autonomy_box.show_all()

    def _decide_approval(self, _btn: Gtk.Button, appr_id: str, approved: bool) -> None:
        def _w() -> None:
            try:
                api.decide_approval(appr_id, approved)
            finally:
                GLib.idle_add(self.refresh_all_async)

        threading.Thread(target=_w, daemon=True).start()

    def _undo_many(self, _btn: Gtk.Button, ids: list[str]) -> None:
        def _w() -> None:
            for uid in reversed(ids):
                try:
                    api.undo_record(uid)
                except Exception:
                    pass
            GLib.idle_add(self.refresh_all_async)

        threading.Thread(target=_w, daemon=True).start()

    # ---------------- TAB 2: AI Compute (Cloud API + Local) ----------------
    def _build_models_tab(self) -> None:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(14)
        box.set_margin_end(14)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        scroll.add(box)

        # Local built-in card
        local_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        local_card.get_style_context().add_class("card-box")
        lt = Gtk.Label(label="OS 内置离线推理引擎（零宿主机依赖保底）", xalign=0)
        lt.get_style_context().add_class("card-title")
        local_card.pack_start(lt, False, False, 0)
        self.local_status_lbl = Gtk.Label(label="正在检测内置 Ollama 引擎…", xalign=0)
        self.local_status_lbl.get_style_context().add_class("mono")
        local_card.pack_start(self.local_status_lbl, False, False, 0)
        box.pack_start(local_card, False, False, 0)

        # Cloud API card
        cloud_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        cloud_card.get_style_context().add_class("card-box")
        ct = Gtk.Label(label="云端大模型 API 配置（OpenAI 兼容，配置后自动作为主力推理）", xalign=0)
        ct.get_style_context().add_class("card-title")
        cloud_card.pack_start(ct, False, False, 0)

        presets_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        presets_row.pack_start(Gtk.Label(label="快捷预设："), False, False, 0)
        for name, url, model in CLOUD_PRESETS:
            pb = Gtk.Button(label=name)
            pb.get_style_context().add_class("chip-btn")
            pb.connect("clicked", self._apply_preset, url, model)
            presets_row.pack_start(pb, False, False, 0)
        cloud_card.pack_start(presets_row, False, False, 0)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.cloud_enable_chk = Gtk.CheckButton(label="启用云端 API 作为主力算力（断网自动回退本地小核）")
        grid.attach(self.cloud_enable_chk, 0, 0, 2, 1)

        self.autonomy_chk = Gtk.CheckButton(label="启用后台主动感知与自主决策（遵循顶部状态栏权限设置）")
        grid.attach(self.autonomy_chk, 0, 1, 2, 1)

        grid.attach(Gtk.Label(label="Base URL：", xalign=1), 0, 2, 1, 1)
        self.url_entry = Gtk.Entry()
        self.url_entry.set_hexpand(True)
        grid.attach(self.url_entry, 1, 2, 1, 1)

        grid.attach(Gtk.Label(label="Model：", xalign=1), 0, 3, 1, 1)
        self.model_entry = Gtk.Entry()
        self.model_entry.set_hexpand(True)
        grid.attach(self.model_entry, 1, 3, 1, 1)

        grid.attach(Gtk.Label(label="API Key：", xalign=1), 0, 4, 1, 1)
        self.key_entry = Gtk.Entry()
        self.key_entry.set_visibility(False)
        self.key_entry.set_placeholder_text("留空表示保持已保存的 Key 不变")
        self.key_entry.set_hexpand(True)
        grid.attach(self.key_entry, 1, 4, 1, 1)
        cloud_card.pack_start(grid, False, False, 0)

        save_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        save_btn = Gtk.Button(label="保存算力配置")
        save_btn.get_style_context().add_class("btn-primary")
        save_btn.connect("clicked", self._save_config)
        save_row.pack_start(save_btn, False, False, 0)

        test_btn = Gtk.Button(label="测试云端连通性")
        test_btn.get_style_context().add_class("btn-secondary")
        test_btn.connect("clicked", self._test_cloud_config)
        save_row.pack_start(test_btn, False, False, 0)

        self.save_msg_lbl = Gtk.Label(label="", xalign=0)
        self.save_msg_lbl.get_style_context().add_class("muted")
        self.save_msg_lbl.set_line_wrap(True)
        save_row.pack_start(self.save_msg_lbl, True, True, 0)
        cloud_card.pack_start(save_row, False, False, 0)

        box.pack_start(cloud_card, False, False, 0)
        self.notebook.append_page(scroll, Gtk.Label(label="AI 算力配置"))

    def _apply_preset(self, _btn: Gtk.Button, url: str, model: str) -> None:
        self.url_entry.set_text(url)
        self.model_entry.set_text(model)
        self.cloud_enable_chk.set_active(True)

    def _render_config(self, health: dict, cfg: dict) -> None:
        local_ok = bool(health.get("local_connected"))
        local_model = str(health.get("local_model") or cfg.get("local_model") or "")
        self.local_status_lbl.set_text(
            f"状态：{'运行中 ✓（纯离线可用）' if local_ok else '未连接'}   ·   "
            f"地址：{cfg.get('local_base_url', 'http://127.0.0.1:8081/v1')}   ·   模型：{local_model}"
        )
        if not self.url_entry.has_focus():
            self.url_entry.set_text(str(cfg.get("cloud_base_url") or ""))
        if not self.model_entry.has_focus():
            self.model_entry.set_text(str(cfg.get("cloud_model") or ""))
        self.cloud_enable_chk.set_active(bool(cfg.get("cloud_enabled")))
        self.autonomy_chk.set_active(bool(cfg.get("autonomy_enabled", True)))
        masked = str(cfg.get("cloud_api_key_masked") or "")
        self.key_entry.set_placeholder_text(f"已配置 ({masked})，留空保持不变" if masked else "粘贴你的云端 API Key…")

    def _save_config(self, *_args: object) -> None:
        patch = {
            "cloud_enabled": self.cloud_enable_chk.get_active(),
            "autonomy_enabled": self.autonomy_chk.get_active(),
            "cloud_base_url": self.url_entry.get_text().strip(),
            "cloud_model": self.model_entry.get_text().strip(),
        }
        key = self.key_entry.get_text().strip()
        if key:
            patch["cloud_api_key"] = key
        self.save_msg_lbl.set_text("正在保存…")

        def _w() -> None:
            try:
                api.update_config(patch)
                GLib.idle_add(self.key_entry.set_text, "")
                GLib.idle_add(self.save_msg_lbl.set_text, "已保存并即时生效 ✓")
                GLib.idle_add(self.refresh_all_async)
            except Exception as exc:
                GLib.idle_add(self.save_msg_lbl.set_text, f"保存失败：{exc}")

        threading.Thread(target=_w, daemon=True).start()

    def _test_cloud_config(self, *_args: object) -> None:
        payload = {
            "cloud_base_url": self.url_entry.get_text().strip(),
            "cloud_model": self.model_entry.get_text().strip(),
        }
        key = self.key_entry.get_text().strip()
        if key:
            payload["cloud_api_key"] = key
        self.save_msg_lbl.set_text("正在测速云端 API…")

        def _w() -> None:
            try:
                res = api.test_cloud_config(payload)
                if res.get("ok"):
                    GLib.idle_add(
                        self.save_msg_lbl.set_text,
                        f"连接成功 ✓ · {res.get('latency_ms', 0)}ms · {res.get('model', '')}",
                    )
                else:
                    GLib.idle_add(self.save_msg_lbl.set_text, f"连接失败：{res.get('error', '未知错误')}")
            except Exception as exc:
                GLib.idle_add(self.save_msg_lbl.set_text, f"测速异常：{exc}")

        threading.Thread(target=_w, daemon=True).start()

    # ---------------- TAB 3: Habit Memory ----------------
    def _build_habits_tab(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_margin_start(14)
        outer.set_margin_end(14)
        outer.set_margin_top(12)
        outer.set_margin_bottom(12)

        add_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.habit_cat = Gtk.ComboBoxText()
        for cid, cname in (("files", "文件整理"), ("coding", "开发编程"), ("downloads", "下载习惯"), ("workflow", "工作流")):
            self.habit_cat.append(cid, cname)
        self.habit_cat.set_active(0)
        add_row.pack_start(self.habit_cat, False, False, 0)

        self.habit_entry = Gtk.Entry()
        self.habit_entry.set_placeholder_text("添加个人习惯，例如：把 ~/Downloads 里的 .pdf 自动归档到 ~/Documents/Papers")
        add_row.pack_start(self.habit_entry, True, True, 0)

        add_btn = Gtk.Button(label="+ 添加习惯")
        add_btn.get_style_context().add_class("btn-primary")
        add_btn.connect("clicked", self._add_habit)
        add_row.pack_end(add_btn, False, False, 0)
        outer.pack_start(add_row, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.habits_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(self.habits_box)
        outer.pack_start(scroll, True, True, 0)

        self.notebook.append_page(outer, Gtk.Label(label="习惯记忆库"))

    def _add_habit(self, *_args: object) -> None:
        rule = self.habit_entry.get_text().strip()
        if len(rule) < 2:
            return
        cat = self.habit_cat.get_active_id() or "files"
        self.habit_entry.set_text("")

        def _w() -> None:
            try:
                api.add_habit(rule, cat)
            finally:
                GLib.idle_add(self.refresh_all_async)

        threading.Thread(target=_w, daemon=True).start()

    def _render_habits(self, habits: list[dict]) -> None:
        for c in self.habits_box.get_children():
            self.habits_box.remove(c)
        for h in habits:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.get_style_context().add_class("card-box")
            sw = Gtk.Switch()
            sw.set_active(bool(h.get("enabled")))
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("state-set", self._toggle_habit, h["id"])
            card.pack_start(sw, False, False, 0)

            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            rl = Gtk.Label(label=str(h.get("rule") or ""), xalign=0)
            rl.set_line_wrap(True)
            vb.pack_start(rl, False, False, 0)
            ml = Gtk.Label(label=f"分类: {h.get('category')}  ·  来源: {h.get('source')}", xalign=0)
            ml.get_style_context().add_class("muted")
            vb.pack_start(ml, False, False, 0)
            card.pack_start(vb, True, True, 0)

            db = Gtk.Button(label="删除")
            db.get_style_context().add_class("btn-danger")
            db.set_valign(Gtk.Align.CENTER)
            db.connect("clicked", self._delete_habit, h["id"])
            card.pack_end(db, False, False, 0)
            self.habits_box.pack_start(card, False, False, 0)
        self.habits_box.show_all()

    def _toggle_habit(self, _sw: Gtk.Switch, state: bool, hid: str) -> bool:
        threading.Thread(target=api.toggle_habit, args=(hid, state), daemon=True).start()
        return False

    def _delete_habit(self, _btn: Gtk.Button, hid: str) -> None:
        def _w() -> None:
            try:
                api.delete_habit(hid)
            finally:
                GLib.idle_add(self.refresh_all_async)

        threading.Thread(target=_w, daemon=True).start()

    # ---------------- TAB 4: CoW Undo & SHA-256 Audit ----------------
    def _build_undo_audit_tab(self) -> None:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.undo_audit_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.undo_audit_box.set_margin_start(14)
        self.undo_audit_box.set_margin_end(14)
        self.undo_audit_box.set_margin_top(12)
        self.undo_audit_box.set_margin_bottom(12)
        scroll.add(self.undo_audit_box)
        self.notebook.append_page(scroll, Gtk.Label(label="撤销时光机 & 审计链"))

    def _render_undo_audit(self, undos: list[dict], audit_v: dict, audits: list[dict]) -> None:
        for c in self.undo_audit_box.get_children():
            self.undo_audit_box.remove(c)

        # Audit banner
        ab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ab.get_style_context().add_class("card-box")
        valid = bool(audit_v.get("valid"))
        total = int(audit_v.get("total") or 0)
        al = Gtk.Label(
            label=f"SHA-256 防篡改内核审计链：{'完整无篡改 ✓' if valid else '检测到异常 ✗'}   ·   共 {total} 条记录",
            xalign=0,
        )
        al.get_style_context().add_class("card-title")
        ab.pack_start(al, True, True, 0)
        self.undo_audit_box.pack_start(ab, False, False, 0)

        # Undo list
        ul = Gtk.Label(label=f"CoW 文件变更撤销时光机 ({len(undos)})", xalign=0)
        ul.get_style_context().add_class("card-title")
        self.undo_audit_box.pack_start(ul, False, False, 0)

        if not undos:
            empty = Gtk.Label(label="暂无文件修改快照。AI 或系统写入/修改/移动/删除文件时会自动留存快照。", xalign=0)
            empty.get_style_context().add_class("muted")
            self.undo_audit_box.pack_start(empty, False, False, 0)
        else:
            for u in undos[:25]:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row.get_style_context().add_class("card-box")
                txt = Gtk.Label(
                    label=f"[{u.get('actor')}] {u.get('kind')} · {u.get('summary')}",
                    xalign=0,
                )
                txt.set_line_wrap(True)
                row.pack_start(txt, True, True, 0)
                if u.get("undone"):
                    done_l = Gtk.Label(label="已撤销")
                    done_l.get_style_context().add_class("muted")
                    row.pack_end(done_l, False, False, 0)
                else:
                    ub = Gtk.Button(label="一键撤销")
                    ub.get_style_context().add_class("btn-danger")
                    ub.connect("clicked", self._undo_many, [u["id"]])
                    row.pack_end(ub, False, False, 0)
                self.undo_audit_box.pack_start(row, False, False, 0)

        # Recent audit entries
        al2 = Gtk.Label(label="最近审计日志", xalign=0)
        al2.get_style_context().add_class("card-title")
        self.undo_audit_box.pack_start(al2, False, False, 0)
        for a in audits[:15]:
            el = Gtk.Label(
                label=f"#{a.get('seq')} [{a.get('actor')}] {a.get('action')} -> {a.get('target')} ({a.get('status')})  sha256:{str(a.get('hash',''))[:12]}",
                xalign=0,
            )
            el.get_style_context().add_class("mono")
            self.undo_audit_box.pack_start(el, False, False, 0)

        self.undo_audit_box.show_all()

    # ---------------- TAB 5: Background Jobs ----------------
    def _build_jobs_tab(self) -> None:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.jobs_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.jobs_box.set_margin_start(14)
        self.jobs_box.set_margin_end(14)
        self.jobs_box.set_margin_top(12)
        self.jobs_box.set_margin_bottom(12)
        scroll.add(self.jobs_box)
        self.notebook.append_page(scroll, Gtk.Label(label="后台任务队列"))

    def _render_jobs(self, jobs: list[dict]) -> None:
        for c in self.jobs_box.get_children():
            self.jobs_box.remove(c)
        if not jobs:
            empty = Gtk.Label(label="暂无后台任务（例如 AI 自动拉起的 aria2c 种子下载、开发服务器等都会在此展示）。", xalign=0)
            empty.get_style_context().add_class("muted")
            self.jobs_box.pack_start(empty, False, False, 0)
        else:
            for j in jobs[:20]:
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
                card.get_style_context().add_class("card-box")
                top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                top.pack_start(Gtk.Label(label=f"{j.get('label') or j.get('command')}  ({j.get('status')})", xalign=0), True, True, 0)
                if j.get("status") == "running":
                    sb = Gtk.Button(label="停止")
                    sb.get_style_context().add_class("btn-danger")
                    sb.connect("clicked", self._stop_job, j["id"])
                    top.pack_end(sb, False, False, 0)
                card.pack_start(top, False, False, 0)
                cmd_l = Gtk.Label(label=str(j.get("command") or ""), xalign=0)
                cmd_l.get_style_context().add_class("mono")
                card.pack_start(cmd_l, False, False, 0)
                self.jobs_box.pack_start(card, False, False, 0)
        self.jobs_box.show_all()

    def _stop_job(self, _btn: Gtk.Button, jid: str) -> None:
        def _w() -> None:
            try:
                api.stop_job(jid)
            finally:
                GLib.idle_add(self.refresh_all_async)

        threading.Thread(target=_w, daemon=True).start()

    # ---------------- Global Refresh ----------------
    def refresh_all_async(self) -> bool:
        if self._refresh_inflight:
            return False
        self._refresh_inflight = True

        def _w() -> None:
            try:
                health = api.get_mind_health()
                cfg = api.get_config()
                approvals = api.get_approvals()
                runs = api.get_runs()
                habits = api.get_habits()
                undos = api.get_undo_history()
                audit_v = api.verify_audit()
                audits = api.get_audit(20)
                jobs = api.get_jobs()
                GLib.idle_add(self._apply_all, health, cfg, approvals, runs, habits, undos, audit_v, audits, jobs)
            except Exception as exc:
                GLib.idle_add(self.hdr_badge.set_text, f"连接异常: {exc}")
            finally:
                self._refresh_inflight = False

        threading.Thread(target=_w, daemon=True).start()
        return False

    def _apply_all(self, health, cfg, approvals, runs, habits, undos, audit_v, audits, jobs) -> bool:
        mode_zh = {"off": "关闭", "sandbox": "沙箱", "full": "全部"}.get(health.get("permission_mode", "sandbox"), "沙箱")
        prov = "云端" if health.get("active_provider") == "cloud" else "本地小核"
        self.hdr_badge.set_text(f"权限：{mode_zh}  ·  主力：{prov} ({health.get('active_model', '')})")
        self._render_autonomy(approvals, runs)
        self._render_config(health, cfg)
        self._render_habits(habits)
        self._render_undo_audit(undos, audit_v, audits)
        self._render_jobs(jobs)
        return False


def main() -> None:
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    apply_theme()
    tab = "autonomy"
    if "--tab" in sys.argv:
        idx = sys.argv.index("--tab")
        if idx + 1 < len(sys.argv):
            tab = sys.argv[idx + 1]
    win = CielControlCenter(initial_tab=tab)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
