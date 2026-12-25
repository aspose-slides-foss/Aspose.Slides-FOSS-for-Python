"""
Helpers for embedded videos: content sniffing and the default cover picture.
The parts and the XML that ties a p:pic to its video are in media_utils.
"""
from __future__ import annotations

import struct
from typing import Optional

from . import emf

_ASF_HEADER = bytes.fromhex('3026B2758E66CF11A6D900AA0062CE6C')


def sniff_video(data: bytes) -> tuple[str, str]:
    """(content type, part extension) of video data, from its first bytes.

    ISO base media files (MP4, QuickTime, M4V) are ``video/mp4``, ASF files are
    ``video/x-ms-wmv`` and AVI files ``video/avi``; anything else is
    ``video/unknown`` and is stored with the extension ``video``.
    """
    if len(data) >= 8 and data[4:8] == b'ftyp':
        return 'video/mp4', 'mp4'
    if data.startswith(_ASF_HEADER):
        return 'video/x-ms-wmv', 'wmv'
    if len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'AVI ':
        return 'video/avi', 'avi'
    return 'video/unknown', 'video'


# The default cover, drawn as an Enhanced Metafile so it stays sharp at any
# frame size: "No Image" in bold pink on white, 4:3.
_COVER_SIZE = (512, 384)                     # logical units, 96 per inch
_COVER_EM = 96                               # font size in logical units
_COVER_LINES = (('No', 166), ('Image', 278))  # text and baseline
# Advance widths of Arial Bold, per 1000 units of em
_ARIAL_BOLD = {'N': 722, 'o': 611, 'I': 278, 'm': 889, 'a': 556, 'g': 611, 'e': 556}

_COVER: Optional[bytes] = None


def _text_record(text: str, x: int, baseline: int) -> bytes:
    """EMR_EXTTEXTOUTW: ``text`` centred on ``x`` at ``baseline``."""
    advances = [round(_ARIAL_BOLD[ch] * _COVER_EM / 1000) for ch in text]
    chars = text.encode('utf-16-le')
    chars += b'\x00' * (-len(chars) % 4)
    fixed = 76                              # bytes before the string
    half = sum(advances) // 2
    bounds = struct.pack('<4i', x - half, baseline - _COVER_EM, x + half, baseline)
    emr_text = struct.pack('<2iIII4iI', x, baseline, len(text), fixed, 0,
                           0, 0, -1, -1, fixed + len(chars))
    return emf.record(emf.EMR_EXTTEXTOUTW, bounds + struct.pack('<Iff', 1, 0.0, 0.0) + emr_text
                      + chars + struct.pack('<%di' % len(advances), *advances))


def default_cover_emf() -> bytes:
    """The picture a video frame shows until it is given a cover."""
    global _COVER
    if _COVER is None:
        width, height = _COVER_SIZE
        face = 'Arial'.encode('utf-16-le').ljust(64, b'\x00')
        logfont = struct.pack('<5i8B', -_COVER_EM, 0, 0, 0, 700, 0, 0, 0, 0, 0, 0, 4, 0) + face
        records = [
            emf.record(emf.EMR_SETMAPMODE, struct.pack('<I', 1)),            # MM_TEXT
            emf.record(emf.EMR_SETBKMODE, struct.pack('<I', 1)),             # TRANSPARENT
            emf.solid_brush(1, emf.rgb(255, 255, 255)),
            emf.select(1),
            emf.select(emf.NULL_PEN),
            emf.rectangle(0, 0, width + 1, height + 1),                      # the background
            emf.record(emf.EMR_EXTCREATEFONTINDIRECTW, struct.pack('<I', 2) + logfont),
            emf.select(2),
            emf.record(emf.EMR_SETTEXTALIGN, struct.pack('<I', 6 | 24)),     # centre, baseline
            emf.record(emf.EMR_SETTEXTCOLOR, struct.pack('<I', emf.rgb(255, 128, 128))),
        ]
        records += [_text_record(text, width // 2, baseline) for text, baseline in _COVER_LINES]
        records += [emf.select(emf.SYSTEM_FONT), emf.select(emf.WHITE_BRUSH),
                    emf.delete(1), emf.delete(2)]
        _COVER = emf.metafile(width, height, records, handles=2)
    return _COVER
