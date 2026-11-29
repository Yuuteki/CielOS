#!/usr/bin/env bash
set -euxo pipefail

trap '' HUP
systemctl stop serial-getty@ttyS0.service 2>/dev/null || true
exec > >(tee -a /var/log/ciel-provision.log > /dev/console) 2>&1

HOST_URL="http://10.0.2.2:19091"
PROVISION_OK=0

on_exit() {
  rc=$?
  if [ "$PROVISION_OK" != "1" ]; then
    echo "=== [CIELOS-PROVISION] FAILED (rc=$rc) ==="
    if [ -f /tmp/ollama-import.log ]; then
      echo "--- /tmp/ollama-import.log ---"
      cat /tmp/ollama-import.log || true
    fi
    curl -fsS -X POST -d "rc=$rc" "$HOST_URL/failed" 2>/dev/null || true
    sync
    systemctl poweroff || poweroff
  fi
}
trap on_exit EXIT

report() {
  echo "=== [CIELOS-PROVISION] $1 ==="
  curl -fsS -X POST -d "stage=$1" "$HOST_URL/progress" 2>/dev/null || true
}

report "1_configure_tsinghua_mirrors"
cat > /etc/pacman.d/mirrorlist <<'EOF'
Server = https://mirrors.tuna.tsinghua.edu.cn/archlinux/$repo/os/$arch
EOF
sed -i 's/^#ParallelDownloads.*/ParallelDownloads = 8/' /etc/pacman.conf || true

pacman -Sy --noconfirm archlinux-keyring || true

report "2_install_linux_os_packages"
pacman -S --noconfirm --needed \
  base-devel rust git curl tar gzip sudo parted btrfs-progs mesa mesa-utils \
  aria2 python python-pip python-fastapi uvicorn python-httpx python-pydantic python-pydantic-settings uv \
  nodejs npm ollama \
  networkmanager pipewire pipewire-pulse pipewire-alsa wireplumber \
  xorg-xwayland qt6-wayland \
  plasma-desktop kwin systemsettings plasma-nm plasma-pa plasma-systemmonitor \
  plasma-workspace kscreen kinfocenter powerdevil polkit-kde-agent \
  xdg-desktop-portal-kde breeze breeze-gtk kde-gtk-config breeze-icons papirus-icon-theme \
  dolphin dolphin-plugins ark ffmpegthumbs kdegraphics-thumbnailers \
  konsole kate code firefox firefox-i18n-zh-cn chromium \
  vlc okular gwenview spectacle kcalc qbittorrent \
  discover packagekit-qt6 flatpak \
  fcitx5 fcitx5-chinese-addons fcitx5-configtool fcitx5-qt fcitx5-gtk \
  python-gobject gtk3 libnotify xdg-utils \
  noto-fonts noto-fonts-cjk noto-fonts-emoji ttf-jetbrains-mono fontconfig
pacman -S --noconfirm --needed inter-font fcitx5-pinyin-zhwiki || true

grep -q "^zh_CN.UTF-8 UTF-8" /etc/locale.gen || echo "zh_CN.UTF-8 UTF-8" >> /etc/locale.gen
grep -q "^en_US.UTF-8 UTF-8" /etc/locale.gen || echo "en_US.UTF-8 UTF-8" >> /etc/locale.gen
locale-gen
printf 'LANG=zh_CN.UTF-8\nLC_MESSAGES=zh_CN.UTF-8\n' > /etc/locale.conf

cat > /etc/os-release <<'EOF'
NAME="CielOS"
PRETTY_NAME="CielOS 3.0 (Porcelain Daylight)"
ID=cielos
ID_LIKE=arch
VERSION_ID="3.0"
VERSION="3.0 (Porcelain Daylight)"
HOME_URL="https://github.com/Yuuteki/CielOS"
ANSI_COLOR="38;2;2;132;199"
LOGO=start-here-kde-plasma
EOF

report "3_fetch_source_payload"
mkdir -p /tmp/ciel-src
curl -fsSL "$HOST_URL/ciel-payload.tar.gz" -o /tmp/ciel-payload.tar.gz
tar -xzf /tmp/ciel-payload.tar.gz -C /tmp/ciel-src
rm -f /tmp/ciel-payload.tar.gz

report "4_compile_rust_ciel_sysd"
mkdir -p /tmp/ciel-src/.cargo
cat > /tmp/ciel-src/.cargo/config.toml <<'EOF'
[source.crates-io]
replace-with = "vendored-sources"

