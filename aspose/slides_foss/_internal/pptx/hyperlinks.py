"""Reading and writing ``<a:hlinkClick>``, ``<a:hlinkHover>`` and ``<a:hlinkMouseOver>``.

A hyperlink is two things that have to stay in step: the element inside the
run properties or the non-visual drawing properties, and the relationship in
the owning part's ``.rels`` that its ``r:id`` resolves to.  Writing one without
the other produces a package a strict consumer rejects, so both sides live
here and no caller assembles them by hand.

* A link to a web page has an *external* ``hyperlink`` relationship.
* A link to a slide of the same presentation has an internal ``slide``
  relationship and ``action="ppaction://hlinksldjump"``.  All links from one
  part to the same slide share one relationship, so a relationship is released
  only when no link in the part uses it any more.
* A link to a slide of another presentation is refused: no relationship can
  reach a part of another package, and a slide jump without one is a file
  PowerPoint has to repair.  A ``ppaction://hlinksldjump?num=N`` link found in a
  file is still read, as the N-th slide of this presentation.
* A link without a target is written as a bare element, or with the action it
  was read with (such as ``ppaction://noaction``).
"""

from __future__ import annotations

from typing import Any, Optional

import lxml.etree as ET

from ..opc.relationships import REL_TYPES
from .child_order import sub_element_in_order
from .constants import NS, Elements

R_ID = f"{NS.R}id"

SLIDE_JUMP = 'ppaction://hlinksldjump'
NO_ACTION = 'ppaction://noaction'

_LINK_TAGS = (Elements.A_HLINK_CLICK, Elements.A_HLINK_HOVER, Elements.A_HLINK_MOUSE_OVER)
_NOTES_PREFIX = 'ppt/notesSlides/'


def _rels_manager(part):
    return getattr(part, '_rels_manager', None) if part is not None else None


def _part_name(part) -> str:
    return getattr(part, 'part_name', '') or getattr(part, '_part_name', '')


def _resolve(source_part: str, target: str) -> str:
    from .slide_part import SlidePart
    return SlidePart._resolve_target_static(source_part, target)


def _relative(source_part: str, target_part: str) -> str:
    from .slide_part import SlidePart
    return SlidePart._compute_relative_target(source_part, target_part)


def _slides_of(presentation) -> list:
    if presentation is None:
        return []
    return list(presentation.slides)


def _presentation_of(slide) -> Any:
    return getattr(slide, 'presentation', None) if slide is not None else None


def _slide_jump_number(action: str) -> Optional[int]:
    """N of ``ppaction://hlinksldjump?num=N``, or None."""
    prefix = SLIDE_JUMP + '?'
    if not action.startswith(prefix):
        return None
    for pair in action[len(prefix):].split('&'):
        key, _, value = pair.partition('=')
        if key == 'num':
            try:
                return int(value)
            except ValueError:
                return None
    return None


def get_hyperlink(parent: Optional[ET._Element], part, tag: str, owner_slide=None):
    """Return the hyperlink held by ``parent``'s ``tag`` child, or ``None``.

    ``owner_slide`` is the slide, layout or master holding ``parent``; links to
    slides are resolved among the slides of its presentation.
    """
    from ...Hyperlink import Hyperlink

    element = parent.find(tag) if parent is not None else None
    if element is None:
        return None

    # An attribute the file does not carry reads as an empty string.
    tooltip = element.get('tooltip', '')
    target_frame = element.get('tgtFrame', '')
    action = element.get('action') or ''
    rels = _rels_manager(part)
    rel_id = element.get(R_ID)
    relationship = rels.get_relationship(rel_id) if rel_id and rels is not None else None

    target_slide = None
    if relationship is not None and relationship.type == REL_TYPES['slide']:
        target_part = _resolve(_part_name(part), relationship.target)
        for slide in _slides_of(_presentation_of(owner_slide)):
            if slide._part_name == target_part:
                target_slide = slide
                break
    elif relationship is None:
        number = _slide_jump_number(action)
        slides = _slides_of(_presentation_of(owner_slide))
        if number is not None and 1 <= number <= len(slides):
            target_slide = slides[number - 1]

    if target_slide is not None:
        link = Hyperlink(target_slide)
    else:
        url = None
        if relationship is not None and relationship.type != REL_TYPES['slide']:
            url = relationship.target
        link = Hyperlink(url)
        if action and not action.startswith(SLIDE_JUMP):
            link._action = action
    link._tooltip = tooltip
    link._target_frame = target_frame
    link._bind(element, part)
    return link


def update_link_attribute(element: ET._Element, part, attribute: str, value: Optional[str]) -> bool:
    """Set ``attribute`` of a link element written earlier, and save its part.

    An empty or ``None`` value removes the attribute.  Returns ``False``, and
    changes nothing, when the element is no longer in its part: the link was
    replaced or removed, or its shape was deleted.
    """
    root = getattr(part, '_root', None)
    if root is None or element.getroottree().getroot() is not root:
        return False
    if value:
        element.set(attribute, value)
    else:
        element.attrib.pop(attribute, None)
    part.save()
    return True


