"""
Finding the parts of an OPC package that its relationships lead to.
"""

from __future__ import annotations
import posixpath
from contextlib import contextmanager
from typing import Collection, Iterator, TYPE_CHECKING

from .content_types import ContentTypesManager
from .relationships import RelationshipsManager

if TYPE_CHECKING:
    from .opc_package import OpcPackage


def related_parts(package: OpcPackage, source_part: str,
                  skip_types: Collection[str] = ()) -> set[str]:
    """
    Get the parts that relationships lead to from a part, directly or not.

    Args:
        package: The OPC package.
        source_part: The part to start from; empty string for the package itself.
        skip_types: Relationship types that are not followed.

    Returns:
        Names of the existing parts reached, without ``source_part``.
    """
    # Part names are compared without case (ISO/IEC 29500-2)
    names = {name.lower(): name for name in package.get_part_names()}
    reached: set[str] = set()
    pending = [source_part]
    while pending:
        part = pending.pop()
        for rel in RelationshipsManager(package, part).get_all_relationships():
            if rel.target_mode == 'External' or rel.type in skip_types:
                continue
            path = posixpath.normpath(posixpath.join('/', posixpath.dirname(part), rel.target))
            target = names.get(path.lstrip('/').lower())
            if target is not None and target not in reached:
                reached.add(target)
                pending.append(target)
    reached.discard(source_part)
    return reached


@contextmanager
def unreachable_parts_omitted(package: OpcPackage, candidates: Collection[str]) -> Iterator[None]:
    """
    Take the candidates that nothing refers to out of the package for a while.

    They are put back on exit, so objects that still hold them keep working.
    """
    unused = set(candidates) - related_parts(package, '') if candidates else set()
    removed: dict[str, bytes] = {}
    for name in unused:
        for part in (name, RelationshipsManager._get_rels_part_name(name)):
            content = package.get_part(part)
            if content is not None:
                removed[part] = content
                package.delete_part(part)
    if not removed:
        yield
        return

    types_before = package.get_part(ContentTypesManager.PART_NAME)
    content_types = ContentTypesManager(package)
    # Not any(): every override has to go
    if [name for name in removed if content_types.remove_override(name)]:
        content_types.save()
    try:
        yield
    finally:
        for part, content in removed.items():
            package.set_part(part, content)
        if types_before is not None:
            package.set_part(ContentTypesManager.PART_NAME, types_before)
