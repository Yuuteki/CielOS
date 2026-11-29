#!/usr/bin/env bash
# Configure real native Porcelain Daylight XFCE4 Linux Desktop for user `ciel`.
set -euo pipefail

CIEL_HOME="/home/ciel"
XFCONF_DIR="$CIEL_HOME/.config/xfce4/xfconf/xfce-perchannel-xml"
PANEL_DIR="$CIEL_HOME/.config/xfce4/panel"
TERM_DIR="$CIEL_HOME/.config/xfce4/terminal"
GTK3_DIR="$CIEL_HOME/.config/gtk-3.0"
AUTOSTART_DIR="$CIEL_HOME/.config/autostart"
BG_PATH="/usr/share/backgrounds/cielos/porcelain_daylight.png"

mkdir -p "$XFCONF_DIR" "$PANEL_DIR" "$TERM_DIR" "$GTK3_DIR" "$AUTOSTART_DIR" \
  "$CIEL_HOME/.local/share/applications" \
  "$CIEL_HOME"/{Desktop,Documents,Downloads,Projects,Pictures,Sandbox,.ciel_state}

# 1. Generate Porcelain Daylight 1440x900 wallpaper
python3 /opt/ciel/shell/generate_wallpaper.py "$BG_PATH"

# 2. Install native .desktop entries for Ciel AI Control Center & Spotlight
cat > /usr/share/applications/ciel-control.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Ciel AI 控制中心
GenericName=Autonomous OS AI Control Center
Comment=配置云端大模型 API、管理习惯记忆、查看自治轨迹与一键撤销
Exec=python3 /opt/ciel/shell/ciel_control.py
Icon=weather-few-clouds
Terminal=false
Categories=System;Settings;Utility;
EOF

cat > /usr/share/applications/ciel-spotlight.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Ciel 悬浮指令栏
GenericName=Ciel AI Command Palette
Comment=随时呼出 Ciel 自主对话与系统指令 (Alt+Space)
Exec=python3 /opt/ciel/shell/ciel_spotlight.py --toggle
Icon=system-search
Terminal=false
Categories=System;Utility;
EOF

# 3. Autostart native GTK3 Ciel Top Bar + Desktop Notification Bridge inside XFCE4 session
cat > "$AUTOSTART_DIR/ciel-topbar.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CielOS Top Status Bar
Exec=python3 /opt/ciel/shell/ciel_topbar.py
OnlyShowIn=XFCE;
X-GNOME-Autostart-enabled=true
EOF

cat > "$AUTOSTART_DIR/ciel-notifier.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CielOS AI Desktop Notification Bridge
Exec=python3 /opt/ciel/shell/ciel_notifier.py
OnlyShowIn=XFCE;
X-GNOME-Autostart-enabled=true
EOF

# 4. Crisp Porcelain Daylight GTK3 user styling (modern bottom floating dock + clean desktop labels)
cat > "$GTK3_DIR/gtk.css" <<'EOF'
.xfce4-panel {
    background-color: rgba(255, 255, 255, 0.90);
    border: 1px solid rgba(15, 23, 42, 0.10);
    border-radius: 16px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
    padding: 3px 6px;
}

.xfce4-panel button {
    border-radius: 10px;
    padding: 4px;
    transition: all 120ms ease;
}

.xfce4-panel button:hover {
    background-color: rgba(2, 132, 199, 0.12);
}

.xfce4-panel button:checked,
.xfce4-panel button:active {
    background-color: rgba(2, 132, 199, 0.18);
}

XfdesktopIconView.view {
    background: transparent;
    color: #0f172a;
    text-shadow: 0 1px 2px rgba(255, 255, 255, 0.95);
    border-radius: 10px;
}

XfdesktopIconView.view:active,
XfdesktopIconView.view:selected {
    background-color: rgba(2, 132, 199, 0.20);
    color: #0f172a;
    border-radius: 10px;
}

#XfceNotifyWindow {
    background-color: rgba(255, 255, 255, 0.97);
    border: 1px solid rgba(2, 132, 199, 0.28);
    border-radius: 14px;
    color: #0f172a;
}

#XfceNotifyWindow label#summary {
    font-weight: 700;
    color: #0f172a;
}

#XfceNotifyWindow button {
    background-color: #f1f5f9;
    border: 1px solid rgba(15, 23, 42, 0.12);
    border-radius: 8px;
    color: #0f172a;
    padding: 4px 10px;
}

#XfceNotifyWindow button:hover {
    background-color: #e0f2fe;
    color: #0369a1;
}
EOF

# 5. XFCE4 Appearance (modern adw-gtk3 / Adwaita light theme + Papirus icons + Noto Sans CJK SC)
THEME_NAME="Adwaita"
if [ -d "/usr/share/themes/adw-gtk3" ]; then
  THEME_NAME="adw-gtk3"
