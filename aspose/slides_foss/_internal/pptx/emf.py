"""
A minimal Enhanced Metafile writer for the vector pictures the library draws
itself (the default video cover and audio icon). Logical units are pixels of a
96-dpi device, so a picture's size in logical units is its size in pixels.
"""
from __future__ import annotations

import struct
from typing import Sequence

# Record types (MS-EMF 2.1.1)
EMR_HEADER = 1
EMR_EOF = 14
EMR_SETMAPMODE = 17
EMR_SETBKMODE = 18
EMR_SETTEXTALIGN = 22
EMR_SETTEXTCOLOR = 24
EMR_SELECTOBJECT = 37
EMR_CREATEPEN = 38
EMR_CREATEBRUSHINDIRECT = 39
EMR_DELETEOBJECT = 40
EMR_RECTANGLE = 43
EMR_EXTCREATEFONTINDIRECTW = 82
EMR_EXTTEXTOUTW = 84
EMR_POLYGON16 = 86
EMR_POLYLINE16 = 87

# Stock objects, selected to release the metafile's own objects before deleting them
WHITE_BRUSH = 0x80000000
NULL_BRUSH = 0x80000005
BLACK_PEN = 0x80000007
NULL_PEN = 0x80000008
SYSTEM_FONT = 0x8000000D


def rgb(red: int, green: int, blue: int) -> int:
    """A COLORREF."""
    return red | green << 8 | blue << 16


def record(kind: int, body: bytes) -> bytes:
    return struct.pack('<II', kind, 8 + len(body)) + body


def select(handle: int) -> bytes:
    return record(EMR_SELECTOBJECT, struct.pack('<I', handle))


def delete(handle: int) -> bytes:
    return record(EMR_DELETEOBJECT, struct.pack('<I', handle))


def solid_brush(handle: int, color: int) -> bytes:
    return record(EMR_CREATEBRUSHINDIRECT, struct.pack('<4I', handle, 0, color, 0))


def pen(handle: int, width: int, color: int) -> bytes:
    """A solid pen; one wider than a pixel draws with round ends and joins."""
    return record(EMR_CREATEPEN, struct.pack('<2I2iI', handle, 0, width, 0, color))


def rectangle(left: int, top: int, right: int, bottom: int) -> bytes:
    return record(EMR_RECTANGLE, struct.pack('<4i', left, top, right, bottom))


def _points16(kind: int, points: Sequence[tuple[int, int]]) -> bytes:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    flat = [c for p in points for c in p]
    return record(kind, struct.pack('<4iI', min(xs), min(ys), max(xs), max(ys), len(points))
                  + struct.pack('<%dh' % len(flat), *flat))


def polygon(points: Sequence[tuple[int, int]]) -> bytes:
    """A closed shape, filled with the brush and outlined with the pen."""
    return _points16(EMR_POLYGON16, points)


def polyline(points: Sequence[tuple[int, int]]) -> bytes:
    """An open line drawn with the pen."""
    return _points16(EMR_POLYLINE16, points)


def metafile(width: int, height: int, records: list[bytes], handles: int) -> bytes:
    """A complete metafile of ``width`` x ``height`` logical units.

    ``handles`` is the number of objects the records create.
    """
    body = b''.join(records) + record(EMR_EOF, struct.pack('<III', 0, 16, 20))
    # A 1920 x 1080 device of 508 x 285.75 mm: 96 logical units per inch.
    frame = (round(width * 2540 / 96), round(height * 2540 / 96))
    header_size = 108
    fields = (struct.pack('<4i', 0, 0, width - 1, height - 1)
              + struct.pack('<4i', 0, 0, frame[0], frame[1])
              + struct.pack('<II', 0x464D4520, 0x10000)                # " EMF", version
              + struct.pack('<IIHHIII2i2i', header_size + len(body), len(records) + 2,
                            handles + 1, 0, 0, 0, 0, 1920, 1080, 508, 286)
              + struct.pack('<III2i', 0, 0, 0, 508000, 285750))
    return record(EMR_HEADER, fields) + body
