"""Create desktop/build/icon.ico (simple shield mark for AgentShield)."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "icon.ico"

# Brand: deep blue shield on transparent, light blue accent.
BG = (22, 78, 120, 255)
FG = (120, 200, 255, 255)
TRANSPARENT = (0, 0, 0, 0)

SIZE = 256


def inside_shield(x: float, y: float) -> bool:
    y = y - 0.08
    if y < -0.55 or y > 0.45:
        return False
    nx = abs(x) / max(0.35, 0.55 - y * 0.35)
    return nx <= 1.0


def pixel(x: int, y: int) -> tuple[int, int, int, int]:
    fx = (x / (SIZE - 1)) * 2.0 - 1.0
    fy = 1.0 - (y / (SIZE - 1)) * 2.0
    if not inside_shield(fx, fy):
        return TRANSPARENT
    # Inner chevron
    if -0.12 <= fx <= 0.12 and -0.05 <= fy <= 0.22:
        return FG
    if abs(fx) < 0.28 and 0.05 < fy < 0.15 and abs(fx) > abs(fy - 0.1) * 1.8:
        return FG
    return BG


def build_rgba() -> bytes:
    rows = []
    for y in range(SIZE):
        row = bytearray()
        row.append(0)  # PNG filter type: None
        for x in range(SIZE):
            r, g, b, a = pixel(x, y)
            row.extend((b, g, r, a))
        rows.append(bytes(row))
    return b"".join(rows)


def png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def rgba_to_png(rgba: bytes, size: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    compressed = zlib.compress(rgba, 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", compressed)
        + png_chunk(b"IEND", b"")
    )


def write_ico(png_data: bytes, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Single embedded PNG image (Vista+).
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack(
        "<BBBBHHII",
        SIZE if SIZE < 256 else 0,
        SIZE if SIZE < 256 else 0,
        0,
        0,
        1,
        32,
        len(png_data),
        6 + 16,
    )
    path.write_bytes(header + entry + png_data)


def main() -> None:
    rgba = build_rgba()
    png = rgba_to_png(rgba, SIZE)
    write_ico(png, OUT)
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()