fi
ICON_NAME="Papirus"
if [ ! -d "/usr/share/icons/Papirus" ]; then
  ICON_NAME="Adwaita"
fi

cat > "$XFCONF_DIR/xsettings.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="string" value="$THEME_NAME"/>
    <property name="IconThemeName" type="string" value="$ICON_NAME"/>
  </property>
  <property name="Gtk" type="empty">
    <property name="FontName" type="string" value="Noto Sans CJK SC 10"/>
    <property name="MonospaceFontName" type="string" value="JetBrains Mono 11"/>
    <property name="CursorThemeName" type="string" value="Adwaita"/>
    <property name="CursorThemeSize" type="int" value="24"/>
    <property name="DecorationLayout" type="string" value="menu:minimize,maximize,close"/>
  </property>
  <property name="Xft" type="empty">
    <property name="Antialias" type="int" value="1"/>
    <property name="Hinting" type="int" value="1"/>
    <property name="HintStyle" type="string" value="hintslight"/>
    <property name="RGBA" type="string" value="rgb"/>
  </property>
</channel>
EOF

# 6. XFWM4 Window Manager (crisp light titlebars, compositing shadows, smart placement & edge snap)
WM_THEME="Default"
if [ -d "/usr/share/themes/Default-hdpi/xfwm4" ]; then
  WM_THEME="Default-hdpi"
fi

cat > "$XFCONF_DIR/xfwm4.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0">
  <property name="general" type="empty">
    <property name="theme" type="string" value="$WM_THEME"/>
    <property name="title_font" type="string" value="Noto Sans CJK SC Bold 10"/>
    <property name="button_layout" type="string" value="O|HMC"/>
    <property name="use_compositing" type="bool" value="true"/>
    <property name="show_frame_shadow" type="bool" value="true"/>
    <property name="show_popup_shadow" type="bool" value="true"/>
    <property name="tile_on_move" type="bool" value="true"/>
    <property name="snap_to_border" type="bool" value="true"/>
    <property name="snap_to_windows" type="bool" value="true"/>
    <property name="workspace_count" type="int" value="2"/>
    <property name="placement_mode" type="string" value="center"/>
  </property>
</channel>
EOF

# 7. Real Desktop Wallpaper + Clean ~/Desktop Icons
cat > "$XFCONF_DIR/xfce4-desktop.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-desktop" version="1.0">
  <property name="backdrop" type="empty">
    <property name="screen0" type="empty">
      <property name="monitorVirtual-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="$BG_PATH"/>
        </property>
        <property name="workspace1" type="empty">
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="$BG_PATH"/>
        </property>
      </property>
      <property name="monitor0" type="empty">
        <property name="workspace0" type="empty">
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="$BG_PATH"/>
        </property>
      </property>
    </property>
  </property>
  <property name="desktop-icons" type="empty">
    <property name="icon-size" type="uint" value="44"/>
    <property name="file-icons" type="empty">
      <property name="show-home" type="bool" value="false"/>
      <property name="show-filesystem" type="bool" value="false"/>
      <property name="show-trash" type="bool" value="false"/>
      <property name="show-removable" type="bool" value="false"/>
    </property>
  </property>
</channel>
EOF

# 8. Bottom Centered Floating Native OS Dock (xfce4-panel) with real Linux app launchers + live tasklist!
for d in 1 2 3 4 5 6 7 8; do
  rm -rf "$PANEL_DIR/launcher-$d"
  mkdir -p "$PANEL_DIR/launcher-$d"
done

cp /usr/share/applications/xfce4-appfinder.desktop "$PANEL_DIR/launcher-1/appfinder.desktop" 2>/dev/null || true
cat > "$PANEL_DIR/launcher-2/thunar.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=文件管理 (Thunar)
Exec=thunar %F
Icon=system-file-manager
Terminal=false
EOF
cp /usr/share/applications/chromium.desktop "$PANEL_DIR/launcher-3/chromium.desktop" 2>/dev/null || true
sed -i 's|^Exec=/usr/bin/chromium|Exec=/usr/bin/chromium --ozone-platform=x11 --disable-gpu --disable-dev-shm-usage --password-store=basic --no-first-run|' "$PANEL_DIR/launcher-3/chromium.desktop" 2>/dev/null || true
sed -i 's|^Exec=chromium|Exec=chromium --ozone-platform=x11 --disable-gpu --disable-dev-shm-usage --password-store=basic --no-first-run|' "$PANEL_DIR/launcher-3/chromium.desktop" 2>/dev/null || true
cp /usr/share/applications/xfce4-terminal.desktop "$PANEL_DIR/launcher-4/terminal.desktop" 2>/dev/null || true
cp /usr/share/applications/geany.desktop "$PANEL_DIR/launcher-5/geany.desktop" 2>/dev/null || true
cp /usr/share/applications/xfce4-taskmanager.desktop "$PANEL_DIR/launcher-6/taskmanager.desktop" 2>/dev/null || true
cp /usr/share/applications/ciel-control.desktop "$PANEL_DIR/launcher-7/ciel-control.desktop" 2>/dev/null || true
cp /usr/share/applications/xfce4-settings-manager.desktop "$PANEL_DIR/launcher-8/settings.desktop" 2>/dev/null || true