[source.vendored-sources]
directory = "/tmp/ciel-src/vendor"
EOF

cd /tmp/ciel-src
RUSTFLAGS="-C debuginfo=0" cargo build --release --offline -j 4 -p ciel-sysd

mkdir -p /opt/ciel/bin /opt/ciel/braind /opt/ciel/shell /opt/ciel/desktop /opt/ciel/ollama /opt/ciel/models
cp /tmp/ciel-src/target/release/ciel-sysd /opt/ciel/bin/ciel-sysd
chmod +x /opt/ciel/bin/ciel-sysd
strip /opt/ciel/bin/ciel-sysd || true

cp -r /tmp/ciel-src/braind/* /opt/ciel/braind/
cp -r /tmp/ciel-src/shell/* /opt/ciel/shell/
chmod +x /opt/ciel/shell/*.py /opt/ciel/shell/*.sh
if [ -d /tmp/ciel-src/desktop/dist ]; then
  cp -r /tmp/ciel-src/desktop/dist /opt/ciel/desktop/dist
fi

report "5_embed_standalone_local_llm"
curl -fsSL "$HOST_URL/model.gguf" -o /opt/ciel/models/qwen2.5-1.5b-instruct-q4_k_m.gguf
cat > /opt/ciel/models/Modelfile <<'EOF'
FROM /opt/ciel/models/qwen2.5-1.5b-instruct-q4_k_m.gguf
PARAMETER temperature 0.2
PARAMETER num_ctx 8192
EOF

mkdir -p /opt/ciel/ollama /opt/ciel/.ollama
HOME=/opt/ciel OLLAMA_HOST=127.0.0.1:8081 OLLAMA_MODELS=/opt/ciel/ollama ollama serve >/tmp/ollama-import.log 2>&1 &
OLLAMA_PID=$!
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8081/api/tags >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
HOME=/opt/ciel OLLAMA_HOST=127.0.0.1:8081 OLLAMA_MODELS=/opt/ciel/ollama ollama create qwen2.5-1.5b-instruct-q4_k_m -f /opt/ciel/models/Modelfile
curl -fsS http://127.0.0.1:8081/v1/models
kill "$OLLAMA_PID" || true
wait "$OLLAMA_PID" 2>/dev/null || true
# Remove duplicate raw gguf now that ollama blob store owns it
rm -f /opt/ciel/models/qwen2.5-1.5b-instruct-q4_k_m.gguf /tmp/ollama-import.log

report "6_create_ciel_user_and_workspace"
if ! id ciel >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G wheel,seat,video,input,render ciel
  echo "ciel:ciel" | chpasswd
fi
echo "ciel ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/ciel
chmod 440 /etc/sudoers.d/ciel

mkdir -p /home/ciel/{Desktop,Documents,Downloads,Projects,Pictures,Sandbox,.ciel_state}

# Helpful welcome README on Desktop
cat > /home/ciel/Desktop/Welcome_to_CielOS.md <<'EOF'
# Welcome to CielOS

CielOS 是一台完全独立的 Linux 自治操作系统：
- 双击文件打开编辑器，或用底部 Dock 打开文件管理器、真 Linux bash 终端与活动监视器。
- 顶部状态栏可随时切换 AI 系统权限：「关闭 / 沙箱 / 全部」。
- 在「系统设置」中配置云端 API（DeepSeek / OpenAI / Gemini 等），即可让 Ciel 获得更强的自主 Debug、自动装包、后台下载与按习惯整理文件能力；断网时自动使用内置本地模型。
EOF

# Configure real bash PROMPT_COMMAND hook to emit failed command events to ciel-sysd
cat > /home/ciel/.bashrc <<'EOF'
export PS1='\[\e[36m\]ciel@cielos\[\e[0m\]:\[\e[34m\]\w\[\e[0m\]\$ '
export PATH="$HOME/.local/bin:$PATH"

__ciel_notify_cmd() {
  local ec=$?
  local last_cmd
  last_cmd=$(history 1 | sed 's/^[ ]*[0-9]*[ ]*//')
  if [ "$ec" -ne 0 ] && [ -n "$last_cmd" ]; then
    (curl -fsS -m 1 -X POST http://127.0.0.1:9001/v1/events/emit \
      -H 'Content-Type: application/json' \
      -d "{\"kind\":\"terminal_command\",\"actor\":\"user\",\"path\":\"$PWD\",\"summary\":\"Command exited $ec: $last_cmd\",\"data\":{\"command\":$(python3 -c 'import json,sys;print(json.dumps(sys.argv[1]))' "$last_cmd"),\"cwd\":\"$PWD\",\"exit_code\":$ec}}" >/dev/null 2>&1 &)
  fi
}
PROMPT_COMMAND="__ciel_notify_cmd"
EOF

