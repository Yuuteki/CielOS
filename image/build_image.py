"""Automated headless QEMU builder for CielOS 2.0 standalone bootable Linux QCOW2 image."""
from __future__ import annotations

import http.server
import os
import shutil
import socketserver
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path

from seed_iso import build_cidata_iso

ROOT_DIR = Path(__file__).resolve().parent.parent
IMAGE_DIR = Path(__file__).resolve().parent
BASE_QCOW2 = IMAGE_DIR / "downloads" / "arch-cloudimg.qcow2"
MODEL_GGUF = ROOT_DIR / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
TARGET_QCOW2 = IMAGE_DIR / "cielos.qcow2"
SEED_ISO = IMAGE_DIR / "seed.iso"
PAYLOAD_TGZ = IMAGE_DIR / "ciel-payload.tar.gz"
PROVISION_SH = IMAGE_DIR / "provision_ciel.sh"
SERIAL_LOG = IMAGE_DIR / "build_serial.log"
STAGING_PORT = 19091


def find_qemu_dir() -> Path:
    for c in (
        ROOT_DIR / "tools" / "qemu",
        Path(r"C:\Program Files\qemu"),
        Path(r"C:\Program Files (x86)\qemu"),
    ):
        if (c / "qemu-system-x86_64.exe").is_file():
            return c
    which = shutil.which("qemu-system-x86_64")
    if which:
        return Path(which).parent
    raise FileNotFoundError("qemu-system-x86_64.exe not found")


def build_payload_tarball() -> None:
    print(f"[build_image] Packing CielOS source + vendored Rust crates + built desktop into {PAYLOAD_TGZ}...", flush=True)
    skip_dirs = {".venv", "__pycache__", ".pytest_cache", ".ciel_state", "node_modules", ".git"}

    def add_tree(tf: tarfile.TarFile, src: Path, arc_prefix: str, skip_target: bool = True) -> None:
        if not src.exists():
            raise FileNotFoundError(f"Missing required path: {src}")
        if src.is_file():
            tf.add(str(src), arcname=arc_prefix)
            return
        local_skip = skip_dirs | ({"target"} if skip_target else set())
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in local_skip]
            rel_root = Path(root).relative_to(src)
            for fname in files:
                fpath = Path(root) / fname
                arc = str(Path(arc_prefix) / rel_root / fname).replace("\\", "/")
                tf.add(str(fpath), arcname=arc)

    with tarfile.open(PAYLOAD_TGZ, "w:gz", compresslevel=4) as tf:
        add_tree(tf, ROOT_DIR / "Cargo.toml", "Cargo.toml")
        add_tree(tf, ROOT_DIR / "Cargo.lock", "Cargo.lock")
        add_tree(tf, ROOT_DIR / "sysd", "sysd")
        add_tree(tf, IMAGE_DIR / "vendor", "vendor", skip_target=False)
        add_tree(tf, ROOT_DIR / "braind", "braind")
        add_tree(tf, ROOT_DIR / "shell", "shell")
        if (ROOT_DIR / "desktop" / "dist").exists():
            add_tree(tf, ROOT_DIR / "desktop" / "dist", "desktop/dist")

    print(f"[build_image] Payload ready: {PAYLOAD_TGZ.stat().st_size / (1024*1024):.1f} MiB", flush=True)


def build_seed() -> None:
    meta_data = "instance-id: cielos-builder-01\nlocal-hostname: cielos\n"
    user_data = f"""#cloud-config
hostname: cielos
manage_etc_hosts: true
chpasswd:
  list: |
    root:ciel
  expire: false
growpart:
  mode: auto
  devices: ['/']
resize_rootfs: true
runcmd:
  - [ bash, -c, "curl -fsSL http://10.0.2.2:{STAGING_PORT}/provision_ciel.sh -o /tmp/provision_ciel.sh && chmod +x /tmp/provision_ciel.sh && /tmp/provision_ciel.sh" ]
"""
    build_cidata_iso(SEED_ISO, user_data=user_data, meta_data=meta_data)
    print(f"[build_image] Seed ISO ready: {SEED_ISO}", flush=True)


