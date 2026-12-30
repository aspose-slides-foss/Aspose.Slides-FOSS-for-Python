"""A removed layout slide leaves nothing of itself in the package."""

from __future__ import annotations

from aspose.slides_foss import Presentation, ShapeType

from conftest import create_test_png

from .harness import NS

MASTER = "ppt/slideMasters/slideMaster1.xml"


def _layout_parts(package):
    return [n for n in package.namelist if n.startswith("ppt/slideLayouts/")]


def test_only_the_used_layout_is_left_in_the_package(produced):
    pres = Presentation()
    pres.layout_slides.remove_unused()
    package = produced(pres)

    package.assert_package_is_consistent()
    package.assert_every_part_is_reachable()
    assert len(_layout_parts(package)) == 2  # the layout and its .rels
    ids = package.xml(MASTER).xpath("//p:sldLayoutId", namespaces=NS)
    assert len(ids) == 1


def test_a_master_without_layouts_has_no_layout_id_list(produced):
    pres = Presentation()
    pres.slides.remove_at(0)
    pres.layout_slides.remove_unused()
    package = produced(pres)

    package.assert_package_is_consistent()
    package.assert_every_part_is_reachable()
    assert _layout_parts(package) == []
    assert not package.xml(MASTER).xpath("//p:sldLayoutIdLst", namespaces=NS)


def test_pictures_go_with_the_layout_unless_something_else_uses_them(produced):
    pres = Presentation()
    only_layout = pres.images.add_image(create_test_png(1, 0, 0))
    shared = pres.images.add_image(create_test_png(2, 0, 0))
    used = pres.slides[0].layout_slide
    layout = next(item for item in pres.layout_slides if item is not used)
    for image in (only_layout, shared):
        layout.shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 50, 50, image)
    pres.slides[0].shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 50, 50, shared)
    pres.layout_slides.remove_unused()
    package = produced(pres)

    package.assert_package_is_consistent()
    package.assert_every_part_is_reachable()
    media = [n for n in package.namelist if n.startswith("ppt/media/")]
    assert [package.read(n) for n in media] == [create_test_png(2, 0, 0)]