def _release_relationship(part, rels, rel_id: str) -> None:
    """Remove ``rel_id`` from the part's relationships if no link uses it any more."""
    relationship = rels.get_relationship(rel_id)
    if relationship is None:
        return
    if relationship.type not in (REL_TYPES['hyperlink'], REL_TYPES['slide']):
        return
    # A notes slide's relationship to its own slide is structural, not a link.
    if relationship.type == REL_TYPES['slide'] and _part_name(part).startswith(_NOTES_PREFIX):
        return
    root = getattr(part, '_root', None)
    if root is not None:
        for element in root.iter(*_LINK_TAGS):
            if element.get(R_ID) == rel_id:
                return
    rels.remove_relationship(rel_id)


def _slide_target(part, rels, owner_slide, target) -> tuple[Optional[str], str]:
    """``(r:id, action)`` for a link from ``part`` to the slide ``target``."""
    target_presentation = _presentation_of(target)
    slides = _slides_of(target_presentation)
    index = next((i for i, slide in enumerate(slides) if slide is target), None)
    if index is None:
        raise ValueError('the target slide has been removed from its presentation')

    owner_presentation = _presentation_of(owner_slide)
    if owner_presentation is not None and target_presentation is not owner_presentation:
        raise ValueError(
            'the target slide belongs to another presentation; a hyperlink can jump only '
            'to a slide of its own presentation (clone the slide into this presentation '
            'with slides.add_clone() and link to the clone)'
        )

    if owner_presentation is None or rels is None:
        raise ValueError(
            'this object is not attached to a slide, so the hyperlink relationship '
            'cannot be created; add the shape to a slide first'
        )
    source = _part_name(part)
    target_part = target._part_name
    root = getattr(part, '_root', None)
    used = set()
    if root is not None:
        used = {element.get(R_ID) for element in root.iter(*_LINK_TAGS)}
    for relationship in rels.get_relationships_by_type(REL_TYPES['slide']):
        if relationship.id in used and _resolve(source, relationship.target) == target_part:
            return relationship.id, SLIDE_JUMP
    rel_id = rels.add_relationship(
        REL_TYPES['slide'], _relative(source, target_part), target_mode='Internal')
    return rel_id, SLIDE_JUMP


def set_hyperlink(parent: Optional[ET._Element], part, tag: str, value, owner_slide=None) -> None:
    """Set or clear the hyperlink held by ``parent``'s ``tag`` child.

    ``value`` is a :class:`~aspose.slides_foss.Hyperlink`, or ``None`` to
    remove the link and the relationship it owns.  The link object stays bound
    to the element written, so a later change to its ``tooltip`` or
    ``target_frame`` reaches the file.
    """
    from ...Hyperlink import Hyperlink

    if value is not None and not isinstance(value, Hyperlink):
        raise TypeError(f"a hyperlink must be a Hyperlink, not {type(value).__name__}")
    if parent is None:
        raise ValueError('this object is not attached to a slide, so a hyperlink cannot be stored')

    rels = _rels_manager(part)
    existing = parent.find(tag)
    if existing is not None:
        old_rel_id = existing.get(R_ID)
        parent.remove(existing)
        if old_rel_id and rels is not None:
            _release_relationship(part, rels, old_rel_id)

    if value is None:
        if rels is not None:
            rels.save()
        return

    link = value
    rel_id: Optional[str] = None
    action = link._action
    if link._target_slide is not None:
        rel_id, action = _slide_target(part, rels, owner_slide, link._target_slide)
    elif link.external_url:
        if rels is None:
            raise ValueError(
                'this object is not attached to a slide, so the hyperlink relationship '
                'cannot be created; add the shape to a slide first'
            )
        rel_id = rels.add_relationship(
            REL_TYPES['hyperlink'], link.external_url, target_mode='External')

    element = sub_element_in_order(parent, tag)
    if rel_id:
        element.set(R_ID, rel_id)
    if action:
        element.set('action', action)
    if link.tooltip:
        element.set('tooltip', link.tooltip)
    if link.target_frame:
        element.set('tgtFrame', link.target_frame)
    link._bind(element, part)
    if rels is not None:
        rels.save()


def remove_links_to_part(part, target_part: str) -> None:
    """Remove every link in ``part`` that jumps to ``target_part``, with its relationship."""
    rels = _rels_manager(part)
    root = getattr(part, '_root', None)
    if rels is None or root is None:
        return
    source = _part_name(part)
    rel_ids = {
        relationship.id
        for relationship in rels.get_relationships_by_type(REL_TYPES['slide'])
        if _resolve(source, relationship.target) == target_part
    }
    if source.startswith(_NOTES_PREFIX):
        return
    if not rel_ids:
        return
    for element in list(root.iter(*_LINK_TAGS)):
        if element.get(R_ID) in rel_ids:
            element.getparent().remove(element)
    for rel_id in rel_ids:
        rels.remove_relationship(rel_id)
    part.save()


def remove_links_with_ids(root: ET._Element, rel_ids: set) -> None:
    """Remove the link elements whose ``r:id`` is one of ``rel_ids``."""
    if not rel_ids:
        return
    for element in list(root.iter(*_LINK_TAGS)):
        if element.get(R_ID) in rel_ids:
            element.getparent().remove(element)