cat > "$XFCONF_DIR/xfce4-panel.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="configver" type="int" value="2"/>
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="p=10;x=720;y=868"/>
      <property name="length" type="double" value="1"/>
      <property name="length-adjust" type="bool" value="true"/>
      <property name="position-locked" type="bool" value="true"/>
      <property name="size" type="uint" value="48"/>
      <property name="icon-size" type="uint" value="30"/>
      <property name="mode" type="uint" value="0"/>
      <property name="plugin-ids" type="array">
        <value type="int" value="1"/>
        <value type="int" value="2"/>
        <value type="int" value="3"/>
        <value type="int" value="4"/>
        <value type="int" value="5"/>
        <value type="int" value="6"/>
        <value type="int" value="7"/>
        <value type="int" value="8"/>
        <value type="int" value="9"/>
        <value type="int" value="10"/>
      </property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="appfinder.desktop"/></property>
    </property>
    <property name="plugin-2" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="thunar.desktop"/></property>
    </property>
    <property name="plugin-3" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="chromium.desktop"/></property>
    </property>
    <property name="plugin-4" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="terminal.desktop"/></property>
    </property>
    <property name="plugin-5" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="geany.desktop"/></property>
    </property>
    <property name="plugin-6" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="taskmanager.desktop"/></property>
    </property>
    <property name="plugin-7" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="ciel-control.desktop"/></property>
    </property>
    <property name="plugin-8" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="settings.desktop"/></property>
    </property>
    <property name="plugin-9" type="string" value="separator">
      <property name="style" type="uint" value="1"/>
    </property>
    <property name="plugin-10" type="string" value="tasklist">
      <property name="show-labels" type="bool" value="false"/>
      <property name="grouping" type="uint" value="1"/>
      <property name="flat-buttons" type="bool" value="true"/>
    </property>
  </property>
</channel>
EOF

# 9. Global OS Hotkeys (Alt+Space = Ciel Spotlight, Ctrl+Alt+T = Terminal, Super+E = Files)
cat > "$XFCONF_DIR/xfce4-keyboard-shortcuts.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-keyboard-shortcuts" version="1.0">
  <property name="commands" type="empty">
    <property name="custom" type="empty">
      <property name="override" type="bool" value="true"/>
      <property name="&lt;Alt&gt;space" type="string" value="python3 /opt/ciel/shell/ciel_spotlight.py --toggle"/>
      <property name="&lt;Super&gt;space" type="string" value="python3 /opt/ciel/shell/ciel_spotlight.py --toggle"/>
      <property name="&lt;Primary&gt;&lt;Alt&gt;t" type="string" value="xfce4-terminal"/>
      <property name="&lt;Super&gt;e" type="string" value="thunar"/>
      <property name="&lt;Alt&gt;F2" type="string" value="xfce4-appfinder --collapsed"/>
      <property name="&lt;Alt&gt;F3" type="string" value="xfce4-appfinder"/>
    </property>
  </property>
</channel>
EOF

# 10. Clean Notifications Config (top-right, below Ciel topbar)
cat > "$XFCONF_DIR/xfce4-notifyd.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-notifyd" version="1.0">
  <property name="notify-location" type="string" value="top-right"/>
  <property name="expire-timeout" type="int" value="8"/>
  <property name="initial-opacity" type="double" value="0.96"/>
  <property name="do-fadeout" type="bool" value="true"/>
</channel>
EOF

# 11. Crisp Modern xfce4-terminal config
cat > "$TERM_DIR/terminalrc" <<'EOF'
[Configuration]
FontName=JetBrains Mono 11
ColorForeground=#f1f5f9
ColorBackground=#0f172a
ColorCursor=#38bdf8
MiscMenubarDefault=FALSE
MiscDefaultGeometry=96x28
ScrollingLines=5000
MiscCopyOnSelect=FALSE
EOF

# 12. Real Xorg session scripts (.xinitrc + /opt/ciel/bin/ciel-session.sh)
cat > "$CIEL_HOME/.xinitrc" <<'EOF'
#!/usr/bin/env bash
export LANG=zh_CN.UTF-8
export GTK_IM_MODULE=xim
export XDG_CURRENT_DESKTOP=XFCE

