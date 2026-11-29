# Build standalone bootable CielOS 2.0 Linux QCOW2 image (image/cielos.qcow2)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
uv run --project "$Root\braind" python "$Root\image\build_image.py"