# Real native KDE Plasma 6 Porcelain Daylight + Native QML Ciel Shell setup
usermod -aG wheel,video,input,render,audio,network ciel 2>/dev/null || usermod -aG wheel,video,input,render,audio ciel
bash /opt/ciel/shell/setup_plasma_desktop.sh

cat > /home/ciel/.bash_profile <<'EOF'
[[ -f ~/.bashrc ]] && . ~/.bashrc
if [[ "$(tty)" == "/dev/tty1" ]]; then
  exec /opt/ciel/bin/ciel-session.sh >/tmp/ciel-plasma.log 2>&1
fi
EOF

chown -R ciel:ciel /home/ciel /opt/ciel/ollama /opt/ciel/.ollama

report "7_install_systemd_services"
cat > /etc/systemd/system/ciel-inferd.service <<'EOF'
[Unit]
Description=CielOS Standalone Local Inference Daemon (Ollama + Embedded GGUF)
After=network.target

[Service]
Type=simple
User=ciel
Environment=HOME=/opt/ciel
Environment=OLLAMA_HOST=127.0.0.1:8081
Environment=OLLAMA_MODELS=/opt/ciel/ollama
Environment=OLLAMA_KEEP_ALIVE=3m
ExecStart=/usr/bin/ollama serve
Restart=always
RestartSec=2
TimeoutStopSec=3s

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/ciel-sysd.service <<'EOF'
[Unit]
Description=CielOS Rust System Kernel Daemon (VFS, Permission Gate, CoW Undo, PTY, /proc)
After=local-fs.target network.target

[Service]
Type=simple
User=ciel
Environment=CIEL_SYSD_HOST=0.0.0.0
Environment=CIEL_SYSD_PORT=9001
Environment=CIEL_HOME_DIR=/home/ciel
Environment=CIEL_STATE_DIR=/home/ciel/.ciel_state
ExecStart=/opt/ciel/bin/ciel-sysd
Restart=always
RestartSec=2
TimeoutStopSec=3s

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/ciel-mind.service <<'EOF'
[Unit]
Description=CielOS Autonomous Brain & Desktop Static Host
After=ciel-sysd.service ciel-inferd.service network.target
Requires=ciel-sysd.service

[Service]
Type=simple
User=ciel
WorkingDirectory=/opt/ciel/braind
Environment=CIEL_SYSD_URL=http://127.0.0.1:9001
Environment=CIEL_LOCAL_LLM_URL=http://127.0.0.1:8081/v1
Environment=CIEL_LOCAL_LLM_MODEL=qwen2.5-1.5b-instruct-q4_k_m
Environment=CIEL_HOME_DIR=/home/ciel
Environment=CIEL_STATE_DIR=/home/ciel/.ciel_state
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/uvicorn app.main:app --host 0.0.0.0 --port 9002
Restart=always
RestartSec=2
TimeoutStopSec=3s

[Install]
WantedBy=multi-user.target
EOF

mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<'EOF'
[Service]
ExecStart=
ExecStart=-/sbin/agetty -o '-p -f -- \\u' --noclear --autologin ciel %I $TERM
EOF

# Load virtio-gpu early
mkdir -p /etc/modules-load.d
cat > /etc/modules-load.d/cielos.conf <<'EOF'
virtio_gpu
evdev
EOF

# Fast boot & visible tty0 progress on graphical console (no silent pause during initrd)
if [ -f /etc/default/grub ]; then
  sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=0/' /etc/default/grub
  sed -i 's/console=tty0 console=ttyS0,115200/console=ttyS0,115200 console=tty0/g' /etc/default/grub
  grub-mkconfig -o /boot/grub/grub.cfg || true
fi

systemctl enable NetworkManager ciel-inferd ciel-sysd ciel-mind
systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service 2>/dev/null || true
fc-cache -f || true

report "8_cleanup_and_finalize"
rm -rf /tmp/ciel-src /root/.cargo
pacman -Scc --noconfirm || true
mkdir -p /etc/cloud
touch /etc/cloud/cloud-init.disabled

PROVISION_OK=1
sync
echo "=== [CIELOS-PROVISION] BUILD COMPLETE! ==="
curl -fsS -X POST -d "status=ok" "$HOST_URL/done" || true
sleep 1
poweroff
