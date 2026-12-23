"""Tests for hyperlinks to slides and HyperlinkManager."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import (
    Hyperlink,
    HyperlinkManager,
    IHyperlinkManager,
    Presentation,
    ShapeType,
)
from aspose.slides_foss.export import SaveFormat

SLIDE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
LINK_RE = r"<a:hlink(?:Click|Hover|MouseOver)\b[^>]*/>"


def _pres(n_slides=3):
    pres = Presentation()
    while len(pres.slides) < n_slides:
        pres.slides.add_empty_slide(pres.layout_slides[0])
    return pres


def _rect(slide, text=None):
    shape = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 10, 10, 100, 40)
    if text is not None:
        shape.text_frame.text = text
    return shape


def _portion_format(shape):
    return shape.text_frame.paragraphs[0].portions[0].portion_format


def _package(pres):
    buf = io.BytesIO()
    pres.save(buf, SaveFormat.PPTX)
    return zipfile.ZipFile(buf)


def _part_name(slide):
    return slide._part_name.rsplit("/", 1)[-1]


def _links(z, part="ppt/slides/slide1.xml"):
    return re.findall(LINK_RE, z.read(part).decode("utf-8"))


def _rels(z, part="ppt/slides/slide1.xml"):
    folder, name = part.rsplit("/", 1)
    xml = z.read(f"{folder}/_rels/{name}.rels").decode("utf-8")
    return re.findall(r'Id="(\w+)" Type="([^"]+)" Target="([^"]+)"(?: TargetMode="(\w+)")?', xml)


def _slide_rels(z, part="ppt/slides/slide1.xml"):
    return [r for r in _rels(z, part) if r[1] == SLIDE_REL]


def _assert_no_dangling_relationships(z):
    names = set(z.namelist())
    for rels_name in (n for n in names if n.endswith(".rels") and "/_rels/" in n):
        folder = rels_name.split("/_rels/")[0]
        source = folder + "/" + rels_name.rsplit("/", 1)[-1][:-5]
        xml = z.read(rels_name).decode("utf-8")
        for target, mode in re.findall(r'Target="([^"]+)"(?: TargetMode="(\w+)")?', xml):
            if mode == "External":
                continue
            parts = (source.rsplit("/", 1)[0] + "/" + target).split("/")
            resolved = []
            for part in parts:
                if part == "..":
                    resolved.pop()
                elif part and part != ".":
                    resolved.append(part)
            assert "/".join(resolved) in names, f"{rels_name} points at missing {target}"


# --------------------------------------------------------------- Hyperlink

def test_hyperlink_to_slide():
    with _pres() as pres:
        link = Hyperlink(pres.slides[2])
        assert link.target_slide is pres.slides[2]
        assert link.external_url is None


def test_hyperlink_to_url_has_no_target_slide():
    link = Hyperlink("https://example.com")
    assert link.external_url == "https://example.com"
    assert link.target_slide is None
    assert Hyperlink(None).external_url is None
    assert Hyperlink("").external_url == ""


def test_hyperlink_keyword_arguments():
    with _pres() as pres:
        assert Hyperlink(slide=pres.slides[1]).target_slide is pres.slides[1]
        assert Hyperlink(url="https://e.com").external_url == "https://e.com"


@pytest.mark.parametrize("bad", ["layout", "master", 123])
def test_hyperlink_rejects_other_targets(bad):
    with _pres() as pres:
        value = {"layout": pres.layout_slides[0], "master": pres.masters[0]}.get(bad, bad)
        with pytest.raises(TypeError):
            Hyperlink(value)
    with pytest.raises(TypeError):
        Hyperlink()


# ------------------------------------------------------------ writing links

def test_shape_link_to_slide_is_written_with_slide_relationship():
    with _pres() as pres:
        _rect(pres.slides[0]).hyperlink_click = Hyperlink(pres.slides[2])
        z = _package(pres)
        (link,) = _links(z)
        assert 'action="ppaction://hlinksldjump"' in link
        rel_id = re.search(r'r:id="(\w+)"', link).group(1)
        assert (rel_id, SLIDE_REL, _part_name(pres.slides[2]), "Internal") in _rels(z)
        assert "p:cNvPr" in z.read("ppt/slides/slide1.xml").decode("utf-8").split("hlinkClick")[0][-200:]


def test_shape_link_reads_back_the_slide_object(tmp_pptx):
    pres = _pres()
    shape = _rect(pres.slides[0])
    shape.hyperlink_click = Hyperlink(pres.slides[2])
    assert shape.hyperlink_click.target_slide is pres.slides[2]
    pres2 = tmp_pptx(pres)
    link = pres2.slides[0].shapes[0].hyperlink_click
    assert link.target_slide is pres2.slides[2]
    assert link.external_url is None
    pres2.dispose()


def test_portion_link_to_slide(tmp_pptx):
    pres = _pres()
    shape = _rect(pres.slides[0], "go")
    _portion_format(shape).hyperlink_click = Hyperlink(pres.slides[1])
    assert _portion_format(shape).hyperlink_click.target_slide is pres.slides[1]
    pres2 = tmp_pptx(pres)
    link = _portion_format(pres2.slides[0].shapes[0]).hyperlink_click
    assert link.target_slide is pres2.slides[1]
    pres2.dispose()


def test_mouse_over_links_to_slides():
    with _pres() as pres:
        shape = _rect(pres.slides[0], "hover")
        shape.hyperlink_mouse_over = Hyperlink(pres.slides[1])
        _portion_format(shape).hyperlink_mouse_over = Hyperlink(pres.slides[2])
        assert shape.hyperlink_mouse_over.target_slide is pres.slides[1]
        assert _portion_format(shape).hyperlink_mouse_over.target_slide is pres.slides[2]
        links = _links(_package(pres))
        assert any(l.startswith("<a:hlinkHover") and "hlinksldjump" in l for l in links)
        assert any(l.startswith("<a:hlinkMouseOver") and "hlinksldjump" in l for l in links)


def test_link_to_own_slide():
    with _pres(2) as pres:
        shape = _rect(pres.slides[0])
        shape.hyperlink_click = Hyperlink(pres.slides[0])
        assert shape.hyperlink_click.target_slide is pres.slides[0]
        assert _slide_rels(_package(pres))[0][2] == _part_name(pres.slides[0])


def test_links_on_every_shape_kind():
    with _pres(2) as pres:
        slide, target = pres.slides[0], pres.slides[1]
        table = slide.shapes.add_table(10, 200, [50, 50], [20, 20])
        connector = slide.shapes.add_connector(ShapeType.STRAIGHT_CONNECTOR1, 0, 0, 50, 50)
        group = slide.shapes.add_group_shape()
        inner = group.shapes.add_auto_shape(ShapeType.ELLIPSE, 0, 0, 10, 10)
        for shape in (table, connector, group, inner):
            shape.hyperlink_manager.set_internal_hyperlink_click(target)
            assert shape.hyperlink_click.target_slide is target
        z = _package(pres)
        assert len(_links(z)) == 4
        assert len(_slide_rels(z)) == 1


def test_links_to_one_slide_share_a_relationship():
    with _pres() as pres:
        slide = pres.slides[0]
        shapes = [_rect(slide, "x") for _ in range(3)]
        for shape in shapes:
            shape.hyperlink_click = Hyperlink(pres.slides[1])
        _portion_format(shapes[0]).hyperlink_click = Hyperlink(pres.slides[1])
        _rect(slide).hyperlink_click = Hyperlink(pres.slides[2])
        z = _package(pres)
        assert len(_links(z)) == 5
        assert len(_slide_rels(z)) == 2


def test_shared_relationship_is_kept_until_the_last_link_goes():
    with _pres() as pres:
        a, b = _rect(pres.slides[0]), _rect(pres.slides[0])
        a.hyperlink_click = Hyperlink(pres.slides[1])
        b.hyperlink_click = Hyperlink(pres.slides[1])
        a.hyperlink_click = None
        assert b.hyperlink_click.target_slide is pres.slides[1]
        assert len(_slide_rels(_package(pres))) == 1
        b.hyperlink_click = None
        z = _package(pres)
        assert _links(z) == []
        assert _slide_rels(z) == []


def test_replacing_links_releases_relationships():
    with _pres() as pres:
        shape = _rect(pres.slides[0])
        manager = shape.hyperlink_manager
        manager.set_internal_hyperlink_click(pres.slides[1])
        manager.set_external_hyperlink_click("https://example.com/x")
        assert shape.hyperlink_click.external_url == "https://example.com/x"
        assert shape.hyperlink_click.target_slide is None
        manager.set_internal_hyperlink_click(pres.slides[2])
        z = _package(pres)
        rels = [r for r in _rels(z) if "slideLayout" not in r[1]]
        assert rels == [(rels[0][0], SLIDE_REL, _part_name(pres.slides[2]), "Internal")]


def test_link_to_slide_of_another_presentation_is_refused():
    with _pres(3) as pres, _pres(3) as other:
        shape = _rect(pres.slides[0])
        portion = _rect(pres.slides[0], "x").text_frame.paragraphs[0].portions[0]
        with pytest.raises(ValueError, match="another presentation"):
            shape.hyperlink_click = Hyperlink(other.slides[2])
        with pytest.raises(ValueError, match="another presentation"):
            shape.hyperlink_manager.set_internal_hyperlink_click(other.slides[2])
        with pytest.raises(ValueError, match="another presentation"):
            portion.portion_format.hyperlink_click = Hyperlink(other.slides[2])
        # nothing was written
        z = _package(pres)
        assert _links(z) == []
        assert _slide_rels(z) == []
        assert shape.hyperlink_click is None


def test_link_to_removed_slide_is_refused():
    with _pres(3) as pres:
        gone = pres.slides[2]
        pres.slides.remove(gone)
        with pytest.raises(ValueError):
            _rect(pres.slides[0]).hyperlink_click = Hyperlink(gone)


# --------------------------------------------------------- HyperlinkManager

def test_hyperlink_manager_types():
    with _pres(1) as pres:
        shape = _rect(pres.slides[0], "t")
        for manager in (shape.hyperlink_manager, _portion_format(shape).hyperlink_manager):
            assert isinstance(manager, HyperlinkManager)
            assert isinstance(manager, IHyperlinkManager)


def test_set_internal_hyperlink_click():
    with _pres() as pres:
        shape = _rect(pres.slides[0], "t")
        returned = shape.hyperlink_manager.set_internal_hyperlink_click(pres.slides[1])
        assert isinstance(returned, Hyperlink)
        assert returned.target_slide is pres.slides[1]
        assert shape.hyperlink_click.target_slide is pres.slides[1]
        portion = _portion_format(shape)
        portion.hyperlink_manager.set_internal_hyperlink_click(pres.slides[2])
        assert portion.hyperlink_click.target_slide is pres.slides[2]


def test_set_external_hyperlink_click(tmp_pptx):
    pres = _pres(1)
    shape = _rect(pres.slides[0], "t")
    returned = shape.hyperlink_manager.set_external_hyperlink_click("https://example.com/s")
    assert returned.external_url == "https://example.com/s"
    _portion_format(shape).hyperlink_manager.set_external_hyperlink_click("https://example.com/p")
    pres2 = tmp_pptx(pres)
    reloaded = pres2.slides[0].shapes[0]
    assert reloaded.hyperlink_click.external_url == "https://example.com/s"
    assert _portion_format(reloaded).hyperlink_click.external_url == "https://example.com/p"
    pres2.dispose()


def test_hyperlink_manager_argument_types():
    with _pres(2) as pres:
        manager = _rect(pres.slides[0]).hyperlink_manager
        with pytest.raises(TypeError):
            manager.set_internal_hyperlink_click("slide")
        with pytest.raises(TypeError):
            manager.set_internal_hyperlink_click(pres.layout_slides[0])
        with pytest.raises(TypeError):
            manager.set_external_hyperlink_click(pres.slides[1])


def test_links_without_target():
    with _pres(2) as pres:
        slide = pres.slides[0]
        _rect(slide).hyperlink_manager.set_internal_hyperlink_click(None)
        _rect(slide).hyperlink_manager.set_external_hyperlink_click(None)
        _rect(slide).hyperlink_manager.set_external_hyperlink_click("")
        _rect(slide).hyperlink_click = Hyperlink("")
        z = _package(pres)
        assert _links(z) == ['<a:hlinkClick action="ppaction://noaction"/>'] + ['<a:hlinkClick/>'] * 3
        assert [r for r in _rels(z) if "slideLayout" not in r[1]] == []
        for shape in list(slide.shapes)[-4:]:
            assert shape.hyperlink_click.external_url is None
            assert shape.hyperlink_click.target_slide is None


def test_hyperlink_manager_on_layout_shape():
    with _pres(2) as pres:
        layout = pres.layout_slides[0]
        shape = layout.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 20, 20)
        shape.hyperlink_manager.set_internal_hyperlink_click(pres.slides[1])
        assert shape.hyperlink_click.target_slide is pres.slides[1]
        z = _package(pres)
        layout_part = layout._part_name
        assert ("../slides/" + _part_name(pres.slides[1])) in [r[2] for r in _slide_rels(z, layout_part)]


# ------------------------------------------------------ slides and clones

def test_removing_a_slide_removes_links_to_it(tmp_pptx):
    pres = _pres(3)
    s1, s2, s3 = pres.slides[0], pres.slides[1], pres.slides[2]
    to2 = _rect(s1, "to2")
    to2.hyperlink_click = Hyperlink(s2)
    _portion_format(to2).hyperlink_click = Hyperlink(s2)
    to3 = _rect(s1)
    to3.hyperlink_click = Hyperlink(s3)
    back = _rect(s3)
    back.hyperlink_click = Hyperlink(s2)
    pres.slides.remove(s2)
    assert to2.hyperlink_click is None
    assert _portion_format(to2).hyperlink_click is None
    assert back.hyperlink_click is None
    assert to3.hyperlink_click.target_slide is s3
    z = _package(pres)
    _assert_no_dangling_relationships(z)
    pres2 = tmp_pptx(pres)
    assert pres2.slides[0].shapes[1].hyperlink_click.target_slide is pres2.slides[1]
    pres2.dispose()


def test_clone_in_same_presentation_keeps_slide_links():
    with _pres(3) as pres:
        s1 = pres.slides[0]
        _rect(s1).hyperlink_click = Hyperlink(pres.slides[2])
        _rect(s1).hyperlink_click = Hyperlink(s1)
        clone = pres.slides.add_clone(s1)
        assert clone.shapes[0].hyperlink_click.target_slide is pres.slides[2]
        assert clone.shapes[1].hyperlink_click.target_slide is s1
        z = _package(pres)
        assert len([n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]) == 4
        _assert_no_dangling_relationships(z)


def test_clone_into_another_presentation_drops_slide_links():
    with _pres(3) as source, _pres(1) as dest:
        s1 = source.slides[0]
        _rect(s1).hyperlink_click = Hyperlink(source.slides[2])
        _rect(s1).hyperlink_manager.set_external_hyperlink_click("https://example.com/c")
        clone = dest.slides.add_clone(s1)
        assert clone.shapes[0].hyperlink_click is None
        assert clone.shapes[1].hyperlink_click.external_url == "https://example.com/c"
        z = _package(dest)
        assert len([n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]) == 2
        _assert_no_dangling_relationships(z)


# ------------------------------------------------------------- reading files

def test_tooltip_missing_in_file_reads_as_empty(tmp_pptx):
    pres = _pres(2)
    _rect(pres.slides[0]).hyperlink_click = Hyperlink(pres.slides[1])
    link = Hyperlink("https://e.com")
    link.tooltip = "tip"
    link.target_frame = "_blank"
    _rect(pres.slides[0]).hyperlink_click = link
    pres2 = tmp_pptx(pres)
    plain, tipped = pres2.slides[0].shapes[0], pres2.slides[0].shapes[1]
    assert plain.hyperlink_click.tooltip == ""
    assert plain.hyperlink_click.target_frame == ""
    assert tipped.hyperlink_click.tooltip == "tip"
    assert tipped.hyperlink_click.target_frame == "_blank"
    pres2.dispose()


def test_copying_links_read_from_a_file(tmp_pptx):
    pres = _pres(3)
    s1 = pres.slides[0]
    _rect(s1).hyperlink_click = Hyperlink(pres.slides[2])
    _rect(s1).hyperlink_manager.set_external_hyperlink_click("https://example.com/r")
    _rect(s1).hyperlink_manager.set_internal_hyperlink_click(None)
    pres2 = tmp_pptx(pres)
    sources = list(pres2.slides[0].shapes)
    target = pres2.slides[1]
    copies = []
    for source in sources:
        copy = _rect(target)
        copy.hyperlink_click = source.hyperlink_click
        copies.append(copy)
    assert copies[0].hyperlink_click.target_slide is pres2.slides[2]
    assert copies[1].hyperlink_click.external_url == "https://example.com/r"
    links = _links(_package(pres2), pres2.slides[1]._part_name)
    assert links[2] == '<a:hlinkClick action="ppaction://noaction"/>'
    pres2.dispose()


# ------------------------------------------------- tooltip and target_frame

def test_hyperlink_setters_take_only_a_hyperlink():
    with _pres(1) as pres:
        shape = _rect(pres.slides[0], "x")
        portion_format = shape.text_frame.paragraphs[0].portions[0].portion_format
        for container, name in ((shape, "hyperlink_click"), (shape, "hyperlink_mouse_over"),
                                (portion_format, "hyperlink_click"),
                                (portion_format, "hyperlink_mouse_over")):
            with pytest.raises(TypeError):
                setattr(container, name, "https://example.com")
        assert _links(_package(pres)) == []


def test_hyperlink_constructor_has_no_tooltip_or_frame_keywords():
    with pytest.raises(TypeError):
        Hyperlink("https://e.com", tooltip="t")
    with pytest.raises(TypeError):
        Hyperlink("https://e.com", target_frame="_blank")
    with pytest.raises(TypeError):
        Hyperlink("https://e.com", "t", "_blank")


def test_tooltip_and_target_frame_default_to_none_and_are_settable():
    link = Hyperlink("https://e.com")
    assert link.tooltip is None and link.target_frame is None
    link.tooltip = "tip"
    link.target_frame = "_blank"
    assert (link.tooltip, link.target_frame) == ("tip", "_blank")
    with pytest.raises(TypeError):
        link.tooltip = 1
    with pytest.raises(TypeError):
        link.target_frame = 1


def test_tooltip_set_before_and_after_assignment_reaches_the_file():
    with _pres(2) as pres:
        s1 = pres.slides[0]
        before = Hyperlink("https://a")
        before.tooltip = "before"
        before.target_frame = "_blank"
        _rect(s1).hyperlink_click = before
        after = Hyperlink("https://b")
        _rect(s1).hyperlink_click = after
        after.tooltip = "after"
        after.target_frame = "fB"
        to_slide = Hyperlink(pres.slides[1])
        _rect(s1).hyperlink_click = to_slide
        to_slide.tooltip = "slide"
        links = _links(_package(pres))
        assert 'tooltip="before"' in links[0] and 'tgtFrame="_blank"' in links[0]
        assert 'tooltip="after"' in links[1] and 'tgtFrame="fB"' in links[1]
        assert 'tooltip="slide"' in links[2] and "hlinksldjump" in links[2]


def test_tooltip_set_through_getter_and_manager_reaches_the_file(tmp_pptx):
    pres = _pres(1)
    s1 = pres.slides[0]
    shape = _rect(s1)
    shape.hyperlink_click = Hyperlink("https://a")
    shape.hyperlink_click.tooltip = "getter"
    shape.hyperlink_click.target_frame = "frame"
    text = _rect(s1, "t")
    portion_format = text.text_frame.paragraphs[0].portions[0].portion_format
    portion_format.hyperlink_click = Hyperlink("https://p")
    portion_format.hyperlink_click.tooltip = "portion"
    hover = _rect(s1)
    hover.hyperlink_mouse_over = Hyperlink("https://h")
    hover.hyperlink_mouse_over.tooltip = "hover"
    managed = _rect(s1).hyperlink_manager.set_external_hyperlink_click("https://m")
    managed.tooltip = "manager"
    pres2 = tmp_pptx(pres)
    shapes = pres2.slides[0].shapes
    assert (shapes[0].hyperlink_click.tooltip, shapes[0].hyperlink_click.target_frame) == (
        "getter", "frame")
    assert shapes[1].text_frame.paragraphs[0].portions[0].portion_format.hyperlink_click.tooltip == "portion"
    assert shapes[2].hyperlink_mouse_over.tooltip == "hover"
    assert shapes[3].hyperlink_click.tooltip == "manager"
    pres2.dispose()


def test_one_link_object_on_two_shapes_updates_both():
    with _pres(1) as pres:
        link = Hyperlink("https://f")
        _rect(pres.slides[0]).hyperlink_click = link
        _rect(pres.slides[0]).hyperlink_click = link
        link.tooltip = "both"
        assert [('tooltip="both"' in l) for l in _links(_package(pres))] == [True, True]


def test_empty_or_none_tooltip_removes_the_attribute():
    with _pres(1) as pres:
        link = Hyperlink("https://a")
        link.tooltip = "x"
        link.target_frame = "y"
        _rect(pres.slides[0]).hyperlink_click = link
        link.tooltip = ""
        link.target_frame = None
        assert "tooltip" not in _links(_package(pres))[0]
        assert "tgtFrame" not in _links(_package(pres))[0]


def test_tooltip_is_escaped():
    with _pres(1) as pres:
        shape = _rect(pres.slides[0])
        shape.hyperlink_click = Hyperlink("https://a")
        shape.hyperlink_click.tooltip = 'a "b" <c> & d'
        assert 'tooltip="a &quot;b&quot; &lt;c&gt; &amp; d"' in _links(_package(pres))[0]


def test_replaced_link_object_no_longer_changes_the_file():
    with _pres(1) as pres:
        shape = _rect(pres.slides[0])
        old = Hyperlink("https://old")
        shape.hyperlink_click = old
        shape.hyperlink_click = Hyperlink("https://new")
        old.tooltip = "stale"
        assert old.tooltip == "stale"
        assert "tooltip" not in _links(_package(pres))[0]
        shape.hyperlink_click = None
        old.tooltip = "still stale"
        assert _links(_package(pres)) == []