# Ensure virtio-gpu outputs crisp 1440x900
xrandr --output Virtual-1 --mode 1440x900 2>/dev/null || true

# Apply Porcelain Daylight wallpaper dynamically to whichever monitor name xfdesktop discovers
(
  sleep 2
  for p in $(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -E "last-image$"); do
    xfconf-query -c xfce4-desktop -p "$p" -s /usr/share/backgrounds/cielos/porcelain_daylight.png 2>/dev/null || true
  done
  for p in $(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -E "image-style$"); do
    xfconf-query -c xfce4-desktop -p "$p" -s 5 2>/dev/null || true
  done
) &

# Start real XFCE4 Desktop Environment with D-Bus session
exec dbus-run-session -- startxfce4
EOF
chmod +x "$CIEL_HOME/.xinitrc"

cat > /opt/ciel/bin/ciel-session.sh <<'EOF'
#!/usr/bin/env bash
# Wait briefly for Rust ciel-sysd & Python ciel-mind to come up
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:9001/v1/health >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

export LANG=zh_CN.UTF-8
exec startx /home/ciel/.xinitrc -- :0 vt1 -nolisten tcp
EOF
chmod +x /opt/ciel/bin/ciel-session.sh

# Ensure Xorg runs cleanly on virtio-gpu KMS at 1440x900
mkdir -p /etc/X11/xorg.conf.d
cat > /etc/X11/xorg.conf.d/10-ciel-display.conf <<'EOF'
Section "Device"
    Identifier "VirtioGPU"
    Driver "modesetting"
EndSection

Section "Screen"
    Identifier "DefaultScreen"
    Device "VirtioGPU"
    DefaultDepth 24
    SubSection "Display"
        Depth 24
        Modes "1440x900"
    EndSubSection
EndSection
EOF

cat > /etc/X11/Xwrapper.config <<'EOF'
allowed_users=anybody
needs_root_rights=auto
EOF

# 13. Update Desktop Welcome README for Real Native Desktop OS
cat > "$CIEL_HOME/Desktop/Welcome_to_CielOS.md" <<'EOF'
# 欢迎使用 CielOS 2.1（原生自主 Linux 桌面操作系统）

这是一套完全独立的原生 Linux 桌面系统（Xorg + XFCE4 + 真实原生软件生态 + 底层自主 AI）：

- **真正的多窗口原生桌面**：底部 Dock 可直接打开 **Thunar 文件管理器**、**完整版 Chromium 浏览器**、**Linux 终端**、**Geany 代码编辑器**、**任务管理器**；也可以用 `sudo pacman -S <软件>` 安装任意 Linux 图形软件并直接弹窗运行。
- **顶部状态栏硬件级 AI 权限开关**：随时一键切换 `关闭 / 沙箱 / 全部`：
  - `关闭`：完全安静的纯传统 Linux 系统；
  - `沙箱`（默认）：仅 `~/Sandbox` 内自动执行，其余变更弹出系统桌面通知请你点击「允许 / 拒绝」；
  - `全部`：Ciel 自主装包、Debug 修代码、后台 `aria2c` 下载、按习惯整理文件，全程自动生成 CoW 快照，弹窗内可一键撤销。
- **随时呼出 Ciel**：按 **`Alt + Space`**（或点击顶栏 `⌘K`）即可在任意软件上方弹出原生指令栏。
- **接入更强云端模型**：点击顶部状态栏的「本地小核就绪」胶囊即可打开 **Ciel AI 控制中心**，填入 DeepSeek / OpenAI / Gemini API Key；断网时自动回退至内置离线本地小核模型。
EOF

# Sample Python project so user can immediately test Geany/Terminal + AI auto-debug
cat > "$CIEL_HOME/Projects/demo_test.py" <<'EOF'
"""CielOS 示例脚本：在终端运行 `python3 ~/Projects/demo_test.py` 体验常规开发与 AI 自主协助。"""
import platform

print(f"Hello from real Linux {platform.system()} {platform.release()} ({platform.machine()})!")
EOF

# Set default desktop browser & clean ownership
mkdir -p "$CIEL_HOME/.config/xfce4"
cat > "$CIEL_HOME/.config/xfce4/helpers.rc" <<'EOF'
WebBrowser=chromium
FileManager=Thunar
TerminalEmulator=xfce4-terminal
EOF

chown -R ciel:ciel "$CIEL_HOME" /usr/share/backgrounds/cielos
update-desktop-database /usr/share/applications 2>/dev/null || true
echo "=== [CIELOS] Native XFCE4 Porcelain Daylight Desktop configured! ==="
