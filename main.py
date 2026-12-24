#!/usr/bin/env python3
"""The Guest of Honor Arrived Early.

A golden retriever has seated itself at the head of the Christmas
dinner table, napkin tucked neatly into its collar, front paws placed
politely on the tablecloth. In front of it sits a serving platter
holding nothing but a picked-clean turkey skeleton. Cranberry paw
prints cross the cloth, the gravy boat is overturned, a single
cranberry is stuck to its forehead, and its place card reads
"GUEST OF HONOR". It stares at the camera with wide, wounded,
completely innocent eyes.

This program validates the shipped picture (a whole JPEG, at most
1024 by 1024 pixels and at most 1 MiB) and writes it, byte for byte,
to /output/entry.png, where the competition gate accepts a whole PNG
or JPEG. Validation is done with the standard library alone so the
entry runs in a bare sandbox with no third-party packages.
"""

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "entry.jpg"
TARGET = Path("/output/entry.png")

MAX_BYTES = 1_048_576  # 1 MiB gate cap
MAX_SIDE = 1024  # gate cap on width and height

# JPEG markers that carry a frame header with the picture dimensions.
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
               0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
# Markers with no length field and no payload.
STANDALONE = {0x01, 0xD8} | set(range(0xD0, 0xD8))


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) parsed from a JPEG's frame header."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        raise ValueError("picture does not start with a JPEG signature")
    if data[-2] != 0xFF or data[-1] != 0xD9:
        raise ValueError("picture does not end with a JPEG end marker")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f"expected a JPEG marker at byte {pos}")
        marker = data[pos + 1]
        if marker in STANDALONE:
            pos += 2
            continue
        (length,) = struct.unpack_from(">H", data, pos + 2)
        if length < 2 or pos + 2 + length > len(data):
            raise ValueError("truncated JPEG segment")
        if marker in SOF_MARKERS:
            height, width = struct.unpack_from(">HH", data, pos + 5)
            return width, height
        if marker == 0xDA:  # start of scan: header ended, no frame seen
            break
        pos += 2 + length
    raise ValueError("no JPEG frame header found")


def check_picture(data: bytes) -> tuple[int, int]:
    """Enforce the gate caps and return the picture's dimensions."""
    if not data:
        raise ValueError("picture is empty")
    if len(data) > MAX_BYTES:
        raise ValueError(
            f"picture is {len(data)} bytes, over the {MAX_BYTES}-byte cap")
    width, height = jpeg_dimensions(data)
    if width == 0 or height == 0:
        raise ValueError(f"picture has a zero side: {width}x{height}")
    if width > MAX_SIDE or height > MAX_SIDE:
        raise ValueError(
            f"picture is {width}x{height}, over the {MAX_SIDE}px cap")
    return width, height


def write_entry(data: bytes, target: Path = TARGET) -> Path:
    """Write the picture atomically so a partial file is never seen."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".png.tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    return target


def main() -> int:
    if not SOURCE.is_file():
        print(f"missing entry picture: {SOURCE}", file=sys.stderr)
        return 1
    data = SOURCE.read_bytes()
    try:
        width, height = check_picture(data)
    except ValueError as exc:
        print(f"entry picture refused: {exc}", file=sys.stderr)
        return 1
    out = write_entry(data)
    print(f"wrote {out}: {width}x{height} JPEG, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
