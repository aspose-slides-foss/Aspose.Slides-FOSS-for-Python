"""
What embedded audio and video have in common: the media parts under
ppt/media/, and the XML that ties a p:pic to the part it plays.

A media frame is a p:pic whose p:nvPr holds an a:videoFile or a:audioFile
(pointing at the part through a video or audio relationship) and, for
PowerPoint 2010 and later, a p14:media extension pointing at the same part
through a media relationship.
"""
from __future__ import annotations

import posixpath
import re
from typing import TYPE_CHECKING, Optional

import lxml.etree as ET

from .constants import NS

if TYPE_CHECKING:
    from ..opc import OpcPackage
    from .slide_part import SlidePart

MEDIA_EXT_URI = '{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}'
P14 = 'http://schemas.microsoft.com/office/powerpoint/2010/main'
MEDIA_REL_TYPE = 'http://schemas.microsoft.com/office/2007/relationships/media'
_FILE_REL_TYPES = {
    'video': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/video',
    'audio': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio',
}
_FILE_ELEMENTS = {'video': f'{NS.A}videoFile', 'audio': f'{NS.A}audioFile'}


# ---------------------------------------------------------------- parts

def media_order(part_name: str) -> tuple[str, int]:
    """Sort key for media1, media2, ..., media10, by number."""
    match = re.match(r'(.*?)(\d+)\.[^.]*$', part_name)
    return (match.group(1), int(match.group(2))) if match else (part_name, 0)


def media_parts(package: 'OpcPackage', content_type_prefix: str) -> list[tuple[str, str, bytes]]:
    """(part name, content type, data) of each part of ppt/media/ whose declared
    content type starts with ``content_type_prefix``, in part order."""
    from ..opc import ContentTypesManager
    content_types = ContentTypesManager(package)
    found = []
    for part_name in sorted(package.get_part_names(), key=media_order):
        if not part_name.startswith('ppt/media/'):
            continue
        content_type = content_types.get_content_type(part_name) or ''
        if content_type.startswith(content_type_prefix):
            found.append((part_name, content_type, package.get_part(part_name) or b''))
    return found


def store_media(package: 'OpcPackage', data: bytes, extension: str, content_type: str) -> str:
    """Write ``data`` as the next free ppt/media/mediaN part; return its name."""
    from ..opc import ContentTypesManager
    used = set()
    for part_name in package.get_part_names():
        match = re.match(r'ppt/media/media(\d+)\.', part_name)
        if match:
            used.add(int(match.group(1)))
    number = 1
    while number in used:
        number += 1
    part_name = 'ppt/media/media%d.%s' % (number, extension)
    package.set_part(part_name, data)
    set_media_content_type(package, part_name, content_type)
    return part_name


def set_media_content_type(package: 'OpcPackage', part_name: str, content_type: str) -> None:
    """Declare ``content_type`` for ``part_name``: as the default of its extension
    if the extension has none, otherwise as an override for this part alone."""
    from ..opc import ContentTypesManager
    content_types = ContentTypesManager(package)
    declared = content_types.get_content_type(part_name)
    if declared == content_type:
        return
    if declared is None:
        content_types._add_default_extension(part_name.rsplit('.', 1)[-1], content_type)
    else:
        content_types.add_override(part_name, content_type)
    content_types.save()


# ---------------------------------------------------------------- frames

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


def media_element(nv_pr: ET._Element) -> Optional[ET._Element]:
    """The p14:media element of ``nv_pr``, or None."""
    for ext in nv_pr.findall(f'{NS.P}extLst/{NS.P}ext'):
        if ext.get('uri') == MEDIA_EXT_URI:
            return ext.find(f'{{{P14}}}media')
    return None


def link_media(slide_part: 'SlidePart', nv_pr: ET._Element, part_name: str, kind: str) -> None:
    """Point the a:videoFile or a:audioFile (``kind``) and the p14:media of
    ``nv_pr`` at the media part ``part_name``."""
    file_id = _relationship_to(slide_part, _FILE_REL_TYPES[kind], part_name)
    media_id = _relationship_to(slide_part, MEDIA_REL_TYPE, part_name)
    slide_part._rels_manager.save()

    media_file = nv_pr.find(_FILE_ELEMENTS[kind])
    if media_file is None:
        media_file = ET.Element(_FILE_ELEMENTS[kind])
        # p:ph comes first; everything else in p:nvPr follows the media file.
        ph = nv_pr.find(f'{NS.P}ph')
        nv_pr.insert(0 if ph is None else nv_pr.index(ph) + 1, media_file)
    media_file.set(f'{NS.R}link', file_id)

    media = media_element(nv_pr)
    if media is None:
        ext_lst = nv_pr.find(f'{NS.P}extLst')
        if ext_lst is None:
            ext_lst = ET.SubElement(nv_pr, f'{NS.P}extLst')
        ext = ET.SubElement(ext_lst, f'{NS.P}ext', uri=MEDIA_EXT_URI)
        media = ET.SubElement(ext, f'{{{P14}}}media', nsmap={'p14': P14})
    media.set(f'{NS.R}embed', media_id)


def media_part_name(slide_part: 'SlidePart', nv_pr: ET._Element, kind: str) -> Optional[str]:
    """The embedded media part a p:pic's p:nvPr refers to, or None for a linked
    or missing one."""
    candidates = []
    media = media_element(nv_pr)
    if media is not None:
        candidates.append(media.get(f'{NS.R}embed'))
    media_file = nv_pr.find(_FILE_ELEMENTS[kind])
    if media_file is not None:
        candidates.append(media_file.get(f'{NS.R}link'))
    for rel_id in candidates:
        if not rel_id:
            continue
        rel = slide_part._rels_manager.get_relationship(rel_id)
        if rel is not None and rel.target_mode != 'External':
            return slide_part._resolve_target(rel.target)
    return None
