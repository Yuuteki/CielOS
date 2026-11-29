# Boot CielOS 2.0 Standalone Autonomous Linux OS (100% self-contained, zero host dependencies!)
param(
    [switch]$Headless,
    [ValidateSet("gtk", "sdl")]
    [string]$Display = "gtk",
    [int]$MemoryMB = 4096,
    [int]$Smp = 4,
    [int]$MonitorPort = 4455
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Image = Join-Path $Root "image\cielos.qcow2"
if (-not (Test-Path $Image)) {
    throw "CielOS image not found at $Image. Run scripts\build_os.ps1 first."
}

$QemuCandidates = @(
    (Join-Path $Root "tools\qemu\qemu-system-x86_64.exe"),
    "C:\Program Files\qemu\qemu-system-x86_64.exe"
)
$QemuExe = $QemuCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $QemuExe) {
    $c = Get-Command qemu-system-x86_64 -ErrorAction SilentlyContinue
    if ($c) { $QemuExe = $c.Source }
}
if (-not $QemuExe) {
    throw "qemu-system-x86_64.exe not found."
}

$SerialLog = Join-Path $Root "image\boot_serial.log"
$DisplayArgs = if ($Headless) {
    @("-display", "none", "-device", "virtio-vga,xres=1440,yres=900")
} elseif ($Display -eq "sdl") {
    @("-display", "sdl", "-device", "virtio-vga,xres=1440,yres=900")
} else {
    @("-display", "gtk,show-menubar=off,zoom-to-fit=on", "-device", "virtio-vga,xres=1440,yres=900")
}

$AccelHelp = (& $QemuExe -accel help 2>&1) -join "`n"
$AccelArgs = if ($AccelHelp -match "whpx") {
    @("-accel", "whpx", "-cpu", "max,-avx512f")
} else {
    @("-accel", "tcg,thread=multi", "-cpu", "max")
}

$ArgsList = @(
    $AccelArgs +
    @(
        "-m", "$MemoryMB",
        "-smp", "$Smp",
        "-name", "CielOS 2.0",
        "-drive", "file=$Image,format=qcow2,if=virtio",
        "-nic", "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:19001-:9001,hostfwd=tcp:127.0.0.1:19002-:9002",
        "-device", "virtio-keyboard-pci",
        "-device", "virtio-tablet-pci",
        "-serial", "file:$SerialLog",
        "-monitor", "tcp:127.0.0.1:$MonitorPort,server,nowait"
    ) +
    $DisplayArgs
)

Write-Host "=== Booting CielOS 2.0 Standalone Linux OS ===" -ForegroundColor Cyan
Write-Host "QEMU : $QemuExe"
Write-Host "Disk : $Image"
Write-Host "Stack: 100% Standalone inside Linux VM (Ollama :8081 + ciel-sysd :9001 + ciel-mind :9002 + Cage Wayland)"
Write-Host "Debug: HostFwd sysd=http://127.0.0.1:19001 | desktop=http://127.0.0.1:19002" -ForegroundColor Green

& $QemuExe @ArgsList