class State:
    done = threading.Event()
    failed = threading.Event()
    last_stage = "booting_kernel"


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        pass

    def _stream_file(self, path: Path, content_type: str, normalize_lf: bool = False) -> None:
        if normalize_lf:
            raw = path.read_bytes().replace(b"\r\n", b"\n")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.end_headers()
        with path.open("rb") as f:
            shutil.copyfileobj(f, self.wfile, length=2 * 1024 * 1024)

    def do_GET(self) -> None:
        if self.path == "/provision_ciel.sh":
            print("[build_image] Serving /provision_ciel.sh", flush=True)
            self._stream_file(PROVISION_SH, "text/x-shellscript", normalize_lf=True)
            return
        if self.path == "/ciel-payload.tar.gz":
            print("[build_image] Streaming /ciel-payload.tar.gz", flush=True)
            self._stream_file(PAYLOAD_TGZ, "application/gzip")
            return
        if self.path == "/model.gguf":
            print("[build_image] Streaming standalone embedded 1.04 GiB GGUF model to VM...", flush=True)
            self._stream_file(MODEL_GGUF, "application/octet-stream")
            print("[build_image] Finished streaming model.gguf", flush=True)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(n).decode("utf-8", errors="replace") if n else ""
        if self.path == "/progress":
            State.last_stage = body
            print(f"[build_image] VM Progress => {body}", flush=True)
            self.send_response(200)
            self.end_headers()
            return
        if self.path == "/done":
            print(f"[build_image] VM Reported DONE => {body}", flush=True)
            State.done.set()
            self.send_response(200)
            self.end_headers()
            return
        if self.path == "/failed":
            print(f"[build_image] VM Reported FAILED => {body}", flush=True)
            State.failed.set()
            self.send_response(200)
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    qemu_dir = find_qemu_dir()
    qemu_exe = qemu_dir / "qemu-system-x86_64.exe"
    qemu_img = qemu_dir / "qemu-img.exe"

    for req in (BASE_QCOW2, MODEL_GGUF, IMAGE_DIR / "vendor"):
        if not req.exists():
            sys.exit(f"Missing required build input: {req}")

    build_payload_tarball()
    build_seed()

    print(f"[build_image] Preparing 20G sparse disk image {TARGET_QCOW2}...", flush=True)
    shutil.copy2(BASE_QCOW2, TARGET_QCOW2)
    subprocess.run([str(qemu_img), "resize", str(TARGET_QCOW2), "20G"], check=True)

    accel_help = subprocess.run([str(qemu_exe), "-accel", "help"], capture_output=True, text=True).stdout.lower()
    use_whpx = "whpx" in accel_help
    accel_args = (
        ["-accel", "whpx", "-cpu", "max,-avx512f"]
        if use_whpx
        else ["-accel", "tcg,thread=multi", "-cpu", "max"]
    )

    srv = Server(("127.0.0.1", STAGING_PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    if SERIAL_LOG.exists():
        SERIAL_LOG.unlink()

    cmd = [
        str(qemu_exe),
        *accel_args,
        "-m", "4096",
        "-smp", "4",
        "-display", "none",
        "-serial", f"file:{SERIAL_LOG}",
        "-drive", f"file={TARGET_QCOW2},format=qcow2,if=virtio",
        "-drive", f"file={SEED_ISO},media=cdrom,readonly=on",
        "-nic", "user,model=virtio-net-pci",
        "-no-reboot",
    ]
    print(f"[build_image] Booting headless Linux builder VM (accel={'whpx' if use_whpx else 'tcg'})...", flush=True)
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    try:
        time.sleep(2.5)
        if proc.poll() is not None and proc.returncode != 0 and use_whpx:
            # Retry without avx2 flag if WHPX host CPU flags differ
            cmd[4] = "qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt"
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        deadline = time.perf_counter() + 1800
        while proc.poll() is None:
            if State.failed.is_set():
                for _ in range(30):
                    if proc.poll() is not None:
                        break
                    time.sleep(0.5)
                if proc.poll() is None:
                    proc.kill()
                break
            if time.perf_counter() > deadline:
                proc.kill()
                sys.exit("Provisioning VM timed out after 30 minutes!")
            time.sleep(2.0)

        elapsed = time.perf_counter() - t0
        if not State.done.is_set():
            err = proc.stderr.read() if proc.stderr else ""
            sys.exit(f"Build VM exited (code={proc.returncode}) before DONE. Last stage={State.last_stage}. Log={SERIAL_LOG}. stderr={err[:300]}")

        print(
            f"[build_image] SUCCESS! Standalone CielOS Linux image ready in {elapsed:.1f}s -> "
            f"{TARGET_QCOW2} ({TARGET_QCOW2.stat().st_size / (1024*1024):.1f} MiB)",
            flush=True,
        )
    finally:
        srv.shutdown()


if __name__ == "__main__":
    main()
