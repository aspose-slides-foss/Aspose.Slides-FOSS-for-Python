"""
Helpers for embedded videos: content sniffing, the default cover picture and
the XML that ties a p:pic to its video.
"""
from __future__ import annotations

import posixpath
import struct
from typing import TYPE_CHECKING, Optional

import lxml.etree as ET

from .constants import NS

if TYPE_CHECKING:
    from .slide_part import SlidePart

# The p:ext that carries p14:media, the relationship PowerPoint 2010 and later
# play the video from.
MEDIA_EXT_URI = '{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}'
P14 = 'http://schemas.microsoft.com/office/powerpoint/2010/main'
MEDIA_REL_TYPE = 'http://schemas.microsoft.com/office/2007/relationships/media'
VIDEO_REL_TYPE = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/video'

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


def _record(kind: int, body: bytes) -> bytes:
    return struct.pack('<II', kind, 8 + len(body)) + body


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
    return _record(84, bounds + struct.pack('<Iff', 1, 0.0, 0.0) + emr_text
                   + chars + struct.pack('<%di' % len(advances), *advances))


def default_cover_emf() -> bytes:
    """The picture a video frame shows until it is given a cover."""
    global _COVER
    if _COVER is None:
        width, height = _COVER_SIZE
        face = 'Arial'.encode('utf-16-le').ljust(64, b'\x00')
        logfont = struct.pack('<5i8B', -_COVER_EM, 0, 0, 0, 700, 0, 0, 0, 0, 0, 0, 4, 0) + face
        records = [
            _record(17, struct.pack('<I', 1)),                                # SETMAPMODE MM_TEXT
            _record(18, struct.pack('<I', 1)),                                # SETBKMODE TRANSPARENT
            _record(39, struct.pack('<4I', 1, 0, 0x00FFFFFF, 0)),             # CREATEBRUSHINDIRECT white
            _record(37, struct.pack('<I', 1)),                                # SELECTOBJECT the brush
            _record(37, struct.pack('<I', 0x80000008)),                       # SELECTOBJECT NULL_PEN
            _record(43, struct.pack('<4i', 0, 0, width + 1, height + 1)),     # RECTANGLE: the background
            _record(82, struct.pack('<I', 2) + logfont),                      # EXTCREATEFONTINDIRECTW
            _record(37, struct.pack('<I', 2)),                                # SELECTOBJECT the font
            _record(22, struct.pack('<I', 6 | 24)),                           # SETTEXTALIGN center, baseline
            _record(24, struct.pack('<I', 0x008080FF)),                       # SETTEXTCOLOR #FF8080
        ]
        records += [_text_record(text, width // 2, baseline) for text, baseline in _COVER_LINES]
        records += [
            _record(37, struct.pack('<I', 0x8000000D)),                       # SELECTOBJECT SYSTEM_FONT
            _record(37, struct.pack('<I', 0x80000000)),                       # SELECTOBJECT WHITE_BRUSH
            _record(40, struct.pack('<I', 1)),                                # DELETEOBJECT the brush
            _record(40, struct.pack('<I', 2)),                                # DELETEOBJECT the font
            _record(14, struct.pack('<III', 0, 16, 20)),                      # EOF
        ]
        body = b''.join(records)
        # 96 logical units per inch: a 1920 x 1080 device of 508 x 285.75 mm
        frame = (round(width * 2540 / 96), round(height * 2540 / 96))
        header_fields = (struct.pack('<4i', 0, 0, width - 1, height - 1)
                         + struct.pack('<4i', 0, 0, frame[0], frame[1])
                         + struct.pack('<II', 0x464D4520, 0x10000))
        header_size = 108
        header_fields += struct.pack('<IIHHIII2i2i', header_size + len(body), len(records) + 1,
                                     3, 0, 0, 0, 0, 1920, 1080, 508, 286)
        header_fields += struct.pack('<III2i', 0, 0, 0, 508000, 285750)
        _COVER = _record(1, header_fields) + body
    return _COVER


def relative_target(source_part: str, target_part: str) -> str:
    """The target of a relationship from ``source_part`` to ``target_part``."""
    return posixpath.relpath(target_part, posixpath.dirname(source_part))


def _relationship_to(slide_part: 'SlidePart', rel_type: str, part_name: str) -> str:
    """The id of a relationship of ``rel_type`` to ``part_name``, added if there is none."""
    for rel in slide_part._rels_manager.get_relationships_by_type(rel_type):
        if rel.target_mode != 'External' and slide_part._resolve_target(rel.target) == part_name:
            return rel.id
    return slide_part._rels_manager.add_relationship(
        rel_type, relative_target(slide_part._part_name, part_name))


def link_video(slide_part: 'SlidePart', nv_pr: ET._Element, part_name: str) -> None:
    """Point the a:videoFile and p14:media of ``nv_pr`` at the video part ``part_name``."""
    video_id = _relationship_to(slide_part, VIDEO_REL_TYPE, part_name)
    media_id = _relationship_to(slide_part, MEDIA_REL_TYPE, part_name)
    slide_part._rels_manager.save()

    video_file = nv_pr.find(f'{NS.A}videoFile')
    if video_file is None:
        video_file = ET.Element(f'{NS.A}videoFile')
        # p:ph comes first; everything else in p:nvPr follows the media file.
        ph = nv_pr.find(f'{NS.P}ph')
        nv_pr.insert(0 if ph is None else nv_pr.index(ph) + 1, video_file)
    video_file.set(f'{NS.R}link', video_id)

    media = media_element(nv_pr)
    if media is None:
        ext_lst = nv_pr.find(f'{NS.P}extLst')
        if ext_lst is None:
            ext_lst = ET.SubElement(nv_pr, f'{NS.P}extLst')
        ext = ET.SubElement(ext_lst, f'{NS.P}ext', uri=MEDIA_EXT_URI)
        media = ET.SubElement(ext, f'{{{P14}}}media', nsmap={'p14': P14})
    media.set(f'{NS.R}embed', media_id)


def media_element(nv_pr: ET._Element) -> Optional[ET._Element]:
    """The p14:media element of ``nv_pr``, or None."""
    for ext in nv_pr.findall(f'{NS.P}extLst/{NS.P}ext'):
        if ext.get('uri') == MEDIA_EXT_URI:
            return ext.find(f'{{{P14}}}media')
    return None


def video_part_name(slide_part: 'SlidePart', nv_pr: ET._Element) -> Optional[str]:
    """The embedded video part a p:pic's p:nvPr refers to, or None for a linked or missing video."""
    candidates = []
    media = media_element(nv_pr)
    if media is not None:
        candidates.append(media.get(f'{NS.R}embed'))
    video_file = nv_pr.find(f'{NS.A}videoFile')
    if video_file is not None:
        candidates.append(video_file.get(f'{NS.R}link'))
    for rel_id in candidates:
        if not rel_id:
            continue
        rel = slide_part._rels_manager.get_relationship(rel_id)
        if rel is not None and rel.target_mode != 'External':
            return slide_part._resolve_target(rel.target)
    return None
