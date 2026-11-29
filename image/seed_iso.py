"""Pure-Python ISO9660 + Joliet NoCloud seed generator (LABEL=cidata) for cloud-init."""
from __future__ import annotations

import struct
from pathlib import Path

SECTOR = 2048


def _both16(v: int) -> bytes:
    return struct.pack("<H", v) + struct.pack(">H", v)


def _both32(v: int) -> bytes:
    return struct.pack("<I", v) + struct.pack(">I", v)


def _dir_record(name_bytes: bytes, extent_lba: int, data_len: int, is_dir: bool = False) -> bytes:
    flags = 0x02 if is_dir else 0x00
    date7 = bytes([126, 11, 30, 0, 0, 0, 0])
    rec = bytearray([0, 0])
    rec.extend(_both32(extent_lba))
    rec.extend(_both32(data_len))
    rec.extend(date7)
    rec.append(flags)
    rec.extend([0, 0])
    rec.extend(_both16(1))
    rec.append(len(name_bytes))
    rec.extend(name_bytes)
    if len(rec) % 2 == 1:
        rec.append(0)
    rec[0] = len(rec)
    return bytes(rec)


def _pad_sector(data: bytes) -> bytes:
    rem = len(data) % SECTOR
    return data if rem == 0 else data + b"\x00" * (SECTOR - rem)


def _pad_ascii(text: str, length: int) -> bytes:
    return text.encode("ascii", errors="replace")[:length].ljust(length, b" ")


def _pad_utf16be(text: str, byte_len: int) -> bytes:
    return text.encode("utf-16-be")[:byte_len].ljust(byte_len, b"\x00")


def build_cidata_iso(out_path: Path, user_data: str, meta_data: str) -> None:
    files = [
        ("meta-data", meta_data.encode("utf-8")),
        ("user-data", user_data.encode("utf-8")),
    ]
    pvd_root_lba, svd_root_lba, next_lba = 19, 20, 21
    extents: list[tuple[str, bytes, int]] = []
    for fname, content in files:
        lba = next_lba
        next_lba += max(1, (len(content) + SECTOR - 1) // SECTOR)
        extents.append((fname, content, lba))

    pvd_root = bytearray()
    pvd_root.extend(_dir_record(b"\x00", pvd_root_lba, SECTOR, True))
    pvd_root.extend(_dir_record(b"\x01", pvd_root_lba, SECTOR, True))
    for fname, content, lba in extents:
        pvd_root.extend(_dir_record((fname.upper() + ";1").encode("ascii"), lba, len(content)))

    svd_root = bytearray()
    svd_root.extend(_dir_record(b"\x00", svd_root_lba, SECTOR, True))
    svd_root.extend(_dir_record(b"\x01", svd_root_lba, SECTOR, True))
    for fname, content, lba in extents:
        svd_root.extend(_dir_record((fname + ";1").encode("utf-16-be"), lba, len(content)))

    date17 = b"2026113000000000\x00"
    empty17 = b"0000000000000000\x00"

    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[8:40] = _pad_ascii("LINUX", 32)
    pvd[40:72] = _pad_ascii("cidata", 32)
    pvd[80:88] = _both32(next_lba)
    pvd[120:124] = _both16(1)
    pvd[124:128] = _both16(1)
    pvd[128:132] = _both16(SECTOR)
    pvd[156:190] = _dir_record(b"\x00", pvd_root_lba, SECTOR, True)
    pvd[190:318] = _pad_ascii("CIELOS", 128)
    pvd[318:446] = _pad_ascii("CIELOS BUILDER", 128)
    pvd[446:574] = _pad_ascii("CIELOS", 128)
    pvd[574:702] = _pad_ascii("CIELOS SEED", 128)
    pvd[813:830] = date17
    pvd[830:847] = date17
    pvd[847:864] = empty17
    pvd[864:881] = empty17
    pvd[881] = 1

    svd = bytearray(SECTOR)
    svd[0] = 2
    svd[1:6] = b"CD001"
    svd[6] = 1
    svd[8:40] = _pad_utf16be("LINUX", 32)
    svd[40:72] = _pad_utf16be("cidata", 32)
    svd[80:88] = _both32(next_lba)
    svd[88:91] = b"%/E"
    svd[120:124] = _both16(1)
    svd[124:128] = _both16(1)
    svd[128:132] = _both16(SECTOR)
    svd[156:190] = _dir_record(b"\x00", svd_root_lba, SECTOR, True)
    svd[813:830] = date17
    svd[830:847] = date17
    svd[847:864] = empty17
    svd[864:881] = empty17
    svd[881] = 1

    term = bytearray(SECTOR)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        f.write(b"\x00" * (16 * SECTOR))
        f.write(pvd)
        f.write(svd)
        f.write(term)
        f.write(_pad_sector(bytes(pvd_root)))
        f.write(_pad_sector(bytes(svd_root)))
        for _, content, _ in extents:
            f.write(_pad_sector(content))
