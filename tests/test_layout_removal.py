"""Tests for removing layout slides."""
import pytest

from aspose.slides_foss import Presentation, ShapeType

from conftest import create_test_png


def _names(layouts):
    return [layout.name for layout in layouts]


def _unused(pres):
    used = [slide.layout_slide for slide in pres.slides]
    return [layout for layout in pres.layout_slides if not any(layout is u for u in used)]


def test_remove_unused_keeps_used_layouts_and_slides(tmp_pptx):
    pres = Presentation()
    pres.slides.add_empty_slide(pres.layout_slides[1])
    pres.slides.add_empty_slide(pres.layout_slides[1])
    expected_slides = [slide.layout_slide.name for slide in pres.slides]
    expected = [n for n in _names(pres.layout_slides) if n in expected_slides]

    pres.layout_slides.remove_unused()

    assert _names(pres.layout_slides) == expected
    reopened = tmp_pptx(pres)
    assert _names(reopened.layout_slides) == expected
    assert _names(reopened.masters[0].layout_slides) == expected
    assert [slide.layout_slide.name for slide in reopened.slides] == expected_slides
    reopened.dispose()


def test_layouts_come_in_the_order_the_master_lists_them():
    with Presentation() as pres:
        assert _names(pres.layout_slides)[:3] == ['Title Slide', 'Title and Content', 'Section Header']
        assert _names(pres.masters[0].layout_slides) == _names(pres.layout_slides)


def test_remove_unused_is_repeatable():
    with Presentation() as pres:
        pres.layout_slides.remove_unused()
        pres.layout_slides.remove_unused()
        assert len(pres.layout_slides) == 1


def test_remove_unused_can_empty_the_master(tmp_pptx):
    pres = Presentation()
    pres.slides.remove_at(0)
    pres.layout_slides.remove_unused()
    pres.layout_slides.remove_unused()
    assert len(pres.layout_slides) == 0

    reopened = tmp_pptx(pres)
    assert len(reopened.masters) == 1
    assert len(reopened.layout_slides) == 0
    reopened.dispose()


def test_collections_already_held_see_the_removal():
    with Presentation() as pres:
        all_layouts = pres.layout_slides
        master_layouts = pres.masters[0].layout_slides
        count = len(all_layouts)
        _unused(pres)[0].remove()
        assert len(all_layouts) == len(master_layouts) == count - 1
        master_layouts.remove_unused()
        assert len(all_layouts) == len(master_layouts) == 1


def test_remove_by_reference_and_by_index(tmp_pptx):
    pres = Presentation()
    names = _names(pres.layout_slides)
    first, second, third = _unused(pres)[:3]
    gone = [first.name, second.name, third.name]

    pres.layout_slides.remove(first)
    layouts = pres.masters[0].layout_slides
    layouts.remove_at(_names(layouts).index(second.name))
    third.remove()

    expected = [n for n in names if n not in gone]
    assert _names(pres.layout_slides) == expected
    reopened = tmp_pptx(pres)
    assert _names(reopened.layout_slides) == expected
    reopened.dispose()


@pytest.mark.parametrize('remove', [
    lambda pres, layout: layout.remove(),
    lambda pres, layout: pres.layout_slides.remove(layout),
    lambda pres, layout: pres.masters[0].layout_slides.remove(layout),
    lambda pres, layout: pres.masters[0].layout_slides.remove_at(
        _names(pres.masters[0].layout_slides).index(layout.name)),
])
def test_a_layout_in_use_is_not_removed(remove):
    with Presentation() as pres:
        count = len(pres.layout_slides)
        with pytest.raises(RuntimeError, match='is used in presentation'):
            remove(pres, pres.slides[0].layout_slide)
        assert len(pres.layout_slides) == count


def test_a_layout_becomes_removable_when_its_slide_goes():
    with Presentation() as pres:
        layout = pres.slides[0].layout_slide
        pres.slides.remove_at(0)
        layout.remove()
        assert not any(item is layout for item in pres.layout_slides)


def test_remove_ignores_layouts_that_are_not_in_the_collection():
    with Presentation() as pres, Presentation() as other:
        count = len(pres.layout_slides)
        foreign = _unused(other)[0]
        pres.layout_slides.remove(foreign)
        pres.layout_slides.remove(None)
        assert len(pres.layout_slides) == len(other.layout_slides) == count

        removed = _unused(pres)[0]
        removed.remove()
        pres.layout_slides.remove(removed)
        assert len(pres.layout_slides) == count - 1


def test_a_removed_layout_is_detached():
    with Presentation() as pres:
        layout = _unused(pres)[0]
        name = layout.name
        layout.remove()
        assert layout.name == name
        assert layout.master_slide is None
        with pytest.raises(RuntimeError):
            layout.remove()


@pytest.mark.parametrize('index', [-1, 99])
def test_remove_at_rejects_an_index_out_of_range(index):
    with Presentation() as pres:
        count = len(pres.layout_slides)
        with pytest.raises(IndexError):
            pres.masters[0].layout_slides.remove_at(index)
        assert len(pres.layout_slides) == count


def test_masters_are_independent(tmp_pptx):
    pres = Presentation()
    all_layouts = pres.layout_slides
    count = len(all_layouts)
    with Presentation() as other:
        pres.masters.add_clone(other.masters[0])
    assert len(all_layouts) == count * 2
    first, second = pres.masters[0].layout_slides, pres.masters[1].layout_slides

    first.remove(second[3])
    assert (len(first), len(second)) == (count, count)
    second.remove_unused()
    assert (len(first), len(second), len(all_layouts)) == (count, 0, count)
    all_layouts.remove_unused()

    reopened = tmp_pptx(pres)
    assert [len(master.layout_slides) for master in reopened.masters] == [1, 0]
    reopened.dispose()


def test_a_picture_only_a_removed_layout_used_can_still_be_used(tmp_pptx, tmp_path):
    from aspose.slides_foss.export import SaveFormat
    pres = Presentation()
    image = pres.images.add_image(create_test_png(1, 2, 3))
    layout = _unused(pres)[0]
    layout.shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 50, 50, image)
    layout.remove()
    pres.save(str(tmp_path / 'without.pptx'), SaveFormat.PPTX)
    with Presentation(str(tmp_path / 'without.pptx')) as saved:
        assert len(saved.images) == 0

    pres.slides[0].shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 50, 50, image)
    reopened = tmp_pptx(pres)
    assert len(reopened.images) == 1
    reopened.dispose()
