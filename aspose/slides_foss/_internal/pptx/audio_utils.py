"""
Helpers for embedded audio: content sniffing, the default icon and the media
node a slide's timing tree holds for each sound. The parts and the XML that
ties a p:pic to its sound are in media_utils.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Optional

import lxml.etree as ET

from . import emf
from .constants import NS, Elements

if TYPE_CHECKING:
    from .slide_part import SlidePart

_ASF_HEADER = bytes.fromhex('3026B2758E66CF11A6D900AA0062CE6C')
_M4A_BRANDS = (b'M4A ', b'M4B ', b'M4P ')


def sniff_audio(data: bytes) -> tuple[str, str]:
    """(content type, part extension) of audio data, from its first bytes.

    WAVE files are ``audio/wav`` and ASF files ``audio/x-ms-wma``; everything
    else is ``audio/unknown``, stored as ``mp3`` for MPEG audio (an ID3 tag or
    a frame sync), ``m4a`` for an MPEG-4 audio file, and ``audio`` otherwise.
    """
    if len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WAVE':
        return 'audio/wav', 'wav'
    if data.startswith(_ASF_HEADER):
        return 'audio/x-ms-wma', 'wma'
    if data.startswith(b'ID3') or (len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return 'audio/unknown', 'mp3'
    if len(data) >= 12 and data[4:8] == b'ftyp' and data[8:12] in _M4A_BRANDS:
        return 'audio/unknown', 'm4a'
    return 'audio/unknown', 'audio'


# ---------------------------------------------------------------- the icon

_ICON_SIZE = 256        # logical units, 96 per inch
_ICON: Optional[bytes] = None


def _arc(cx: int, cy: int, radius: int, half_angle: float, steps: int = 16) -> list[tuple[int, int]]:
    """Points of an arc to the right of (cx, cy), from -half_angle to +half_angle degrees."""
    out = []
    for i in range(steps + 1):
        angle = math.radians(-half_angle + 2 * half_angle * i / steps)
        out.append((round(cx + radius * math.cos(angle)), round(cy + radius * math.sin(angle))))
    return out


def default_icon_emf() -> bytes:
    """The picture an audio frame shows: a speaker with sound waves, drawn as an
    Enhanced Metafile so it stays sharp at any frame size."""
    global _ICON
    if _ICON is None:
        size = _ICON_SIZE
        speaker = [(36, 100), (88, 100), (148, 44), (148, 212), (88, 156), (36, 156)]
        records = [
            emf.record(emf.EMR_SETMAPMODE, b'\x01\x00\x00\x00'),             # MM_TEXT
            emf.solid_brush(1, emf.rgb(0x33, 0xB5, 0xE5)),                   # speaker fill
            emf.pen(2, 10, emf.rgb(0x1F, 0x4E, 0x6B)),                       # speaker outline
            emf.pen(3, 14, emf.rgb(0x1F, 0x4E, 0x6B)),                       # sound waves
            emf.select(1),
            emf.select(2),
            emf.polygon(speaker),
            emf.select(3),
            emf.select(emf.NULL_BRUSH),
        ]
        records += [emf.polyline(_arc(148, 128, radius, 38)) for radius in (36, 64, 92)]
        records += [emf.select(emf.BLACK_PEN), emf.select(emf.WHITE_BRUSH),
                    emf.delete(1), emf.delete(2), emf.delete(3)]
        _ICON = emf.metafile(size, size, records, handles=3)
    return _ICON


# ---------------------------------------------------------------- timing

# PowerPoint's default volume, in thousandths of a percent
DEFAULT_VOLUME = '80000'
# p:cMediaNode/@numSld for a sound that plays across all slides
ALL_SLIDES = '999'


def _root_child_tn_lst(slide_part: 'SlidePart') -> ET._Element:
    timing = slide_part.ensure_timing_element()
    root_ctn = timing.find(f'{Elements.P_TN_LST}/{Elements.P_PAR}/{Elements.P_C_TN}')
    if root_ctn is None:
        raise RuntimeError('The slide timing has no root time node')
    child_tn = root_ctn.find(Elements.P_CHILD_TN_LST)
    if child_tn is None:
        child_tn = ET.SubElement(root_ctn, Elements.P_CHILD_TN_LST)
    return child_tn


def media_node(slide_part: 'SlidePart', shape_id: str) -> Optional[ET._Element]:
    """The p:cMediaNode of the sound of shape ``shape_id``, or None."""
    timing = slide_part.timing_element
    if timing is None:
        return None
    for node in timing.iter(f'{NS.P}cMediaNode'):
        target = node.find(f'{Elements.P_TGT_EL}/{Elements.P_SP_TGT}')
        if target is not None and target.get('spid') == shape_id:
            return node
    return None


def ensure_media_node(slide_part: 'SlidePart', shape_id: str) -> ET._Element:
    """The p:cMediaNode of the sound of shape ``shape_id``, added at PowerPoint's
    default volume if the slide has none."""
    existing = media_node(slide_part, shape_id)
    if existing is not None:
        return existing
    child_tn = _root_child_tn_lst(slide_part)
    audio = ET.SubElement(child_tn, f'{NS.P}audio')
    node = ET.SubElement(audio, f'{NS.P}cMediaNode', vol=DEFAULT_VOLUME)
    ctn = ET.SubElement(node, Elements.P_C_TN, id=str(slide_part.next_ctn_id()),
                        fill='hold', display='0')
    st_cond = ET.SubElement(ctn, Elements.P_ST_COND_LST)
    ET.SubElement(st_cond, Elements.P_COND, delay='indefinite')
    end_cond = ET.SubElement(ctn, f'{NS.P}endCondLst')
    for event in ('onPrev', 'onStopAudio'):
        cond = ET.SubElement(end_cond, Elements.P_COND, evt=event, delay='0')
        target = ET.SubElement(cond, Elements.P_TGT_EL)
        ET.SubElement(target, Elements.P_SLD_TGT)
    target = ET.SubElement(node, Elements.P_TGT_EL)
    ET.SubElement(target, Elements.P_SP_TGT, spid=shape_id)
    return node
