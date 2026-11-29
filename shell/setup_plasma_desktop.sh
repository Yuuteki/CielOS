#!/usr/bin/env bash
# Configure CielOS 3.0 Porcelain Daylight + Liquid Glass KDE Plasma 6 Desktop for user `ciel`.
set -euo pipefail

CIEL_HOME="/home/ciel"
CFG="$CIEL_HOME/.config"
AUTOSTART="$CFG/autostart"

mkdir -p "$CFG" "$AUTOSTART" "$CIEL_HOME/.local/share/konsole" \
  "$CIEL_HOME/.config/fcitx5" \
  "$CIEL_HOME"/{Desktop,Documents,Downloads,Projects,Pictures,Music,Videos,Sandbox,.ciel_state}

# 1. Generate 4 high-res KDE wallpaper packages (Porcelain Sky, Morning Mist, Warm Pearl, Ciel Dusk)
python3 /opt/ciel/shell/generate_wallpaper.py /usr/share/wallpapers

# 2. Install native Plasma 6 QML Top-Bar Widget `org.cielos.status`
rm -rf /usr/share/plasma/plasmoids/org.cielos.status
mkdir -p /usr/share/plasma/plasmoids/org.cielos.status
cp -r /opt/ciel/shell/plasmoid/org.cielos.status/* /usr/share/plasma/plasmoids/org.cielos.status/

# 3. Install native .desktop entries for Ciel AI Control Center & Spotlight
cat > /usr/share/applications/ciel-control.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Ciel AI 控制中心
GenericName=CielOS Autonomous AI Control Center
Comment=配置云端大模型 API、管理习惯记忆、查看自治轨迹与一键撤销
Exec=python3 /opt/ciel/shell/ciel_control.py
Icon=weather-few-clouds
Terminal=false
Categories=System;Settings;Qt;
Keywords=AI;Ciel;LLM;API;Habit;Undo;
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

# 4. Autostart Ciel Graphical Session Daemon (Native Plasma Notifications + QML :9003 Trigger Bridge)
rm -f "$AUTOSTART/ciel-topbar.desktop" "$AUTOSTART/ciel-notifier.desktop"
cat > "$AUTOSTART/ciel-session-daemon.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CielOS Session & Notification Bridge
Exec=python3 /opt/ciel/shell/ciel_session_daemon.py
OnlyShowIn=KDE;
X-GNOME-Autostart-enabled=true
EOF

# 5. Porcelain Daylight & Ciel Dusk Official KDE Color Schemes
mkdir -p /usr/share/color-schemes
cat > /usr/share/color-schemes/CielPorcelainLight.colors <<'EOF'
[ColorEffects:Disabled]
Color=56,56,56
ColorAmount=0
ColorEffect=0
ContrastAmount=0.65
ContrastEffect=1
IntensityAmount=0.1
IntensityEffect=2

[ColorEffects:Inactive]
ChangeSelectionColor=true
Color=112,111,110
ColorAmount=0.025
ColorEffect=2
ContrastAmount=0.1
ContrastEffect=2
Enable=false
IntensityAmount=0
IntensityEffect=0

[Colors:Button]
BackgroundAlternate=232,240,250
BackgroundNormal=255,255,255
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=100,116,139
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=29,29,31
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[Colors:Header]
BackgroundAlternate=244,247,251
BackgroundNormal=248,250,253
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=110,110,115
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=29,29,31
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[Colors:Header][Inactive]
BackgroundAlternate=244,247,251
BackgroundNormal=244,247,251
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=134,134,139
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=100,116,139
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[Colors:Selection]
BackgroundAlternate=3,105,161
BackgroundNormal=2,132,199
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=255,255,255
ForegroundInactive=241,245,249
ForegroundLink=224,242,254
ForegroundNegative=254,202,202
ForegroundNeutral=254,243,199
ForegroundNormal=255,255,255
ForegroundPositive=167,243,208
ForegroundVisited=233,213,255

[Colors:Tooltip]
BackgroundAlternate=248,250,252
BackgroundNormal=255,255,255
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=100,116,139
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=29,29,31
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[Colors:View]
BackgroundAlternate=246,249,253
BackgroundNormal=255,255,255
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=110,110,115
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=29,29,31
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[Colors:Window]
BackgroundAlternate=238,244,251
BackgroundNormal=246,249,253
DecorationFocus=2,132,199
DecorationHover=56,189,248
ForegroundActive=2,132,199
ForegroundInactive=110,110,115
ForegroundLink=2,132,199
ForegroundNegative=220,38,38
ForegroundNeutral=217,119,6
ForegroundNormal=29,29,31
ForegroundPositive=5,150,105
ForegroundVisited=124,58,237

[General]
ColorScheme=CielPorcelainLight
Name=CielOS 清昼陶瓷 (Porcelain Daylight)
shadeSortColumn=true

[KDE]
contrast=4

[WM]
activeBackground=248,250,253
activeBlend=248,250,253
activeForeground=29,29,31
inactiveBackground=244,247,251
inactiveBlend=244,247,251
inactiveForeground=110,110,115
EOF

# 6. Global KDE Settings (Porcelain Daylight Colors, Papirus Icons, Noto Sans CJK SC + JetBrains Mono, Single-click false)
cat > "$CFG/kdeglobals" <<'EOF'
[General]
AccentColor=2,132,199
ColorScheme=CielPorcelainLight
Name=CielOS 清昼陶瓷 (Porcelain Daylight)
fixed=JetBrains Mono,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
font=Noto Sans CJK SC,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
menuFont=Noto Sans CJK SC,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
smallestReadableFont=Noto Sans CJK SC,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
toolBarFont=Noto Sans CJK SC,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1

[Icons]
Theme=Papirus

[KDE]
AnimationDurationFactor=0.75
LookAndFeelPackage=org.kde.breeze.desktop
SingleClick=false
widgetStyle=Breeze

[WM]
activeBackground=248,250,253
activeForeground=29,29,31
activeFont=Noto Sans CJK SC,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1
inactiveBackground=244,247,251
inactiveForeground=110,110,115
EOF

# 7. Plasma Theme (Light Frosted Glass Breeze)
cat > "$CFG/plasmarc" <<'EOF'
[Theme]
name=breeze-light
EOF

# 8. KWin 6 Compositor (Real GPU Kawase Liquid Glass Blur + Smooth Physics + Clean Seamless Breeze Borders + fcitx5 Wayland)
cat > "$CFG/kwinrc" <<'EOF'
[Compositing]
GLCore=true
LatencyPolicy=Low

[Desktops]
Number=2
Rows=1

[Effect-blur]
BlurStrength=10
NoiseStrength=0

[Plugins]
blurEnabled=true
contrastEnabled=true
slideEnabled=true
windowviewEnabled=true

[Wayland]
InputMethod[$e]=/usr/share/applications/org.fcitx.Fcitx5.desktop
VirtualKeyboardEnabled=false

[Windows]
BorderlessMaximizedWindows=false
FocusPolicy=ClickToFocus
Placement=Centered

[org.kde.kdecoration2]
BorderSize=None
BorderSizeAuto=false
ButtonsOnLeft=
ButtonsOnRight=IAX
ShowToolTips=false
library=org.kde.breeze
theme=Breeze
EOF

cat > "$CFG/breezerc" <<'EOF'
[Common]
OutlineCloseButton=false
ShadowSize=ShadowMedium
ShadowStrength=45

[Windeco]
ButtonSize=ButtonSmall
DrawBackgroundGradient=false
DrawBorderOnMaximizedWindows=false
DrawTitleBarSeparator=false
EOF

# 9. Global Shortcuts (Alt+Space = Ciel Spotlight, Ctrl+Alt+T = Konsole, Meta+E = Dolphin)
cat > "$CFG/kglobalshortcutsrc" <<'EOF'
[services][ciel-spotlight.desktop]
_launch=Alt+Space

[services][org.kde.konsole.desktop]
_launch=Ctrl+Alt+T

[services][org.kde.dolphin.desktop]
_launch=Meta+E
EOF

# 10. Official Plasma 6 Initial Desktop Layout (Frosted Top Bar with Native QML Ciel Widget + Centered Floating Liquid Glass Dock!)
# Detect exact installed .desktop names on Arch Linux so every Dock launcher resolves cleanly
pick_desktop() {
  for cand in "$@"; do
    if [ -f "/usr/share/applications/$cand" ]; then
      echo "applications:$cand"
      return
    fi
  done
  echo "applications:$1"
}

D_DOLPHIN=$(pick_desktop org.kde.dolphin.desktop dolphin.desktop)
D_FIREFOX=$(pick_desktop firefox.desktop)
D_CHROMIUM=$(pick_desktop chromium.desktop)
D_CODE=$(pick_desktop code-oss.desktop code.desktop)
D_KATE=$(pick_desktop org.kde.kate.desktop kate.desktop)
D_KONSOLE=$(pick_desktop org.kde.konsole.desktop konsole.desktop)
D_DISCOVER=$(pick_desktop org.kde.discover.desktop plasma-discover.desktop)
D_SETTINGS=$(pick_desktop systemsettings.desktop kdesystemsettings.desktop)

LAYOUT_TMP="/tmp/cielos_plasma_layout.js"
cat > "$LAYOUT_TMP" <<EOF
// CielOS 3.0 Porcelain Daylight Plasma 6 Layout
// 1. Desktops with CielPorcelainSky 2K wallpaper (Plasma 6 official activity API)
var allDesktops = desktopsForActivity(currentActivity());
for (var i = 0; i < allDesktops.length; i++) {
    var d = allDesktops[i];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/CielPorcelainSky/contents/images/1920x1080.png");
    d.writeConfig("FillMode", 2);
}

// 2. Top Frosted Glass Status Bar (36px)
var topBar = new Panel;
topBar.location = "top";
topBar.height = 36;
topBar.floating = false;

var kickoff = topBar.addWidget("org.kde.plasma.kickoff");
kickoff.currentConfigGroup = ["General"];
kickoff.writeConfig("icon", "weather-few-clouds");
kickoff.writeConfig("menuLabel", "CielOS");
kickoff.currentConfigGroup = ["Shortcuts"];
kickoff.writeConfig("global", "Alt+F1");

topBar.addWidget("org.kde.plasma.appmenu");
topBar.addWidget("org.kde.plasma.panelspacer");

var clock = topBar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", "BesideTime");
clock.writeConfig("customDateFormat", "MM月dd日");
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("use24hFormat", 2);

topBar.addWidget("org.kde.plasma.panelspacer");

// Native QML CielOS AI Status + [关闭 | 沙箱 | 全部] + ⌘K
topBar.addWidget("org.cielos.status");
topBar.addWidget("org.kde.plasma.systemtray");

// 3. Bottom Centered Floating Liquid Glass Dock (auto-dodges maximized windows)
var dock = new Panel;
dock.location = "bottom";
dock.height = 54;
dock.alignment = "center";
dock.lengthMode = "fit";
dock.floating = true;
dock.hiding = "dodgewindows";

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "$D_DOLPHIN",
    "$D_FIREFOX",
    "$D_CHROMIUM",
    "$D_CODE",
    "$D_KATE",
    "$D_KONSOLE",
    "$D_DISCOVER",
    "applications:ciel-control.desktop",
    "$D_SETTINGS"
]);
tasks.writeConfig("indicateAudioStreams", true);
tasks.writeConfig("groupedTaskVisualization", 2);
EOF

# Install layout into BOTH the Plasma shell fallback AND all Breeze Look-and-Feel desktop layout entry points!
for target in \
  "/usr/share/plasma/shells/org.kde.plasma.desktop/contents/layout.js" \
  "/usr/share/plasma/look-and-feel/org.kde.breeze.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"; do
  mkdir -p "$(dirname "$target")"
  if [ -f "$target" ] && [ ! -f "${target}.orig" ]; then
    cp "$target" "${target}.orig"
  fi
  cp "$LAYOUT_TMP" "$target"
done
# Also ensure Breeze Look-and-Feel default wallpaper matches CielPorcelainSky
BREEZE_DEF="/usr/share/plasma/look-and-feel/org.kde.breeze.desktop/contents/defaults"
if [ -f "$BREEZE_DEF" ]; then
  sed -i 's|^Image=.*|Image=CielPorcelainSky|' "$BREEZE_DEF" || true
fi
rm -f "$LAYOUT_TMP"

# 10b. KWin Window Rule: make Ciel Spotlight 100% frameless, always-on-top & skip-taskbar on Wayland
cat > "$CFG/kwinrulesrc" <<'EOF'
[1]
Description=Ciel Spotlight Frameless Overlay
above=true
aboverule=2
noborder=true
noborderrule=2
skippager=true
skippagerrule=2
skiptaskbar=true
skiptaskbarrule=2
title=Ciel Spotlight
titlematch=1

[General]
count=1
rules=1
EOF

# 10c. Electron/Chromium VirGL fix (keep KWin/Qt/Firefox on VirGL 60FPS while preventing Electron black windows)
cat > "$CFG/chromium-flags.conf" <<'EOF'
--disable-gpu
--disable-dev-shm-usage
--password-store=basic
--no-first-run
EOF

cat > "$CFG/code-flags.conf" <<'EOF'
--disable-gpu
--disable-dev-shm-usage
EOF

mkdir -p "$CFG/Code - OSS/User"
cat > "$CFG/Code - OSS/User/argv.json" <<'EOF'
{
    "disable-hardware-acceleration": true,
    "enable-crash-reporter": false
}
EOF

cat > "$CFG/Code - OSS/User/settings.json" <<'EOF'
{
    "workbench.colorTheme": "Default Light Modern",
    "editor.fontFamily": "'JetBrains Mono', 'Noto Sans Mono CJK SC', monospace",
    "editor.fontSize": 13,
    "window.titleBarStyle": "native",
    "workbench.startupEditor": "none"
}
EOF

# 11. Disable generic KDE splash & VM auto-lock + About CielOS 3.0 branding
cat > "$CFG/ksplashrc" <<'EOF'
[KSplash]
Engine=none
Theme=None
EOF

cat > "$CFG/kscreenlockerrc" <<'EOF'
[Daemon]
Autolock=false
LockOnResume=false
EOF

cat > "$CFG/kcm-about-distrorc" <<'EOF'
[General]
LogoPath=/usr/share/pixmaps/cielos-logo.svg
Website=https://github.com/Yuuteki/CielOS
Variant=Porcelain Daylight (KDE Plasma 6 + Autonomous Ciel AI)
EOF

# Generate bespoke CielOS Porcelain Sky SVG brand logo for About This System
mkdir -p /usr/share/pixmaps
cat > /usr/share/pixmaps/cielos-logo.svg <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="55%" stop-color="#0284c7"/>
      <stop offset="100%" stop-color="#0369a1"/>
    </linearGradient>
    <linearGradient id="cloud" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#e0f2fe"/>
    </linearGradient>
  </defs>
  <rect x="8" y="8" width="112" height="112" rx="28" fill="url(#bg)"/>
  <path d="M40 84h49c11 0 19-8 19-18 0-9-7-17-16-18-3-12-14-21-27-21-14 0-26 10-28 24-9 2-15 9-15 17 0 9 8 16 18 16z" fill="url(#cloud)"/>
  <circle cx="92" cy="36" r="5" fill="#bae6fd"/>
</svg>
EOF

# Prevent duplicate fcitx5 XDG autostart (KWin Wayland already launches fcitx5 cleanly via InputMethod!)
cat > "$AUTOSTART/org.fcitx.Fcitx5.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Fcitx 5
Hidden=true
EOF

# 12. fcitx5 Chinese Pinyin Pre-Configured (Ctrl+Space switch!)
cat > "$CFG/fcitx5/profile" <<'EOF'
[Groups/0]
Name=默认
Default Layout=us
DefaultIM=pinyin

[Groups/0/Items/0]
Name=keyboard-us
Layout=

[Groups/0/Items/1]
Name=pinyin
Layout=

[GroupOrder]
0=默认
EOF

cat > "$CFG/fcitx5/config" <<'EOF'
[Hotkey]
TriggerKeys=Control+space
EOF

# 13. Clean Modern Konsole Profile (Porcelain/Slate translucent blur, JetBrains Mono 11)
cat > "$CIEL_HOME/.local/share/konsole/CielOS.profile" <<'EOF'
[Appearance]
ColorScheme=Breeze
Font=JetBrains Mono,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1

[General]
Name=CielOS
Parent=FALLBACK/

[Scrolling]
HistorySize=10000
EOF

cat > "$CFG/konsolerc" <<'EOF'
[Desktop Entry]
DefaultProfile=CielOS.profile

[MainWindow]
MenuBar=Disabled
EOF

# 14. Dolphin Modern Clean Defaults (thumbnails enabled, Chinese places)
cat > "$CFG/dolphinrc" <<'EOF'
[General]
BrowseThroughArchives=true
RememberOpenedTabs=false
ShowFullPath=true

[PreviewSettings]
Plugins=appimagethumbnail,audiothumbnail,comicbookthumbnail,djvuthumbnail,ebookthumbnail,exrthumbnail,directorythumbnail,ffmpegthumbs,imagethumbnail,jpegthumbnail,kraorathumbnail,windowsexethumbnail,windowsimagethumbnail,mobithumbnail,opendocumentthumbnail,gsthumbnail,rawthumbnail,svgthumbnail,textthumbnail
EOF

# 15. Clean Wayland Session Startup Script (startplasma-wayland on tty1 with VirGL + fcitx5 + zh_CN!)
cat > /opt/ciel/bin/ciel-session.sh <<'EOF'
#!/usr/bin/env bash
for _ in $(seq 1 25); do
  if curl -fsS http://127.0.0.1:9001/v1/health >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

export LANG=zh_CN.UTF-8
export LC_ALL=zh_CN.UTF-8
export XMODIFIERS=@im=fcitx
export MOZ_ENABLE_WAYLAND=1
export ELECTRON_OZONE_PLATFORM_HINT=auto

exec dbus-run-session -- startplasma-wayland
EOF
chmod +x /opt/ciel/bin/ciel-session.sh

# Update Welcome README on Desktop
cat > "$CIEL_HOME/Desktop/Welcome_to_CielOS.md" <<'EOF'
# 欢迎使用 CielOS 3.0 (Porcelain Daylight)

一台**完全独立、开箱即用、硬件加速的自主 Linux 桌面操作系统**（KDE Plasma 6 + VirGL 3D 加速 + 原生声卡音频 + 全中文拼音输入法 + 底层自主 AI）：

- **像 Ubuntu 一样完整的日常体验**：底部浮动 Dock 开箱即用 **Dolphin 文件管理器**、**Firefox / Chromium 浏览器**、**VS Code**、**Kate 编辑器**、**Konsole 终端**、**Discover 软件商店**、**VLC 播放器**、**Okular PDF**、**qBittorrent** 与完整**系统设置**。按 **`Ctrl + Space`** 随处输入中文拼音；拖拽窗口边框或按 **`Ctrl + Alt + F`** 全屏自动 1:1 自适应分辨率。
- **顶栏原生 AI 权限开关**：顶部毛玻璃状态栏右侧随时一键切换 **`关闭 / 沙箱 / 全部`**，点击状态胶囊打开 **Ciel AI 控制中心** 配置 DeepSeek / OpenAI / Gemini 云端 API（支持一键连通性测速），断网自动使用内置离线本地模型。
- **随时呼出 Ciel**：按 **`Alt + Space`**（或点顶栏 `⌘K`）即可在任意软件上方弹出指令栏；沙箱外变更弹窗直接点「允许 / 拒绝」，全权自动修改后弹窗直接点「一键撤销」。
EOF

# Reset stale plasma applet config so our official Porcelain Daylight layout.js runs cleanly on boot!
rm -f "$CFG/plasma-org.kde.plasma.desktop-appletsrc" "$CFG/plasmashellrc"
rm -rf "$CIEL_HOME/.cache/plasmashell" "$CIEL_HOME/.cache/kwin" "$CIEL_HOME/.cache/sessions"

chown -R ciel:ciel "$CIEL_HOME" /usr/share/wallpapers/Ciel*
update-desktop-database /usr/share/applications 2>/dev/null || true
echo "=== [CIELOS 3.0] Porcelain Daylight KDE Plasma 6 Desktop Configured! ==="
