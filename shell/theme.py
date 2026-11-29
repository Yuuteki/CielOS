"""Porcelain Daylight shared GTK3 CSS theme for native CielOS system shell."""
from __future__ import annotations

PORCELAIN_CSS = b"""
* {
    font-family: "Noto Sans CJK SC", "Noto Sans", sans-serif;
}

/* ---------- Native Top Status Bar ---------- */
window.ciel-topbar {
    background-color: rgba(246, 249, 253, 0.96);
    border-bottom: 1px solid rgba(15, 23, 42, 0.10);
    color: #0f172a;
}

.topbar-brand {
    font-weight: 700;
    font-size: 13px;
    color: #0f172a;
    padding: 2px 10px;
    border-radius: 8px;
    border: none;
    background: transparent;
}
.topbar-brand:hover {
    background-color: rgba(2, 132, 199, 0.10);
    color: #0369a1;
}

.topbar-window-title {
    font-size: 12px;
    color: #475569;
    padding: 0 8px;
}

.topbar-clock {
    font-size: 12.5px;
    font-weight: 600;
    color: #1e293b;
}

.ai-pill {
    padding: 2px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid rgba(15, 23, 42, 0.10);
    background-color: #ffffff;
    color: #0f172a;
}
.ai-pill:hover {
    background-color: #f0f9ff;
    border-color: rgba(2, 132, 199, 0.35);
}
.ai-pill.ready {
    background-color: #ecfdf5;
    border-color: rgba(5, 150, 105, 0.28);
    color: #065f46;
}
.ai-pill.acting {
    background-color: #e0f2fe;
    border-color: rgba(2, 132, 199, 0.40);
    color: #0369a1;
}
.ai-pill.pending {
    background-color: #fffbeb;
    border-color: rgba(217, 119, 6, 0.45);
    color: #92400e;
}
.ai-pill.off {
    background-color: #f1f5f9;
    border-color: rgba(100, 116, 139, 0.25);
    color: #64748b;
}

.jobs-pill {
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    background-color: #eff6ff;
    border: 1px solid rgba(37, 99, 235, 0.28);
    color: #1d4ed8;
}

.perm-track {
    background-color: #e8eef5;
    border-radius: 999px;
    padding: 2px;
    border: 1px solid rgba(15, 23, 42, 0.08);
}

.perm-btn {
    padding: 1px 10px;
    min-height: 22px;
    border-radius: 999px;
    border: none;
    background: transparent;
    color: #475569;
    font-size: 11.5px;
    font-weight: 600;
}
.perm-btn:hover {
    color: #0f172a;
}
.perm-btn.active-off {
    background-color: #ffffff;
    color: #475569;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.12);
}
.perm-btn.active-sandbox {
    background-color: #ffffff;
    color: #047857;
    box-shadow: 0 1px 2px rgba(5, 150, 105, 0.18);
}
.perm-btn.active-full {
    background-color: #ffffff;
    color: #b45309;
    box-shadow: 0 1px 2px rgba(217, 119, 6, 0.22);
}

.cmdk-btn {
    padding: 2px 9px;
    min-height: 24px;
    border-radius: 8px;
    border: 1px solid rgba(15, 23, 42, 0.12);
    background-color: #ffffff;
    color: #334155;
    font-size: 11.5px;
    font-weight: 600;
}
.cmdk-btn:hover {
    background-color: #f0f9ff;
    border-color: rgba(2, 132, 199, 0.4);
    color: #0369a1;
}

/* ---------- Native Spotlight Floating Command Bar ---------- */
window.ciel-spotlight-shell {
    background-color: transparent;
}

.ciel-spotlight-card {
    background-color: rgba(255, 255, 255, 0.98);
    border: 1px solid rgba(2, 132, 199, 0.30);
    border-radius: 16px;
    box-shadow: 0 14px 36px rgba(15, 23, 42, 0.22);
    color: #0f172a;
    margin: 12px;
}

.spotlight-entry {
    font-size: 15px;
    padding: 10px 14px;
    border-radius: 10px;
    border: 1px solid rgba(15, 23, 42, 0.14);
    background-color: #f8fafc;
    color: #0f172a;
}
.spotlight-entry:focus {
    border-color: #0284c7;
    background-color: #ffffff;
}

.chip-btn {
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    background-color: #f1f5f9;
    border: 1px solid rgba(15, 23, 42, 0.08);
    color: #334155;
}
.chip-btn:hover {
    background-color: #e0f2fe;
    color: #0369a1;
}

/* ---------- Native Control Center ---------- */
window.ciel-control {
    background-color: #f6f8fc;
    color: #0f172a;
}

.card-box {
    background-color: #ffffff;
    border: 1px solid rgba(15, 23, 42, 0.09);
    border-radius: 12px;
    padding: 14px;
}

.card-title {
    font-size: 14px;
    font-weight: 700;
    color: #0f172a;
}

.muted {
    font-size: 12px;
    color: #64748b;
}

.mono {
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
}

.btn-primary {
    background-color: #0284c7;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 600;
}
.btn-primary:hover {
    background-color: #0369a1;
}

.btn-approve {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 5px 12px;
    font-weight: 600;
}
.btn-approve:hover {
    background-color: #047857;
}

.btn-danger {
    background-color: #fef2f2;
    color: #b91c1c;
    border: 1px solid rgba(185, 28, 28, 0.25);
    border-radius: 8px;
    padding: 5px 12px;
    font-weight: 600;
}
.btn-danger:hover {
    background-color: #fee2e2;
}

.btn-secondary {
    background-color: #f1f5f9;
    color: #1e293b;
    border: 1px solid rgba(15, 23, 42, 0.10);
    border-radius: 8px;
    padding: 5px 12px;
    font-weight: 600;
}
.btn-secondary:hover {
    background-color: #e2e8f0;
}

.badge-ok {
    background-color: #ecfdf5;
    color: #065f46;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11.5px;
    font-weight: 600;
}
.badge-warn {
    background-color: #fffbeb;
    color: #92400e;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11.5px;
    font-weight: 600;
}
.badge-info {
    background-color: #e0f2fe;
    color: #0369a1;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11.5px;
    font-weight: 600;
}
"""


def apply_theme() -> None:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk

    provider = Gtk.CssProvider()
    provider.load_from_data(PORCELAIN_CSS)
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
