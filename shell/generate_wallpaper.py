#!/usr/bin/env python3
"""Generate a clean, airy 1440x900 Porcelain Daylight wallpaper PNG using Python stdlib only."""
from __future__ import annotations

import math
import struct
import sys
import zlib
from pathlib import Path


def generate_porcelain_wallpaper(out_path: Path, width: int = 1440, height: int = 900) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw = bytearray()

    # Soft multi-stop sky-cerulean + warm pearl + pale mint radial blend
    # Base: #eef4fb -> Top-left cerulean glow #c8e3fa -> Bottom-right mint glow #daf4ec -> Center pearl #f7f9fc
    for y in range(height):
        raw.append(0)  # PNG filter type 0 (None)
        ny = y / float(height - 1)
        for x in range(width):
            nx = x / float(width - 1)
            # Base soft vertical gradient
            r = 236.0 + 11.0 * ny
            g = 243.0 + 7.0 * ny
            b = 252.0 - 2.0 * ny

            # Top-left sky-cerulean halo
            d1 = math.hypot((nx - 0.16) * 1.15, (ny - 0.14) * 1.25)
            w1 = math.exp(-(d1 * d1) / 0.24)
            r = r * (1.0 - 0.42 * w1) + 178.0 * (0.42 * w1)
            g = g * (1.0 - 0.42 * w1) + 219.0 * (0.42 * w1)
            b = b * (1.0 - 0.42 * w1) + 252.0 * (0.42 * w1)

            # Right-bottom pale mint-aqua halo
            d2 = math.hypot((nx - 0.84) * 1.1, (ny - 0.72) * 1.15)
            w2 = math.exp(-(d2 * d2) / 0.22)
            r = r * (1.0 - 0.36 * w2) + 206.0 * (0.36 * w2)
            g = g * (1.0 - 0.36 * w2) + 244.0 * (0.36 * w2)
            b = b * (1.0 - 0.36 * w2) + 236.0 * (0.36 * w2)

            # Soft center pearl highlight
            d3 = math.hypot((nx - 0.48) * 1.0, (ny - 0.56) * 1.2)
            w3 = math.exp(-(d3 * d3) / 0.26)
            r = r * (1.0 - 0.35 * w3) + 252.0 * (0.35 * w3)
            g = g * (1.0 - 0.35 * w3) + 253.0 * (0.35 * w3)
            b = b * (1.0 - 0.35 * w3) + 255.0 * (0.35 * w3)

            raw.append(max(0, min(255, int(r + 0.5))))
            raw.append(max(0, min(255, int(g + 0.5))))
            raw.append(max(0, min(255, int(b + 0.5))))

    def chunk(ctype: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + ctype
            + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    out_path.write_bytes(png)


if __name__ == "__main__":
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/backgrounds/cielos/porcelain_daylight.png")
    generate_porcelain_wallpaper(dest)
    print(f"Generated wallpaper: {dest} ({dest.stat().st_size} bytes)")
