# Boot CielOS 3.0 Standalone Autonomous Linux OS (100% self-contained, VirGL GPU + Audio + Adaptive Resolution!)
param(
    [switch]$Headless,
    [switch]$SoftwareGL,
    [int]$MemoryMB = 0,
    [int]$Smp = 0,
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

# Dynamically size RAM & vCPUs to host hardware (e.g. 8GB / 8 vCPU on 32GB / 16T workstations)
if ($MemoryMB -le 0) {
    try {
        $hostRamMB = [int]((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1MB)
        if ($hostRamMB -ge 24000) { $MemoryMB = 8192 }
        elseif ($hostRamMB -ge 14000) { $MemoryMB = 6144 }
        else { $MemoryMB = 4096 }
    } catch { $MemoryMB = 6144 }
}
if ($Smp -le 0) {
    try {
        $threads = [int](Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
        $Smp = [Math]::Max(4, [Math]::Min(8, [int]($threads / 2)))
    } catch { $Smp = 4 }
}

$SerialLog = Join-Path $Root "image\boot_serial.log"
# Adaptive resolution via virtio-gpu EDID: resizing the QEMU window dynamically resizes the Linux desktop 1:1!
$DisplayArgs = if ($Headless) {
    @("-display", "none", "-device", "virtio-vga,edid=on,xres=1600,yres=960")
} elseif ($SoftwareGL) {
    @("-display", "gtk,show-menubar=off", "-device", "virtio-vga,edid=on,xres=1600,yres=960")
} else {
    @("-display", "sdl,gl=on", "-device", "virtio-vga-gl,edid=on,xres=1600,yres=960")
}

$AudioArgs = if ($Headless) {
    @()
} else {
    @("-audiodev", "dsound,id=snd0", "-device", "virtio-sound-pci,audiodev=snd0")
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
        "-name", "CielOS 3.0",
        "-drive", "file=$Image,format=qcow2,if=virtio,cache=writeback,discard=unmap,detect-zeroes=unmap",
        "-nic", "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:19001-:9001,hostfwd=tcp:127.0.0.1:19002-:9002",
        "-device", "virtio-keyboard-pci",
        "-device", "virtio-tablet-pci",
        "-serial", "file:$SerialLog",
        "-monitor", "tcp:127.0.0.1:$MonitorPort,server,nowait"
    ) +
    $AudioArgs +
    $DisplayArgs
)

$GpuLabel = if ($Headless) { "Headless" } elseif ($SoftwareGL) { "GTK 1:1 Software" } else { "VirGL 3D GPU (SDL OpenGL)" }
Write-Host "=== Booting CielOS 3.0 Standalone Autonomous Linux OS ===" -ForegroundColor Cyan
Write-Host "Hardware: $Smp vCPU | $MemoryMB MB RAM | GPU: $GpuLabel | Audio: VirtIO Sound"
Write-Host "Disk    : $Image"
Write-Host "Desktop : KDE Plasma 6 (Porcelain Daylight) + Native QML Ciel AI Top Bar + Alt+Space Spotlight"
Write-Host "Resize  : Drag window border or press Ctrl+Alt+F for adaptive 1:1 resolution!" -ForegroundColor Green

& $QemuExe @ArgsList
